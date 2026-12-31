---
description: |
  [TOPIC] Cache
  [DETAILS] load() has no cache any more: it reads the file on every call.
  cache() keeps variables between runs.
tags: [scitex-io-cache, scitex-io, scitex-package]
---

# Cache

`sio.load()` reads the file on every call, and the result is yours to change.

Up to 0.11 it kept arrays of `.npy` / `.npz` files. The argument `cache=` and
`configure_cache()`, `get_cache_info()` and `clear_load_cache()` still work, but
have no effect; the first use in a process gives a `DeprecationWarning`.

`sio.reload(module)` re-imports a Python module and `sio.flush()` flushes
stdout and stderr.

## cache()

Run this example in a fresh working directory so it creates its own cache.

```python
from scitex_io import cache

var1, var2 = "control", 3
assert cache("my_experiment", "var1", "var2", cache_root="demo_cache") == ("control", 3)

def read_previous_run():
    return cache("my_experiment", "var1", "var2", cache_root="demo_cache")

assert read_previous_run() == ("control", 3)
```

Without `cache_root=`, the cache lives under
`$SCITEX_DIR/io/runtime/cache/` (default `~/.scitex/io/runtime/cache/`).
It saves when all named variables exist in the calling scope and otherwise
loads the stored values. A first call without those variables raises
`ValueError`. Read only caches you trust because they contain pickle data.
