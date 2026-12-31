---
description: |
  [TOPIC] scitex-io 30-second quick-start
  [DETAILS] First save/load round-trip across CSV, NumPy, JSON, and YAML using the paths returned by save.
tags: [scitex-io-quick-start]
---

# Quick Start

## One call, 30+ formats

Save this example as `quickstart.py` and run `python quickstart.py`.

```python
import numpy as np
import pandas as pd
from scitex_io import load, save

frame = pd.DataFrame({"x": [1, 2, 3]})
array = np.array([1, 2, 3])
config = {"key": "value"}
records = {"nested": [1, 2]}

csv_path = save(frame, "data.csv")
npy_path = save(array, "arr.npy")
yaml_path = save(config, "config.yaml")
json_path = save(records, "data.json")

assert load(csv_path).equals(frame)
assert np.array_equal(load(npy_path), array)
assert load(yaml_path) == config
assert load(json_path) == records
```

Run `scitex-io show-info -v` (or `scitex_io.list_formats()`) to see
every extension currently registered.

## The round-trip gotcha

`save()` auto-routes relative paths into a per-script output dir:

| Context           | Output directory                                   |
|-------------------|----------------------------------------------------|
| Script            | `{script_name}_out/{path}`                         |
| Jupyter notebook  | `{notebook_dir}/{notebook_base}_out/{path}`        |
| Interactive REPL  | `~/.scitex/io/runtime/cache/{path}` (honours `$SCITEX_DIR`) |
| Absolute path     | used as-is                                         |

`load()` resolves relative paths against the current working directory.
For example, `save(frame, "results.csv")` in `analysis.py` writes to
`analysis_out/results.csv`, so `load("results.csv")` may look elsewhere.
Pass the returned path into `load()` to read the intended file. The same
pattern works inside a `@scitex.session` function.

See [16_path-resolution.md](16_path-resolution.md) for the full
auto-routing model.

## Next steps

- [10_save-and-load.md](10_save-and-load.md) — full save/load semantics
- [11_centralized-config.md](11_centralized-config.md) — `load_configs()` for project YAML
- [12_metadata-embedding.md](12_metadata-embedding.md) — provenance baked into figure files
- [04_cli-reference.md](04_cli-reference.md) — CLI surface
