# Changelog

## [0.1.0] — initial release

### Added
- **`Domain` abstraction** with global registry (`register_domain`, `get_domain`, `list_domains`)
- **`Patch` + `ALLOWED_OPS` + `apply_patch`** with op allowlist + path allowlist gates
- **Bundled ops** `json_append_to_list` and `json_remove_from_list` with inverses
- **`register_op`** for tools to add their own structured ops
- **`create_sandbox` / `run_validation` / `promote_files`** sandbox primitives
- **OEC primitives** `observe` / `evaluate` / `validate_change`
- **`run_self_modification`** — closed OEC loop with sandbox-then-promote semantics
- **File-backed `version_registry`** with rollback patch per promoted mutation
- **`readiness` scorer** — 5-question gate with verdict (READY / INVEST_TO_BE_READY / WRONG_TOOL)
- **`flywheel` CLI** with `readiness`, `list`, `run` subcommands
- **19 tests** covering allowlist enforcement, JSON-list op round-trips, OEC primitives, full self-modification loop with rollback on regression
