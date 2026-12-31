---
description: |
  [TOPIC] Path resolution
  [DETAILS] Auto save-path routing in scitex-io and scitex.path
  utilities for path splitting, finding, versioning, and symlinks.
tags: [scitex-io-path-resolution, scitex-io, scitex-package]
---

# Path Resolution

## Auto save-path routing (scitex-io)

`sio.save(obj, "relative/path.csv")` auto-routes the actual write
location based on caller context:

| Context | Output directory |
|---------|-----------------|
| Script | `{script_name}_out/{path}` (e.g. `analysis_out/results.csv`) |
| Jupyter (`*.ipynb`) | `{notebook_dir}/{notebook_base}_out/{path}` (see "Jupyter notebook routing" below) |
| Interactive REPL | `$SCITEX_DIR/io/runtime/cache/{path}` (default `~/.scitex/io/runtime/cache/`) |
| Absolute path | Used as-is, no routing |

Inside a SciTeX session, pass an absolute path under the run directory
when that is where you want the file to land.

### The round-trip gotcha (important for new users + agents)

`save()` routes by caller context. `load()` resolves relative paths
from the working directory. For a round trip, pass the returned path to
`load()`. Use `symlink_from_cwd=True` when you also want a link in the
working directory.

Save this as `analysis.py` and run it from an empty working directory.

```python
from pathlib import Path
import scitex_io as sio

record = {"count": 3}
saved_path = sio.save(record, "results.json")
assert saved_path.parent.name == "analysis_out"
assert not Path("results.json").exists()
assert sio.load(saved_path) == record

sio.save(record, "linked-results.json", symlink_from_cwd=True)
assert Path("linked-results.json").is_symlink()
assert sio.load("linked-results.json") == record
```

In a SciTeX session, the same returned-path pattern works for outputs saved
in the run directory.

### Jupyter notebook routing

Convention:

```
<dir>/<stem>.ipynb         →   sio.save(obj, "name.ext")
                                    ↓
<dir>/<stem>_out/name.ext
```

i.e. each notebook gets a sibling `<stem>_out/` directory in the same
folder. To make this work, scitex-io needs to recover the notebook's
own filename from inside the kernel — a hard problem because the
kernel runs in a separate process from the notebook UI / nbconvert
driver.

**Detection layers** (first hit wins, see
`scitex_io._notebook.resolve_notebook`):

1. `SCITEX_NOTEBOOK_PATH` env var — explicit override (relative paths
   resolve against the kernel's cwd; must be an existing `.ipynb`).
2. `__vsc_ipynb_file__` — VS Code Jupyter injects this into the
   user namespace.
3. `__session__` global / `$JPY_SESSION_NAME` — set for kernels a
   Jupyter server (Lab / Notebook) starts.
4. A `*.ipynb` argument of the process that LAUNCHED the kernel
   (`$JPY_PARENT_PID`, else the parent pid), relative to that
   process's cwd — covers `jupyter nbconvert --execute`, `papermill`,
   `jupyter execute` and nbclient scripts. Accepted only when that
   notebook's code cells contain the cell being executed, so a
   launcher naming a different notebook is never trusted. (The kernel's
   own `sys.argv` is `ipykernel_launcher -f …` and is never used.)
5. A running Jupyter server is asked which notebook owns the kernel
   (`scitex_context.get_notebook_path`).

This is the SAME rule scitex-session uses for `@session` in a notebook,
so `save()` and the session agree on `<stem>_out/`. Both repositories
run the byte-identical `tests/**/conformance/notebook-path-vectors.json`
(+ `run_notebook_vectors.py`); a change to the rule must update both
implementations and those files in both repositories together.

**If none match**, scitex-io falls back to `<cwd>/notebook_out/` and
logs a one-time WARNING naming the sources it tried and how to fix it.
Silence with `SCITEX_IO_QUIET_NOTEBOOK_WARN=1`.

**Explicit override:** with `nbconvert`, a registered kernel matching
`demo.ipynb`, and the notebook in your working directory, pass the path
to a launcher that hides it. Python notebooks typically use an
`ipykernel` kernel.

```bash
SCITEX_NOTEBOOK_PATH=demo.ipynb \
  jupyter nbconvert --to notebook --execute --output demo.executed.ipynb demo.ipynb
```

**Recommended for in-cell usage that needs to be portable:** pass an
absolute path to `sio.save` — it bypasses routing entirely.

```python
from pathlib import Path
import scitex_io as sio

output = Path.cwd() / "_assets" / "demo.json"
assert sio.save({"count": 3}, output) == output
```

## scitex_io path utilities

```python
from pathlib import Path
from scitex_io import path

folder = Path("versions")
folder.mkdir(exist_ok=True)
for name in ("model_v002.pt", "model_v010.pt"):
    path.touch(folder / name)

assert path.split_fpath("data/file.txt") == ("data/", "file", ".txt")
assert Path(path.find_latest(folder, "model", ".pt")).name == "model_v010.pt"
assert len(path.find(folder, type="f", exp="*.pt")) == 2
```

Call `path.find_the_git_root_dir()` from inside a
Git working tree. The umbrella package also provides `scitex.path` for
version names, symlinks, and other path operations.
