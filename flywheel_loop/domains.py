"""
Pluggable Domain abstraction.

A ``Domain`` bundles everything the OEC loop needs to operate on a
particular artifact:

* ``ontology`` — the reference state the system classifies against
  (a dict of arbitrary shape interpreted by the extractor).
* ``golden_cases`` — list of ``{input, expected_output}`` invariants.
  A mutation is beneficial iff golden accuracy doesn't regress.
* ``extractor`` — callable ``input -> result`` used in the host
  process for baseline observation. ``input`` is whatever the domain's
  golden cases use; ``result`` must include a ``decision`` and (for
  classification) a ``mechanism`` field nested under ``knowledge``.
* ``validators`` — list of callables ``sandbox_path -> {"success", ...}``
  run in the sandbox after a patch is applied. Aggregate must succeed.
* ``mutable_paths`` — allowlist of repo-relative file paths that
  patches are permitted to touch. Anything outside this list is
  refused at patch-application time.

There is no built-in domain. Each application registers its own —
typically one for the artifact under improvement (e.g. neuro-os
registers ``neuroscience_v1``, a code-style tool would register
``ruff_config_v1``).
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List

Validator = Callable[[str], Dict[str, Any]]
Extractor = Callable[[Any], Dict[str, Any]]


@dataclass
class Domain:
    name: str
    ontology: Dict[str, Any]
    golden_cases: List[Dict[str, Any]]
    extractor: Extractor
    validators: List[Validator]
    mutable_paths: List[str] = field(default_factory=list)


_REGISTRY: Dict[str, Domain] = {}


def register_domain(domain: Domain) -> None:
    if domain.name in _REGISTRY:
        raise ValueError(f"domain {domain.name!r} already registered")
    _REGISTRY[domain.name] = domain


def get_domain(name: str) -> Domain:
    if name not in _REGISTRY:
        raise KeyError(
            f"unknown domain {name!r}; registered: {list(_REGISTRY)}"
        )
    return _REGISTRY[name]


def list_domains() -> List[str]:
    return list(_REGISTRY)


def unregister_domain(name: str) -> None:
    """Remove a domain from the registry (mostly used by tests)."""
    _REGISTRY.pop(name, None)


__all__ = [
    "Domain",
    "Validator",
    "Extractor",
    "register_domain",
    "get_domain",
    "list_domains",
    "unregister_domain",
]
