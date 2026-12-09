"""On-disk cache of validated LLM answers (DECISIONS §5): reprocessing costs no quota."""

from __future__ import annotations

import hashlib
import json
import os
import uuid
from functools import lru_cache
from pathlib import Path

from pydantic import BaseModel


@lru_cache(maxsize=64)
def _schema_json(response_model: type[BaseModel]) -> str:
    """The output schema as text: building it for every call showed up when a document asks hundreds of times."""
    return json.dumps(response_model.model_json_schema(), sort_keys=True)


class DiskCache:
    def __init__(self, directory: Path) -> None:
        self.directory = Path(directory)

    @staticmethod
    def key(model: str, prompt: str, response_model: type[BaseModel]) -> str:
        """sha256 of model + output schema + prompt: any of them changing means a new answer."""
        schema = _schema_json(response_model)
        return hashlib.sha256("\x00".join((model, schema, prompt)).encode("utf-8")).hexdigest()

    def _path(self, key: str) -> Path:
        return self.directory / key[:2] / f"{key}.json"

    def get(self, key: str) -> str | None:
        try:
            return self._path(key).read_text(encoding="utf-8")
        except OSError:  # missing, or being replaced by another writer: the answer is simply asked again
            return None

    def set(self, key: str, text: str) -> None:
        """Atomic write with a name of its own: two identical questions at once must not collide on Windows."""
        path = self._path(key)
        tmp = path.with_suffix(f".{uuid.uuid4().hex}.tmp")
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            tmp.write_text(text, encoding="utf-8")
            os.replace(tmp, path)
        except OSError:  # a cache that cannot be written only costs a second call, never the answer
            tmp.unlink(missing_ok=True)
