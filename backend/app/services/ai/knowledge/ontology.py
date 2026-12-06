"""Allowed relation types between node types (DECISIONS §6)."""

from __future__ import annotations

ALLOWED: dict[str, set[tuple[str, str]]] = {
    "REQUIRES": {(s, t) for s in ("PROCESS", "RULE") for t in ("CONDITION", "PROCESS")},
    "CONSTRAINS": {("RULE", t) for t in ("PROCESS", "ENTITY", "CONDITION")},
    "TRIGGERS": {(s, "PROCESS") for s in ("CONDITION", "PROCESS")},
    "EXCEPTION_TO": {("EXCEPTION", t) for t in ("RULE", "CONDITION")},
    "INVOLVES": {(s, "ENTITY") for s in ("PROCESS", "RULE", "EXCEPTION")},
    "PART_OF": {("PROCESS", "PROCESS"), ("ENTITY", "ENTITY")},
    "PRECEDES": {("PROCESS", "PROCESS")},
}


def relation_allowed(relation_type: str, source_type: str, target_type: str) -> bool:
    return (source_type, target_type) in ALLOWED.get(relation_type, set())
