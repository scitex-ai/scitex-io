---
description: |
  [TOPIC] scitex-io CLI reference
  [DETAILS] Every subcommand with concrete examples — show-info, load-configs, list-reading-changes, list-python-apis, mcp, skills, docs, --version, print-/install-shell-completion. Plus --help-recursive for the full tree.
tags: [scitex-io-cli-reference]
---

# CLI Reference

Run `scitex-io --help` for the live command list, or
`scitex-io --help-recursive` to dump help for every subcommand at
once.

## Top-level options

```bash
scitex-io --version            # print version
scitex-io -V
scitex-io --help               # categorized command list
scitex-io --help-recursive     # all commands and subcommands
scitex-io --json show-info     # JSON output, same as: scitex-io show-info --json
```

## Core I/O

```bash
scitex-io show-info                       # number of registered formats
scitex-io show-info -v                    # + their extensions
scitex-io load-configs                    # load ./config/*.yaml and pretty-print
scitex-io load-configs -d ./my_configs    # custom config directory
scitex-io load-configs --json             # JSON output
scitex-io list-reading-changes ./data     # what load reads differently since 0.12.0
scitex-io list-reading-changes --count-only ./data   # numbers only: no names, no values
scitex-io list-reading-changes ./data --json   # exit code 0: nothing, 1: found, 2: wrong call
```

## Integration

```bash
scitex-io list-python-apis -vv            # public API with signatures
scitex-io mcp start                       # serve MCP over stdio (needs [mcp] extra)
scitex-io mcp install                     # print the MCP client configuration (--json)
scitex-io mcp doctor                      # MCP health check
scitex-io mcp list-tools -vv              # MCP tools with parameters
```

## Skills (agent-facing docs)

```bash
scitex-io skills list                     # list bundled skill pages
scitex-io skills list --json
scitex-io skills get 02_quick-start       # print one skill page
scitex-io skills get 10_save-and-load --json

# Install into ~/.scitex/skills/io/public/scitex-io/ (via scitex-dev),
# linked into ~/.agents/skills/ (read by Codex) and ~/.claude/skills/
scitex-io skills install
scitex-io skills install --dry-run        # preview without writing
scitex-io skills install --dest DIR       # flat symlink into DIR/scitex-io/
scitex-io skills install --dest DIR --no-link  # flat copy instead of symlink
```

For a flat install, choose a destination outside the source directory.
The install target must not contain the bundled skills or sit inside them.
Use `--dry-run` to check the destination first.

## Utility

```bash
scitex-io --version                       # print the version
scitex-io print-shell-completion --shell bash    # print a completion script
eval "$(scitex-io print-shell-completion --shell zsh)"   # activate in this shell
scitex-io install-shell-completion --shell fish  # write a drop-in file (rc files untouched)
scitex-io install-shell-completion --dry-run     # preview the target path
```

## Bundled documentation

```bash
scitex-io docs list
scitex-io docs get api
scitex-io docs get quickstart --json
```

## See also

- [03_python-api.md](03_python-api.md) — same surface in Python
- [20_env-vars.md](20_env-vars.md) — `SCITEX_IO_*` variables
- Full RTD: <https://scitex-io.readthedocs.io/en/latest/cli.html>
