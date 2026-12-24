---
description: |
  [TOPIC] Environment variables
  [DETAILS] Every SCITEX_* env var read by scitex-io at runtime: provenance
  strictness, notebook path and warning, state directory, skills target.
tags: [scitex-io-env-vars, scitex-io, scitex-package]
---

# scitex-io — Environment Variables

## User-facing knobs

| Variable | Purpose | Default | Type |
|---|---|---|---|
| `SCITEX_IO_STRICT_PROVENANCE` | `1`/`true`/`yes`/`on`: any provenance loss (raising observer hook, missing output, failed sidecar scan) raises `scitex_io.ProvenanceError` instead of a one-time WARNING. See [17_provenance-hooks](17_provenance-hooks.md). | unset (warn + count) | bool |
| `SCITEX_IO_QUIET_NOTEBOOK_WARN` | Silence the once-per-process hint when a notebook path cannot be detected. | unset | bool (presence) |
| `SCITEX_NOTEBOOK_PATH` | Path of the running notebook, when it cannot be detected. See [16_path-resolution](16_path-resolution.md). | unset | path |
| `SCITEX_DIR` | State directory: REPL saves and `cache()` go to `$SCITEX_DIR/io/runtime/cache/`. | `~/.scitex` | path |
| `SCITEX_IO_SKILLS_DEST` | Target of `scitex-io skills install`. | `~/.scitex/dev/skills/` (deprecated fallback) | path |

## Notes

- Only the user-facing knobs above are meant to be set by end users.
- Add any future user-facing knobs under the `SCITEX_IO_*` prefix per ecosystem convention.

## Audit

```bash
grep -rhoE 'SCITEX_[A-Z0-9_]+' $HOME/proj/scitex-io/src/ | sort -u
```
