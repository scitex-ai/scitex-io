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
from scitex_io import save, load

save(obj, "results.csv")             # auto-dispatch by extension
save(fig, "plot.png")                # figrecipe / scitex.plt figure: + plot.yaml + plot_data/
data = load("results.csv")           # auto-dispatch by extension
```

Common kwargs: `symlink_from_cwd=True`, `symlink_to=<path>`,
`no_csv=True` (skip the figure-CSV companion), `dry_run=True`,
`use_caller_path=True` (default: skip scitex packages when looking for the
calling script).

Deep dive: [10_save-and-load.md](10_save-and-load.md).

## Old files and results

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
metadata and the archive comment:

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

## Format registry

```python
from scitex_io import (
    list_formats, register_saver, register_loader,
    get_saver, get_loader,
    unregister_saver, unregister_loader, register_info,
)

register_info()                      # → how to add a format, with examples to copy

list_formats()                       # → {"save": {"builtin": [...], "user": [...]}, "load": {...}}

@register_saver(".myfmt")
def _save_myfmt(obj, path, **kw): ...

@register_loader(".myfmt")
def _load_myfmt(path, **kw): ...
```

Deep dive: [18_custom-formats.md](18_custom-formats.md) and
[15_supported-formats.md](15_supported-formats.md).

## Project configuration

```python
from scitex_io import load_configs, DotDict

CONFIG = load_configs()              # ./config/*.yaml → DotDict
CONFIG.PATHS.DATA_DIR
CONFIG = load_configs(IS_DEBUG=True) # promotes DEBUG_* keys
```

Deep dive: [11_centralized-config.md](11_centralized-config.md).

## Glob with natural sort

```python
from scitex_io import glob, parse_glob

paths = glob("data/**/*.csv")                          # natural-sorted
paths = glob("results/exp[12]/*.npy")                  # character class; {a,b} is NOT expanded
paths, parsed = parse_glob("sub_{id}/ses_{ses}/*.vhdr")
dfs = load("results/*.csv")                            # glob in load()
```

Deep dive: [14_glob.md](14_glob.md).

## Caching

```python
from scitex_io import (
    cache, reload, flush,
)

result = cache("my_experiment", "var1", "var2")   # keeps variables between runs
```

Deep dive: [13_cache.md](13_cache.md).

## Metadata embedding

```python
from scitex_io import embed_metadata, read_metadata, has_metadata

embed_metadata("figure.png", {"experiment": "exp_042", "accuracy": 0.94})
meta = read_metadata("figure.png")
has_metadata("figure.png")           # → bool
```

Supports PNG (tEXt), JPEG (EXIF), SVG (XML), PDF (`/Subject` field).

Deep dive: [12_metadata-embedding.md](12_metadata-embedding.md).

## Path utilities

```python
from scitex_io import path

path.split_fpath("data/file.txt")    # → ("data/", "file", ".txt")
path.find(".", type="f", exp="*.csv")
path.find_latest(".", "model", ".pt")
path.find_the_git_root_dir()         # needs GitPython
```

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
