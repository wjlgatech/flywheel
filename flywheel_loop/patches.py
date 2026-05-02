"""
Structured patch operations.

A ``Patch`` is a small, allowlisted, reversible operation on a specific
data file. Patches are the only way the self-modification loop is
allowed to change an artifact: free-form code edits are not permitted,
because their blast radius cannot be bounded.

Every operation:

* Has a hand-coded handler in ``ALLOWED_OPS`` (no eval, no string
  interpolation into source).
* Refuses to run unless the target path is on the caller-supplied
  ``mutable_paths`` allowlist.
* Returns a ``Patch`` describing the inverse, so any single mutation can
  be rolled back deterministically.

Domains register their own ops via ``register_op``; the bundled
``json_append_to_list`` / ``json_remove_from_list`` cover the common
case of a JSON data file holding a list of ``[key, value]`` pairs (e.g.
priority routing tables, alias lists, threshold tuples).
"""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional


@dataclass
class Patch:
    op: str
    payload: Dict[str, Any]
    target_path: str
    description: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class PatchResult:
    success: bool
    target_path: str
    inverse: Optional[Patch]
    reason: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "success": self.success,
            "target_path": self.target_path,
            "inverse": self.inverse.to_dict() if self.inverse else None,
            "reason": self.reason,
        }


PatchHandler = Callable[[Dict[str, Any], Path, str], PatchResult]


ALLOWED_OPS: Dict[str, PatchHandler] = {}


def register_op(name: str, handler: PatchHandler) -> None:
    """Register a new patch op. Adding ops is how Domains extend authority."""
    if name in ALLOWED_OPS:
        raise ValueError(f"op {name!r} is already registered")
    ALLOWED_OPS[name] = handler


# ---------------------------------------------------------------------------
# Bundled ops: generic JSON-list mutations
# ---------------------------------------------------------------------------


def _read_list(path: Path) -> List[List[Any]]:
    if not path.exists():
        return []
    with path.open("r", encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, list):
        raise ValueError(f"{path} does not hold a top-level JSON list")
    return [list(item) if isinstance(item, list) else [item] for item in data]


def _write_list(path: Path, items: List[List[Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        json.dump(items, f, indent=2)
        f.write("\n")


def _json_append_to_list(
    payload: Dict[str, Any],
    repo_root: Path,
    target_path: str,
) -> PatchResult:
    """Append ``[key, value]`` to a JSON list file."""
    key = payload.get("key")
    value = payload.get("value")
    if key is None or value is None:
        return PatchResult(
            success=False,
            target_path=target_path,
            inverse=None,
            reason="key and value are required",
        )
    target = repo_root / target_path
    items = _read_list(target)
    if [key, value] in items:
        return PatchResult(
            success=False,
            target_path=target_path,
            inverse=None,
            reason="entry already present",
        )
    items.append([key, value])
    _write_list(target, items)
    return PatchResult(
        success=True,
        target_path=target_path,
        inverse=Patch(
            op="json_remove_from_list",
            payload={"key": key, "value": value},
            target_path=target_path,
            description=f"remove [{key!r}, {value!r}]",
        ),
        reason=f"appended [{key!r}, {value!r}]",
    )


def _json_remove_from_list(
    payload: Dict[str, Any],
    repo_root: Path,
    target_path: str,
) -> PatchResult:
    """Remove a specific ``[key, value]`` pair from a JSON list file."""
    key = payload.get("key")
    value = payload.get("value")
    target = repo_root / target_path
    items = _read_list(target)
    pair = [key, value]
    if pair not in items:
        return PatchResult(
            success=False,
            target_path=target_path,
            inverse=None,
            reason="entry not found",
        )
    items = [it for it in items if it != pair]
    _write_list(target, items)
    return PatchResult(
        success=True,
        target_path=target_path,
        inverse=Patch(
            op="json_append_to_list",
            payload={"key": key, "value": value},
            target_path=target_path,
            description=f"re-append [{key!r}, {value!r}]",
        ),
        reason=f"removed [{key!r}, {value!r}]",
    )


register_op("json_append_to_list", _json_append_to_list)
register_op("json_remove_from_list", _json_remove_from_list)


def apply_patch(
    patch: Patch,
    repo_root: str | Path,
    mutable_paths: List[str],
) -> PatchResult:
    """Apply ``patch`` rooted at ``repo_root``, gated on ``mutable_paths``.

    Returns a ``PatchResult``. Refuses without touching the filesystem when:
    - ``patch.op`` is not in ``ALLOWED_OPS``,
    - or ``patch.target_path`` is not in ``mutable_paths``.
    """
    if patch.op not in ALLOWED_OPS:
        return PatchResult(
            success=False,
            target_path=patch.target_path,
            inverse=None,
            reason=f"op {patch.op!r} is not in ALLOWED_OPS",
        )
    if patch.target_path not in mutable_paths:
        return PatchResult(
            success=False,
            target_path=patch.target_path,
            inverse=None,
            reason=f"target {patch.target_path!r} not in mutable_paths",
        )
    handler = ALLOWED_OPS[patch.op]
    return handler(patch.payload, Path(repo_root), patch.target_path)


__all__ = [
    "Patch",
    "PatchResult",
    "ALLOWED_OPS",
    "PatchHandler",
    "register_op",
    "apply_patch",
]
