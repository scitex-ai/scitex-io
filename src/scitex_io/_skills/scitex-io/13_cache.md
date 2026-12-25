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
arr = sio.load("data.npy")               # cache hit: a copy of its own, free to edit
arr = sio.load("data.npy", cache=False)  # force re-read
sio.clear_load_cache()                   # clear all caches
```

Only arrays from `.npy` and single-array `.npz` files are cached. Everything
else (`.csv`, `.json`, `.pkl`, images, `.npz` with named arrays, arrays of
Python objects, ...) is read from the file on every `load()`.

`sio.reload(module)` re-imports a Python module and `sio.flush()` flushes
stdout / stderr and syncs the disk; neither touches this cache.

## Configuration

```python
sio.configure_cache(
    enabled=True,       # enable/disable caching
    max_size=32,        # files tracked by cache_data() (FIFO eviction)
    verbose=False,      # log cache hits
)

info = sio.get_cache_info()
# → {"stats": {"hits": 5, "misses": 2, "evictions": 0},
#    "config": {"enabled": True, "max_size": 32, "verbose": False},
#    "metadata_size": 0, "data_size": 0}
```

## Implementation details

- LRU cache of 16 files, keyed by `(abs_path, mtime, size)`; the cache keeps its
  own array and hands out copies. Memory can double for large files;
  `cache=False` avoids it
- With arguments for `numpy.load` (`mmap_mode="r"`, ...) the cache is not used
- `max_size` applies to files tracked by `cache_data()`, not to these 16

## Low-level cache()

```python
from scitex_io import cache

# Stores/retrieves variables by ID in $SCITEX_DIR/io/runtime/cache/
# (default ~/.scitex/io/runtime/cache/), or in cache_root= if given
result = cache("my_experiment", "var1", "var2")
```

Pickle-based. Saves if variables exist in caller scope; loads from cache if not.
