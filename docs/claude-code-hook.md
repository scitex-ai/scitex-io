# Claude Code integration as a hook

Use the [scitex-io PostToolUse hook](../examples/scitex_io_lint.sh) to run I/O
lint rules after Claude Code edits a Python file. The hook needs `scitex-dev`
on your PATH. It is installed as a dependency of `scitex-io`.

From a checkout of this repository, install the hook script.

```bash
mkdir -p ~/.claude/hooks/post-tool-use
install -m 755 examples/scitex_io_lint.sh ~/.claude/hooks/post-tool-use/scitex_io_lint.sh
```

Merge the hook entry into `~/.claude/settings.json` or into the project's
`.claude/settings.json` to enable it for that project.

```json
{
  "hooks": {
    "PostToolUse": [
      {
        "matcher": "Edit|Write|MultiEdit",
        "hooks": [
          { "type": "command", "command": "~/.claude/hooks/post-tool-use/scitex_io_lint.sh" }
        ]
      }
    ]
  }
}
```

The hook reports lint messages on stderr and returns exit code 2 for errors.
I/O rules are advisory by default and are promoted to errors in projects
configured with `project-type: research`. See the
[I/O lint rules](../src/scitex_io/_skills/scitex-io/21_linting-rules.md)
for details and migration examples.
