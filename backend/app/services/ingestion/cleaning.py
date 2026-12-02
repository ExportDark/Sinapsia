"""Page cleaning (DECISIONS §2): repeated headers/footers, page numbers, reform notes.

A page is a list of blocks; a block is a list of lines. Pasted text is a single page.
"""

from __future__ import annotations

import math
import re
from collections import defaultdict

Page = list[list[str]]  # blocks -> lines

HEADER_LINES = 10  # only the first/last lines of a page can be header/footer
FOOTER_LINES = 4
MIN_PAGES_FOR_RATIO = 4  # with fewer pages "appears in >= 50 %" means nothing
REPEAT_RATIO = 0.5
MIN_REPEAT_PAGES = 3  # a line repeated at the page edge on >= 3 pages is a header/footer
PREFIX_MIN_RATIO = 0.1  # a repeated prefix must also show up on >= 10 % of the pages
MAX_INDEX_SPREAD = 3  # same zone and roughly the same line index on every page

_SPACES = re.compile(r"[ \t  -​ ]+")
_PRIVATE_USE = re.compile(r"[-]")
_PAGE_NUMBER = re.compile(
    r"^[-–—\s]*(?:(?:p[áa]g(?:ina|\.)?|page|p\.)\s*:?\s*)?\d{1,4}" r"(?:\s*(?:de|of|/)\s*\d{1,4})?[-–—\s]*$",
    re.IGNORECASE,
)
_NOTE_SUBJECT = (
    r"(?:art[íi]culos?|p[áa]rrafos?|fracci[óo]n(?:es)?|incisos?|numerales?|apartados?|"
    r"denominaci[óo]n|ep[íi]grafe|cap[íi]tulo|t[íi]tulo|secci[óo]n|libro|f[óo]rmula|fe|"
    r"[úu]ltim[oa]|primer|segundo|tercer|cuarto|quinto|texto|nota|anexo|tabla|cuadro)"
)
_NOTE_VERB = r"(?:reform(?:ad|a\b)|adicionad|derogad|modificad|recorrid|sustituid|suprimid|reubicad|erratas|actualizad)"
# "Párrafo reformado DOF 04-02-2004", "Fracción adicionada DOF …. Reformada DOF …", "Fe de erratas DOF …"
_REFORM_NOTE = re.compile(
    rf"^\(?\s*(?:{_NOTE_SUBJECT}\b[^\n.]{{0,80}}?\s)?{_NOTE_VERB}\w*\b.*(?:\bDOF\b|\d{{2}}-\d{{2}}-\d{{4}})",
    re.IGNORECASE,
)
_DATES_ONLY = re.compile(r"^(?:DOF\s*)?(?:\d{2}-\d{2}-\d{4}[\s,.;y]*)+$", re.IGNORECASE)
# The same notes glued to other text on one line ("… aplicar Numeral adicionado DOF 21-11-2012 Productos").
_INLINE_NOTE = re.compile(
    r"\b(?:Numeral|P[áa]rrafo|Fracci[óo]n|Art[íi]culo|Inciso|Apartado|Denominaci[óo]n)\s+"
    r"(?:reformad|adicionad|derogad)\w*\s+(?:DOF\s+)?\d{2}-\d{2}-\d{4}"
    r"(?:\s*[,.]?\s*(?:DOF\s+)?\d{2}-\d{2}-\d{4})*\.?",
    re.IGNORECASE,
)
_SENTENCE_END = (".", ";", "?", "!", "…")


def normalize_line(line: str) -> str:
    if line.endswith("­"):  # soft hyphen at line end = word split
        line = line[:-1] + "-"
    line = _PRIVATE_USE.sub("•", line.replace("­", ""))  # Symbol-font bullets (U+F0B7, …)
    return _SPACES.sub(" ", line).strip()


def is_page_number(line: str) -> bool:
    return bool(_PAGE_NUMBER.match(line))


def is_reform_note(line: str) -> bool:
    return len(line) <= 250 and bool(_REFORM_NOTE.match(line))


def _repeat_key(line: str) -> str:
    return re.sub(r"\d+", "#", line.lower())


def _substantial(line: str) -> bool:
    """Guard against removing short labels ("Requisitos:", "Resultado") that merely repeat."""
    return len(line.split()) >= 3 or len(line) >= 25


def _prefix_key(line: str, zone: str) -> tuple[str, str] | None:
    """Prefix that stays the same while the end of a running header changes.

    - "Procedimiento: Gestión de …" / "Control: SE-PR-…" -> label before the first ":" (top only)
    - "MANUAL DE PROCEDIMIENTOS …"                          -> first 3 words of an all-caps line
    """
    head, sep, _ = line.partition(":")
    if (
        zone == "top"
        and sep
        and 0 < len(head) <= 40
        and len(head.split()) <= 4
        and any(c.isalpha() for c in head)
        and len(line.split()) >= 2  # "Requisitos:" alone is a label of the body, not a header
    ):
        return "label", _repeat_key(head.strip())
    letters = [c for c in line if c.isalpha()]
    if len(letters) >= 5 and not any(c.islower() for c in letters) and len(line.split()) >= 3:
        return "caps", _repeat_key(" ".join(line.split()[:3]))
    return None


def _spread_ok(indexes: list[int]) -> bool:
    return max(indexes) - min(indexes) <= MAX_INDEX_SPREAD


def _repeated_header_lines(parsed: list[Page]) -> list[set[tuple[int, int]]]:
    """Positions (block, line) per page to drop as running header/footer."""
    n_pages = len(parsed)
    zones: list[dict[tuple[int, int], tuple[str, int]]] = []
    for page in parsed:
        flat = [(bi, li) for bi, blk in enumerate(page) for li in range(len(blk))]
        zone: dict[tuple[int, int], tuple[str, int]] = {}
        for k, pos in enumerate(flat):
            if k < HEADER_LINES:
                zone[pos] = ("top", k)
            elif k >= len(flat) - FOOTER_LINES:
                zone[pos] = ("bottom", len(flat) - 1 - k)
        zones.append(zone)

    exact: dict[tuple[str, str], dict[int, int]] = defaultdict(dict)  # (zone, key) -> {page: idx}
    prefix: dict[tuple[str, str, str], dict[int, int]] = defaultdict(dict)
    for pi, (page, zone) in enumerate(zip(parsed, zones)):
        for (bi, li), (z, idx) in zone.items():
            line = page[bi][li]
            exact[(z, _repeat_key(line))].setdefault(pi, idx)
            pk = _prefix_key(line, z)
            if pk:
                prefix[(z, *pk)].setdefault(pi, idx)

    min_prefix_pages = max(MIN_REPEAT_PAGES, math.ceil(PREFIX_MIN_RATIO * n_pages))
    drop_exact: set[tuple[str, str]] = set()
    for (z, key), seen in exact.items():
        ratio_hit = n_pages >= MIN_PAGES_FOR_RATIO and len(key) >= 3 and len(seen) >= REPEAT_RATIO * n_pages
        many_pages = len(seen) >= MIN_REPEAT_PAGES and len(key) >= 3 and _spread_ok(list(seen.values()))
        # The page-count rule only drops substantial lines that do not end like a sentence: the
        # first line of a page is often the tail of a sentence ("prestar sus servicios.") and
        # formulaic laws repeat those. The 50 % rule keeps its old behavior.
        if ratio_hit or (many_pages and _substantial(key) and not key.rstrip().endswith(_SENTENCE_END)):
            drop_exact.add((z, key))
    drop_prefix = {k for k, seen in prefix.items() if len(seen) >= min_prefix_pages and _spread_ok(list(seen.values()))}

    result: list[set[tuple[int, int]]] = []
    for page, zone in zip(parsed, zones):
        drop: set[tuple[int, int]] = set()
        for (bi, li), (z, _idx) in zone.items():
            line = page[bi][li]
            pk = _prefix_key(line, z)
            if (z, _repeat_key(line)) in drop_exact or (pk and (z, *pk) in drop_prefix):
                drop.add((bi, li))
        # A wrapped header: continuation lines have no prefix of their own. When a block sits
        # entirely in the edge zone and >= 40 % of it is already a header, drop the rest too.
        for bi in {bi for bi, _ in drop}:
            positions = [(bi, li) for li in range(len(page[bi]))]
            flagged = sum(p in drop for p in positions)
            if all(p in zone for p in positions) and flagged >= 0.4 * len(positions):
                drop.update(positions)
        result.append(drop)
    return result


def clean_pages(pages: list[list[str]]) -> list[Page]:
    """Normalize lines and drop headers/footers, page numbers and reform notes.

    `pages` is a list of pages, each a list of block texts (lines separated by "\\n").
    """
    parsed: list[Page] = []
    for blocks in pages:
        page: Page = []
        for block in blocks:
            lines = [normalize_line(raw) for raw in block.split("\n")]
            lines = [ln for ln in lines if ln]
            if lines:
                page.append(lines)
        parsed.append(page)

    drops = _repeated_header_lines(parsed) if len(parsed) >= MIN_REPEAT_PAGES else [set() for _ in parsed]
    edge_sets: list[set[tuple[int, int]]] = []
    for page in parsed:
        flat = [(bi, li) for bi, blk in enumerate(page) for li in range(len(blk))]
        edge_sets.append(set(flat[:HEADER_LINES]) | set(flat[-FOOTER_LINES:]))

    cleaned: list[Page] = []
    for page, drop, edge in zip(parsed, drops, edge_sets):
        out: Page = []
        after_note = False
        for bi, block in enumerate(page):
            kept: list[str] = []
            for li, line in enumerate(block):
                if (bi, li) in drop or ((bi, li) in edge and is_page_number(line)):
                    continue
                if is_reform_note(line):
                    after_note = True
                    continue
                if after_note and _DATES_ONLY.match(line):
                    continue  # date list that wrapped from the note above
                after_note = False
                line = _INLINE_NOTE.sub(" ", line)
                line = _SPACES.sub(" ", line).strip()
                if line:
                    kept.append(line)
            if kept:
                out.append(kept)
        cleaned.append(out)
    return cleaned
