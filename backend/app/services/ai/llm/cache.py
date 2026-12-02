"""On-disk cache of validated LLM answers (DECISIONS §5): reprocessing costs no quota."""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path

from pydantic import BaseModel


class DiskCache:
    def __init__(self, directory: Path) -> None:
        self.directory = Path(directory)

    @staticmethod
    def key(model: str, prompt: str, response_model: type[BaseModel]) -> str:
        """sha256 of model + output schema + prompt: any of them changing means a new answer."""
        schema = json.dumps(response_model.model_json_schema(), sort_keys=True)
        return hashlib.sha256("\x00".join((model, schema, prompt)).encode("utf-8")).hexdigest()

    def _path(self, key: str) -> Path:
        return self.directory / key[:2] / f"{key}.json"

    def get(self, key: str) -> str | None:
        path = self._path(key)
        return path.read_text(encoding="utf-8") if path.exists() else None

    def set(self, key: str, text: str) -> None:
        path = self._path(key)
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".tmp")
        tmp.write_text(text, encoding="utf-8")
        os.replace(tmp, path)
