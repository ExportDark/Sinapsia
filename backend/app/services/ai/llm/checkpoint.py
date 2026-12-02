"""Append-only JSONL checkpoint so long LLM jobs resume where they stopped (DECISIONS §5)."""

from __future__ import annotations

import json
from collections.abc import Iterable
from pathlib import Path


class JsonlCheckpoint:
    """One JSON object per line, each with a unique `key`. Writes are flushed batch by batch."""

    def __init__(self, path: Path) -> None:
        self.path = path
        self.path.parent.mkdir(parents=True, exist_ok=True)

    def load(self) -> dict[str, dict]:
        if not self.path.exists():
            return {}
        done: dict[str, dict] = {}
        for line in self.path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                record = json.loads(line)
                done[record["key"]] = record
        return done

    def append(self, records: Iterable[dict]) -> None:
        with self.path.open("a", encoding="utf-8", newline="\n") as f:
            for record in records:
                f.write(json.dumps(record, ensure_ascii=False) + "\n")
