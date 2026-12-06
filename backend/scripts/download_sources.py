"""Download the official source PDFs listed in data/sources.yaml (DECISIONS §9).

Usage (from backend/):  python scripts/download_sources.py

- Saves to data/raw/<split>/<domain>/<id>.pdf; skips files that already exist.
- Records id, url, sha256, bytes, pages, text chars and date in data/raw/manifest.json.
- If a source already had a sha256 in the versioned manifest and the PDF differs, it is reported and counted as a
  failure, and the manifest keeps the old entry (with `sha256_local`): the labels are tied to the old PDF.
- Never looks for substitutes: a failed source is reported and left for the user to decide.
"""

from __future__ import annotations

import hashlib
import json
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

import fitz  # PyMuPDF
import requests
import yaml

BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))

from app.core.config import get_settings  # noqa: E402

SOURCES_FILE = BACKEND_DIR / "data" / "sources.yaml"
USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
)
TIMEOUT = (30, 60)  # connect, read (sat.gob.mx is slow to accept connections)
MAX_ATTEMPTS = 3  # 1 try + 2 retries
MIN_CHARS_PER_PAGE = 100  # below this, the PDF is probably scanned


def fetch(session: requests.Session, url: str, dest: Path) -> None:
    """Download url to dest, atomically. Raises RuntimeError with a short reason."""
    last_error = "desconocido"
    for attempt in range(1, MAX_ATTEMPTS + 1):
        part = dest.with_suffix(".pdf.part")
        try:
            with session.get(url, timeout=TIMEOUT, stream=True) as resp:
                if resp.status_code == 404:
                    raise RuntimeError("HTTP 404")  # not retried
                if resp.status_code >= 400:
                    last_error = f"HTTP {resp.status_code}"
                    raise requests.RequestException(last_error)
                with part.open("wb") as fh:
                    for chunk in resp.iter_content(chunk_size=1 << 16):
                        fh.write(chunk)
            with part.open("rb") as fh:
                if fh.read(5) != b"%PDF-":
                    part.unlink(missing_ok=True)
                    raise RuntimeError("la respuesta no es un PDF")  # not retried
            part.replace(dest)
            return
        except requests.RequestException as exc:
            part.unlink(missing_ok=True)
            last_error = last_error if last_error.startswith("HTTP") else type(exc).__name__
            if attempt < MAX_ATTEMPTS:
                time.sleep(2 * attempt)
                continue
            raise RuntimeError(f"{last_error} tras {MAX_ATTEMPTS} intentos") from exc
        except RuntimeError:
            part.unlink(missing_ok=True)
            raise


def inspect_pdf(path: Path) -> dict:
    data = path.read_bytes()
    with fitz.open(path) as doc:
        pages = doc.page_count
        chars = sum(len("".join(page.get_text().split())) for page in doc)
    return {
        "sha256": hashlib.sha256(data).hexdigest(),
        "bytes": len(data),
        "pages": pages,
        "text_chars": chars,
    }


def main() -> int:
    settings = get_settings()
    raw_dir: Path = settings.raw_dir
    manifest_path = raw_dir / "manifest.json"
    manifest: dict[str, dict] = {}
    if manifest_path.exists():
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))

    sources = yaml.safe_load(SOURCES_FILE.read_text(encoding="utf-8"))["sources"]
    session = requests.Session()
    session.headers.update({"User-Agent": USER_AGENT, "Accept": "application/pdf,*/*"})

    rows: list[dict] = []
    hard_failures = 0
    sha_mismatches: list[str] = []
    for src in sources:
        sid, url = src["id"], src["url"]
        dest = raw_dir / src["split"] / src["domain"] / f"{sid}.pdf"
        dest.parent.mkdir(parents=True, exist_ok=True)
        optional = bool(src.get("optional"))
        row = {"id": sid, "split": src["split"], "domain": src["domain"], "pages": "-", "text_chars": "-", "status": ""}

        try:
            if dest.exists():
                status = "existente"
            else:
                fetch(session, url, dest)
                status = "descargado"
            info = inspect_pdf(dest)
            if info["text_chars"] < MIN_CHARS_PER_PAGE * max(info["pages"], 1):
                status += " / SIN TEXTO"
                hard_failures += 1
            prev = manifest.get(sid, {})
            if sha_changed(prev, info):
                status += " / SHA256 DISTINTO"
                hard_failures += 1
                sha_mismatches.append(sid)
                # keep the versioned entry: the labels were made on that PDF, not on this one
                manifest[sid] = {**prev, "sha256_local": info["sha256"], "status": status}
            else:
                manifest[sid] = {
                    "id": sid,
                    "url": url,
                    "split": src["split"],
                    "domain": src["domain"],
                    "path": dest.relative_to(BACKEND_DIR).as_posix(),
                    **info,
                    "status": status,
                    "downloaded_at": prev.get("downloaded_at")
                    if status.startswith("existente") and prev.get("downloaded_at")
                    else datetime.now(UTC).isoformat(timespec="seconds"),
                }
            row.update(pages=info["pages"], text_chars=info["text_chars"], status=status)
        except Exception as exc:  # report, never substitute
            reason = f"{exc}"
            if optional:
                row["status"] = f"no disponible (opcional): {reason}"
            else:
                row["status"] = f"FALLO: {reason}"
                hard_failures += 1
        rows.append(row)

    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")

    header = f"{'id':34} {'split':9} {'dominio':17} {'pags':>5} {'chars':>9}  estado"
    print(header)
    print("-" * len(header))
    for r in rows:
        print(
            f"{r['id']:34} {r['split']:9} {r['domain']:17} "
            f"{str(r['pages']):>5} {str(r['text_chars']):>9}  {r['status']}"
        )
    print(
        f"\nManifest: {manifest_path.relative_to(BACKEND_DIR).as_posix()} "
        f"({len(manifest)} entradas). Fallos: {hard_failures}"
    )
    if sha_mismatches:
        print(
            f"\nAVISO: {len(sha_mismatches)} PDF no coinciden con el sha256 del manifiesto versionado "
            f"({', '.join(sha_mismatches)}). La fuente cambió desde que se etiquetó: las etiquetas de "
            "data/labels/ van por número de oración y podrían caer en otra oración. Avisa al dueño antes de "
            "ingerir o reconstruir el dataset."
        )
    return 1 if hard_failures else 0


def sha_changed(prev: dict, info: dict) -> bool:
    """True if the manifest already had a sha256 for this source and the file on disk has a different one."""
    expected = prev.get("sha256")
    return expected is not None and expected != info["sha256"]


if __name__ == "__main__":
    raise SystemExit(main())
