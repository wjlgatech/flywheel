"""
Version registry — file-backed, append-only log of every loop tick.

Each row records the patch applied (if any), the validators that ran,
the before/after metrics, and (for promoted patches) a one-step
``rollback_patch`` so the mutation is reversible from the log alone.

Default path is ``versions/version_registry.jsonl`` relative to the
caller's CWD. Override with ``set_registry_path``.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

REGISTRY_PATH = Path("versions/version_registry.jsonl")

_loaded_path: Path | None = None
_registry: List[Dict[str, Any]] = []


def set_registry_path(path: str | Path) -> None:
    global REGISTRY_PATH, _loaded_path, _registry
    REGISTRY_PATH = Path(path)
    _loaded_path = None
    _registry = []


def _ensure_loaded() -> None:
    global _loaded_path, _registry
    if _loaded_path == REGISTRY_PATH:
        return
    _registry = []
    if REGISTRY_PATH.exists():
        with REGISTRY_PATH.open("r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line:
                    _registry.append(json.loads(line))
    _loaded_path = REGISTRY_PATH


def append_version(entry: Dict[str, Any]) -> Dict[str, Any]:
    _ensure_loaded()
    record = {
        "timestamp": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        **entry,
    }
    _registry.append(record)
    REGISTRY_PATH.parent.mkdir(parents=True, exist_ok=True)
    with REGISTRY_PATH.open("a", encoding="utf-8") as f:
        f.write(json.dumps(record, ensure_ascii=False, default=str) + "\n")
    return record


def read_versions() -> List[Dict[str, Any]]:
    _ensure_loaded()
    return list(_registry)


__all__ = [
    "REGISTRY_PATH",
    "set_registry_path",
    "append_version",
    "read_versions",
]
