"""
flywheel-loop — a closed-loop self-improvement substrate.

The substrate runs an OEC loop (Observe → Evaluate → Control → Validate)
over any artifact that meets five readiness conditions:

1. an automated golden oracle,
2. a bounded mutation surface,
3. a cheap sandbox,
4. reversible structured operations,
5. cheap observations.

Run ``flywheel readiness`` to score your candidate artifact, then write a
``Domain`` that tells the substrate where the goldens and the mutable
data files live.

Public API:

* ``Domain`` — bundle of ontology + golden cases + extractor + validators
  + ``mutable_paths`` allowlist.
* ``Patch`` / ``apply_patch`` / ``ALLOWED_OPS`` — structured, allowlisted,
  reversible mutations.
* ``run_self_modification(domain)`` — the closed loop.
* ``create_sandbox`` / ``apply_bounded_change`` / ``run_validation`` —
  sandbox primitives shared by every Domain.
"""
from flywheel_loop.domains import (
    Domain,
    get_domain,
    list_domains,
    register_domain,
)
from flywheel_loop.patches import (
    ALLOWED_OPS,
    Patch,
    PatchResult,
    apply_patch,
    register_op,
)
from flywheel_loop.sandbox_runner import (
    apply_bounded_change,
    cleanup_sandbox,
    create_sandbox,
    promote_files,
    run_validation,
)
from flywheel_loop.self_modification import run_self_modification

__version__ = "0.1.0"

__all__ = [
    "Domain",
    "Patch",
    "PatchResult",
    "ALLOWED_OPS",
    "apply_patch",
    "register_op",
    "register_domain",
    "get_domain",
    "list_domains",
    "create_sandbox",
    "apply_bounded_change",
    "cleanup_sandbox",
    "run_validation",
    "promote_files",
    "run_self_modification",
    "__version__",
]
