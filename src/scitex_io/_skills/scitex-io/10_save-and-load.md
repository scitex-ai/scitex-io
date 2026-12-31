---
description: |
  [TOPIC] Save and load
  [DETAILS] Core save/load API with two-tier format registry and custom
  format registration. Includes the save/load path-asymmetry gotcha
  every new user and agent hits.
tags: [scitex-io-save-and-load, scitex-io, scitex-package]
---

# Save and Load

> The save/load **round-trip gotcha** (`save()` auto-routes,
> `load()` doesn't) is covered in [02_quick-start.md](02_quick-start.md)
> and [16_path-resolution.md](16_path-resolution.md). This page is the
> reference for the full save/load surface.

## Import

```python
import scitex_io as sio
```

With the SciTeX umbrella installed, `import scitex.io as sio` also works.
Run each example as a script in an empty working directory.

## save()

```text
def save(
    obj,
    specified_path,
    makedirs=True,
    verbose=True,
    symlink_from_cwd=False,
    symlink_to=None,
    dry_run=False,
    no_csv=False,
    use_caller_path=True,
    **kwargs,
) -> Path:
```

- Format auto-detected from extension
- `makedirs=True` creates parent directories
- Observer kwargs `track=False`, `derived_from=[path|loaded obj]` (declared
  inputs, clew level-2 slice) — see [17_provenance-hooks](17_provenance-hooks.md)
- Returns the `Path` of the saved file (`None` with `dry_run=True`); on error it
  logs and re-raises the original exception

### Auto path routing

When `specified_path` is relative, the output directory is auto-determined:

| Context | Output directory | Example |
|---------|-----------------|---------|
| Script `analysis.py` | `analysis_out/{path}` | `analysis_out/results.csv` |
| Notebook `exp.ipynb` | `exp_out/{path}` | `exp_out/fig.png` |
| Interactive/IPython | `$SCITEX_DIR/io/runtime/cache/{path}` (default `~/.scitex/io/runtime/cache/`) | `~/.scitex/io/runtime/cache/data.csv` |
| Absolute path | Used as-is | `/data/output/results.csv` |

```python
from pathlib import Path
import scitex_io as sio

path = sio.save({"status": "ok"}, "results.json")
assert path.parent.name == Path(__file__).stem + "_out"

# An absolute path bypasses routing.
destination = Path("shared/results.json").absolute()
assert sio.save({"status": "ok"}, destination) == destination
```

### use_caller_path

By default (`True`), `save()` walks up the call stack, skips every frame inside a scitex package (`scitex`, `scitex_*`), and uses the **first other frame** as the script path. `False` uses the **immediate caller**, even a scitex package.

Your own wrapper is not skipped, with either value:

```python
from pathlib import Path
import scitex_io as sio

def save_results(records, path):
    return sio.save(records, Path(path).absolute())

assert save_results([1, 2, 3], "results.json") == Path("results.json").absolute()
```

### symlink_from_cwd

After saving to the auto-routed path, creates a **symlink from your current working directory** back to the saved file. Useful when you want quick access from cwd.

```python
from pathlib import Path
import scitex_io as sio

path = sio.save({"status": "ok"}, "results.json", symlink_from_cwd=True)
link = Path("results.json")
assert link.is_symlink() and link.resolve() == path.resolve()
```

### symlink_to

Creates a symlink at a **specific path** pointing to the saved file.

```python
from pathlib import Path
import scitex_io as sio

latest = Path("latest.json")
path = sio.save(
    {"status": "ok"}, "results.json", symlink_from_cwd=True, symlink_to=latest
)
assert latest.resolve() == Path("results.json").resolve() == path.resolve()
```

### no_csv

Image saves (`.png`, `.jpg`, `.gif`, `.tiff`, `.tif`, `.svg`, `.pdf`) export a companion `.csv` when the figure or one of its axes has an `export_as_csv()` method. Disable with `no_csv=True`. A plain matplotlib figure has none, so only the image is written.

The following example requires figrecipe. A figrecipe / `scitex.plt` figure writes its recipe and data instead; disable with `save_recipe=False`.

```python
import figrecipe as fr
import scitex_io as sio

fig, ax = fr.subplots()
ax.plot([1, 2], [3, 4])
with_recipe = sio.save(fig, "plot.png")
image_only = sio.save(fig, "image_only.png", save_recipe=False)
assert with_recipe.with_suffix(".yaml").is_file()
assert image_only.is_file() and not image_only.with_suffix(".yaml").exists()
```

### dry_run

Simulates the save without writing any files. Prints the resolved path.

```python
from pathlib import Path
import scitex_io as sio

assert sio.save({"status": "ok"}, "results.json", dry_run=True) is None
assert not Path(Path(__file__).stem + "_out", "results.json").exists()
```

### f-string paths

Paths starting with `f"` or `f'` are evaluated with the caller's variables:

```python
import scitex_io as sio

epoch = 10
path = sio.save({"epoch": epoch}, 'f"checkpoint_{epoch}.json"')
assert path.name == "checkpoint_10.json"
```

## load()

```text
def load(
    lpath,
    ext=None,
    show=False,
    verbose=False,
    cache=None,
    **kwargs,
) -> Any:
```

- Glob patterns (`*`, `?`, `[`) load all matches as list
- `ext=` overrides extension detection
- `cache=` has no effect any more: [13_cache](13_cache.md)
- Symlinks resolved automatically

```python
import pandas as pd
import scitex_io as sio

first = sio.save(pd.DataFrame({"value": [1]}), "results/run_1.csv")
sio.save(pd.DataFrame({"value": [2]}), "results/run_2.csv")
assert sio.load(first)["value"].tolist() == [1]
assert [frame["value"].iloc[0] for frame in sio.load(first.parent / "*.csv")] == [1, 2]
```

To select one HDF5 dataset, pass `key="/group/dataset"` to `load()`.
This example requires h5py.

```python
import h5py
import scitex_io as sio

with h5py.File("data.h5", "w") as store:
    store["group/dataset"] = [1, 2, 3]

assert sio.load("data.h5", key="/group/dataset").tolist() == [1, 2, 3]
```

## Two-tier registry

```python
from pathlib import Path
import scitex_io as sio

# Decorator form
@sio.register_saver(".custom")
def save_custom(obj, path, **kwargs):
    Path(path).write_text(obj, encoding="utf-8")

@sio.register_loader(".custom")
def load_custom(path, **kwargs):
    return Path(path).read_text(encoding="utf-8")

path = sio.save("hello", "message.custom")
assert sio.load(path) == "hello"

# Direct form
sio.register_saver(".alternate", save_custom)
sio.register_loader(".alternate", load_custom)
path = sio.save("hello", "message.alternate")
assert sio.load(path) == "hello"
```

- **Built-in** handlers: registered at import (lower priority)
- **User** handlers: override built-ins (higher priority)
- `unregister_saver(ext)` / `unregister_loader(ext)` to remove
- `list_formats()` shows both tiers
