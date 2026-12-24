---
description: |
  [TOPIC] Cache
  [DETAILS] Load caching with mtime + size invalidation, clear_load_cache,
  and per-call cache=False override.
tags: [scitex-io-cache, scitex-io, scitex-package]
---

# Cache

`sio.load()` caches by default (`cache=True`). Invalidation uses file mtime + size.

## Usage

```python
import scitex_io as sio

arr = sio.load("data.npy")               # disk read
arr = sio.load("data.npy")               # cache hit: the SAME array object, copy before editing
arr = sio.load("data.npy", cache=False)  # force re-read
sio.clear_load_cache()                   # clear all caches
```

DataFrames, dicts, lists and strings are **not** cached: every `load()` of a
`.csv`, `.json`, `.yaml`, `.h5` or `.txt` reads the file again.

`sio.reload(module)` re-imports a Python module and `sio.flush()` flushes
stdout / stderr and syncs the disk; neither touches this cache.

## Configuration

```python
sio.configure_cache(
    enabled=True,       # enable/disable caching
    max_size=32,        # max tracked files (FIFO eviction)
    verbose=False,      # log cache hits
)

info = sio.get_cache_info()
# → {"stats": {"hits": 5, "misses": 2, "evictions": 0},
#    "config": {"enabled": True, "max_size": 32, "verbose": False},
#    "metadata_size": 2, "data_size": 2}
```

## Implementation details

- LRU cache (maxsize=16) for `.npy` / `.npz`
- Weakref cache for other objects that allow it (e.g. PIL images): a hit only
  while your code still holds the object
- Metadata cache tracks `(abs_path, mtime, size)` for invalidation
- `.npy`/`.npz` use dedicated `load_npy_cached()` path

## Low-level cache()

```python
from scitex_io import cache

# Stores/retrieves variables by ID in $SCITEX_DIR/io/runtime/cache/
# (default ~/.scitex/io/runtime/cache/), or in cache_root= if given
result = cache("my_experiment", "var1", "var2")
```

Pickle-based. Saves if variables exist in caller scope; loads from cache if not.
