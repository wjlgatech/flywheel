"""
Sandbox primitives.

A sandbox is an isolated copy of a directory under ``tempfile.mkdtemp``
where a candidate patch can be applied and validated before promotion.
The host process never directly mutates the live tree until validators
have run against the sandbox copy.

The substrate is source-tree-agnostic: the caller supplies which
directory to copy via ``source_dir`` (defaults to the caller's CWD).

Validators are plain callables ``sandbox_path -> {"name", "success",
...}``. ``run_validation`` aggregates a list of them.
"""
from __future__ import annotations

import os
import shutil
import tempfile
from typing import Any, Callable, Dict, List, Optional

Validator = Callable[[str], Dict[str, Any]]


def create_sandbox(
    source_dir: Optional[str] = None,
    prefix: str = "flywheel_sandbox_",
) -> str:
    """Create a sandbox dir containing a fresh copy of ``source_dir``.

    Parameters
    ----------
    source_dir : str, optional
        Directory to copy into the sandbox. Defaults to the caller's
        current working directory (``os.getcwd()``).
    prefix : str
        Prefix for the temp dir name.
    """
    sandbox_dir = tempfile.mkdtemp(prefix=prefix)
    src = source_dir or os.getcwd()
    target = os.path.join(sandbox_dir, "repo")
    shutil.copytree(src, target, dirs_exist_ok=False, ignore=shutil.ignore_patterns(
        "__pycache__", ".git", ".pytest_cache", ".venv", "venv", "node_modules", "sandboxes",
    ))
    return target


def apply_bounded_change(
    sandbox_path: str,
    change_callback: Callable[[str], None],
) -> None:
    """Run ``change_callback(sandbox_path)`` against the sandbox copy."""
    change_callback(sandbox_path)


def run_validation(
    sandbox_path: str,
    validators: List[Validator],
) -> Dict[str, Any]:
    """Run ``validators`` against the sandbox; aggregate to a single result."""
    results = [v(sandbox_path) for v in validators]
    return {
        "success": all(r.get("success") for r in results),
        "validators": results,
    }


def promote_files(
    sandbox_path: str,
    repo_root: str,
    changed_files: Dict[str, Any],
) -> Dict[str, Any]:
    """Copy specified files from the sandbox back into the live tree.

    ``changed_files`` is ``{relative_path: True}`` (only truthy values
    are promoted). Returns a summary.
    """
    promoted: List[str] = []
    skipped: List[str] = []
    for rel_path, flag in (changed_files or {}).items():
        if not flag:
            skipped.append(rel_path)
            continue
        src = os.path.join(sandbox_path, rel_path)
        dst = os.path.join(repo_root, rel_path)
        if not os.path.isfile(src):
            skipped.append(rel_path)
            continue
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copy2(src, dst)
        promoted.append(rel_path)
    return {"promoted": promoted, "skipped": skipped}


def cleanup_sandbox(sandbox_path: str) -> None:
    """Remove the sandbox directory (and its parent temp dir)."""
    parent = os.path.dirname(sandbox_path)
    shutil.rmtree(parent, ignore_errors=True)


__all__ = [
    "Validator",
    "create_sandbox",
    "apply_bounded_change",
    "run_validation",
    "promote_files",
    "cleanup_sandbox",
]
