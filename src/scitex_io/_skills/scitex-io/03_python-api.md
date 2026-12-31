---
description: |
  [TOPIC] scitex-io Python API surface
  [DETAILS] Top-level public symbols (save/load, registry, configs, glob, cache, metadata, path, utilities) with one-line summaries and links to deep-dive sub-skills.
tags: [scitex-io-python-api]
---

# Python API

Core functions below are available from `scitex_io` (or the umbrella's
`scitex.io`). ZIP bundle operations use the `scitex_io.bundle` namespace.

## Core I/O

```python
import pandas as pd
from scitex_io import load, save

frame = pd.DataFrame({"count": [1, 2]})
saved_path = save(frame, "results.csv")
assert load(saved_path).equals(frame)
```

Common kwargs: `symlink_from_cwd=True`, `symlink_to=<path>`,
`no_csv=True` (skip the figure-CSV companion), `dry_run=True`,
`use_caller_path=True` (default: skip scitex packages when looking for the
calling script).

Deep dive: [10_save-and-load.md](10_save-and-load.md).

## Old files and results

Run this in a directory containing `data/` with existing inputs to inspect.

```python
from scitex_io import list_reading_changes

result = list_reading_changes("./data")   # only reads; also takes a list of paths
for change in result["changes"]:          # what load reads differently since 0.12.0
    print(change["file"], change["line"], change["place"], change["message"])
result["not_checked"]                     # files left out, with the reason
result["not_visible"]                     # what this function cannot find

list_reading_changes("./data", count_only=True)   # numbers only: no names, no values
```

## ZIP bundle updates

For an existing ZIP bundle, append mode preserves untouched payloads, member
metadata and the archive comment. Run in a directory with an
`existing.plot.zip` archive containing a `spec.json` object. Try the example
on a copy if you want to keep the original specification.

```python
from scitex_io.bundle import ZipBundle

with ZipBundle("existing.plot.zip", mode="a") as bundle:
    spec = bundle.read_json("spec.json")
    spec["title"] = "Updated"
    bundle.write_json("spec.json", spec)
```

Changes commit on successful context exit. Exceptions or an explicit `close()`
discard pending changes. Use `mode="w"` only to intentionally replace contents.
This API edits ZIP members; it does not migrate legacy bundle schemas.
A killed process can leave its unfinished `.<random name>.zip` beside the bundle.

## Format registry

```python
from pathlib import Path
from scitex_io import load, register_loader, register_saver, save

@register_saver(".myfmt")
def _save_myfmt(obj, path, **kwargs):
    Path(path).write_text(obj, encoding="utf-8")

@register_loader(".myfmt")
def _load_myfmt(path, **kwargs):
    return Path(path).read_text(encoding="utf-8")

assert load(save("ready", "events.myfmt")) == "ready"
```

Use `list_formats()` and `register_info()` to inspect the registry.
`get_saver()` and `get_loader()` retrieve a handler by extension.
`unregister_saver()` and `unregister_loader()` remove user registrations.

Deep dive: [18_custom-formats.md](18_custom-formats.md) and
[15_supported-formats.md](15_supported-formats.md).

## Project configuration

Create `config/paths.yaml` containing `data_dir: ./data` before running this
example from the project directory.

```python
from scitex_io import load_configs

CONFIG = load_configs()              # ./config/*.yaml → DotDict
assert CONFIG.PATHS.DATA_DIR == "./data"
CONFIG = load_configs(IS_DEBUG=True) # promotes DEBUG_* keys
```

Deep dive: [11_centralized-config.md](11_centralized-config.md).

## Glob with natural sort

```python
from scitex_io import glob, parse_glob

paths = glob("data/**/*.csv")                          # natural-sorted
paths = glob("results/exp[12]/*.npy")                  # character class; {a,b} is NOT expanded
paths, parsed = parse_glob("sub_{id}/ses_{ses}/*.vhdr")
```

Deep dive: [14_glob.md](14_glob.md).

## Caching

Run this example in a fresh working directory so it creates its own cache.

```python
from scitex_io import cache

var1, var2 = "control", 3
assert cache("my_experiment", "var1", "var2", cache_root="demo_cache") == ("control", 3)
```

Deep dive: [13_cache.md](13_cache.md).

## Metadata embedding

Use an existing PNG you can modify in place.

```python
from scitex_io import embed_metadata, read_metadata, has_metadata

embed_metadata("figure.png", {"experiment": "exp_042", "accuracy": 0.94})
assert read_metadata("figure.png")["experiment"] == "exp_042"
assert has_metadata("figure.png")
```

Supports PNG (tEXt), JPEG (EXIF), SVG (XML), PDF (`/Subject` field).

Deep dive: [12_metadata-embedding.md](12_metadata-embedding.md).

## Path utilities

```python
from scitex_io import path

path.split_fpath("data/file.txt")    # → ("data/", "file", ".txt")
path.find(".", type="f", exp="*.csv")
path.find_latest(".", "model", ".pt")
```

Inside a Git working tree, use `path.find_the_git_root_dir()`.

Deep dive: [16_path-resolution.md](16_path-resolution.md).

## Save utilities

```python
from scitex_io import (
    save_image, save_text, save_mp4,
    save_listed_dfs_as_csv, save_listed_scalars_as_csv,
    save_optuna_study_as_csv_and_pngs,
    compress_hdf5,
)
```

These are the targeted savers behind `save()`'s extension dispatch;
call directly for advanced flags. Each one fires the post-save hook
(scitex-clew records the file as a session output) with the written
file's realpath, for relative and absolute paths alike, and accepts
`track=` / `derived_from=` like `save()`. Unlike `save()`, a relative
path is relative to the current working directory (no `<script>_out/`
anchoring). See [17_provenance-hooks.md](17_provenance-hooks.md).

Exception: `save_optuna_study_as_csv_and_pngs(study, "out_dir/")` takes no
`track=` / `derived_from=`, resolves relative paths like `save()`, and needs the
trailing slash (`sdir` is a plain prefix of the file names).

`compress_hdf5(input_file, output_file=None, compression_level=4)` rewrites an
HDF5 file with gzip and returns the new path (default
`<input_stem>.compressed.h5`).

## See also

- [04_cli-reference.md](04_cli-reference.md) — same surface from the shell
- [21_linting-rules.md](21_linting-rules.md) — STX-IO001..019 + STX-PA001..005 rules
- Full RTD: <https://scitex-io.readthedocs.io/en/latest/api/scitex_io.html>
