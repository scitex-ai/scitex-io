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
# Standalone install (pip install scitex-io):
import scitex_io as sio

# Umbrella install (pip install scitex):
import scitex.io as sio
```

Both forms resolve to the same module. Examples below use `sio` which
works for either. See `SKILL.md` for the dual-install rationale.

## save()

```python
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
# In script ~/proj/scripts/analysis.py:
sio.save(df, "results.csv")
# → ~/proj/scripts/analysis_out/results.csv

# Absolute path bypasses routing:
sio.save(df, "/data/shared/results.csv")
# → /data/shared/results.csv
```

### use_caller_path

By default (`True`), `save()` walks up the call stack, skips every frame inside a scitex package (`scitex`, `scitex_*`), and uses the **first other frame** as the script path. `False` uses the **immediate caller**, even a scitex package.

Your own wrapper is not skipped, with either value:

```python
# File: ~/proj/mylib/helpers.py
def save_results(df, path):
    sio.save(df, "results.csv")  # → ~/proj/mylib/helpers_out/results.csv
    sio.save(df, path)           # let the calling script pass an absolute path
```

### symlink_from_cwd

After saving to the auto-routed path, creates a **symlink from your current working directory** back to the saved file. Useful when you want quick access from cwd.

```python
# cwd: ~/proj/
# Script: ~/proj/scripts/analysis.py

sio.save(df, "results.csv", symlink_from_cwd=True)
# Saves to:    ~/proj/scripts/analysis_out/results.csv
# Symlinks:    ~/proj/results.csv → ~/proj/scripts/analysis_out/results.csv
```

### symlink_to

Creates a symlink at a **specific path** pointing to the saved file.

```python
sio.save(fig, "fig1.png", symlink_to="/data/latest/fig1.png")
# Saves to:    ~/proj/scripts/analysis_out/fig1.png
# Symlinks:    /data/latest/fig1.png → ~/proj/scripts/analysis_out/fig1.png

# Combine both:
sio.save(df, "results.csv", symlink_from_cwd=True, symlink_to="/shared/results.csv")
# Saves to:    ~/proj/scripts/analysis_out/results.csv
# Symlinks:    ~/proj/results.csv → (saved file)
#              /shared/results.csv → (saved file)
```

### no_csv

Image saves (`.png`, `.jpg`, `.gif`, `.tiff`, `.tif`, `.svg`, `.pdf`) export a companion `.csv` when the figure or one of its axes has an `export_as_csv()` method. Disable with `no_csv=True`. A plain matplotlib figure has none, so only the image is written.

A figrecipe / `scitex.plt` figure writes its recipe and data instead; disable with `save_recipe=False`.

```python
sio.save(fig, "plot.png")                    # → plot.png + plot.yaml + plot_data/
sio.save(fig, "plot.png", save_recipe=False) # → plot.png only
```

### dry_run

Simulates the save without writing any files. Prints the resolved path.

```python
sio.save(df, "results.csv", dry_run=True)
# Prints: (dry run) Saved to: ./scripts/analysis_out/results.csv
```

### f-string paths

Paths starting with `f"` or `f'` are evaluated with the caller's variables:

```python
epoch = 10
sio.save(model, 'f"model_epoch_{epoch}.pt"')
# → analysis_out/model_epoch_10.pt
```

## load()

```python
def load(
    lpath,
    ext=None,
    show=False,
    verbose=False,
    cache=True,
    **kwargs,
) -> Any:
```

- Glob patterns (`*`, `?`, `[`) load all matches as list
- `ext=` overrides extension detection
- `cache=True` (default) caches by path + mtime + size; which types are really
  cached: [13_cache](13_cache.md)
- Symlinks resolved automatically

```python
df = sio.load("data.csv")              # single file
dfs = sio.load("results/*.csv")        # glob → list
arr = sio.load("data.h5", key="/grp")  # HDF5 with key
```

## Two-tier registry

```python
from scitex_io import register_saver, register_loader

# Decorator form
@register_saver(".custom")
def save_custom(obj, path, **kwargs):
    ...

@register_loader(".custom")
def load_custom(path, **kwargs):
    ...

# Direct form
register_saver(".custom", my_fn)
register_loader(".custom", my_fn)
```

- **Built-in** handlers: registered at import (lower priority)
- **User** handlers: override built-ins (higher priority)
- `unregister_saver(ext)` / `unregister_loader(ext)` to remove
- `list_formats()` shows both tiers
