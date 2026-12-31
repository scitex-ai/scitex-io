---
description: |
  [TOPIC] Centralized config
  [DETAILS] load_configs() loads YAML config directory into DotDict
  with dot-access and DEBUG_ override.
tags: [scitex-io-centralized-config, scitex-io, scitex-package]
---

# Centralized Config

## load_configs()

```text
load_configs(
    IS_DEBUG=None,
    show=False,
    verbose=False,
    config_dir=None,   # defaults to "./config"
) -> DotDict
```

### Directory layout

```
project/
  config/
    PATHS.yaml          # DATA_DIR: /data/experiment_01
    PREPROCESS.yaml     # SAMPLE_RATE: 1000, BANDPASS: [0.5, 40]
    MODEL.yaml          # HIDDEN_DIM: 256, DROPOUT: 0.3
    PLOT.yaml           # FIGSIZE: [180, 60], DPI: 300
    IS_DEBUG.yaml       # IS_DEBUG: true
    categories/         # Optional subdirectory (also loaded)
```

- Each YAML filename becomes a namespace: `CONFIG.MODEL.HIDDEN_DIM`
- Use **UPPER_CASE** keys — Python's convention for constants
- Also loads from `config_dir/categories/` if it exists

### DEBUG_ prefix override

```python
from scitex_io import load_configs

# MODEL.yaml: { HIDDEN_DIM: 256, DEBUG_HIDDEN_DIM: 32 }
CONFIG = load_configs(IS_DEBUG=True)
CONFIG.MODEL.HIDDEN_DIM  # → 32 (DEBUG_ prefix stripped, value promoted)
```

Run this from a directory containing `config/MODEL.yaml` with the keys shown.
With `IS_DEBUG=None`, the loader uses `CI=True` or the flag in
`IS_DEBUG.yaml`. Passing `True` or `False` forces the mode.

## Flags are true or false

`FLAG: no` is refused with file, line and key, and so are `yes`, `on` and `off`: without quotes they
are text, and `if CONFIG.RUN.FLAG:` takes any text for true. Write `FLAG: false`. If the word itself
is meant, use quotes: `COUNTRY: "NO"`.

## DotDict

```python
from scitex_io import DotDict

cfg = DotDict({"database": {"host": "localhost", "port": 5432}})
cfg.database.host          # "localhost" — attribute access
cfg["database"]["port"]    # 5432 — item access
cfg.database.host = "x"   # assignment works both ways
cfg.to_dict()              # convert back to plain dict
```

Nested dicts auto-wrapped. Supports `keys()`, `values()`, `items()`, `get()`, `copy()`, `update()`, `in`.

## How filenames and keys are normalised

`load_configs()` normalises every filename stem and every YAML key to
`UPPER_CASE` at load time, so the in-memory tree is always
case-stable regardless of how the source YAML was written:

- `model.yaml` → top-level key `MODEL`
- `hidden_dim: 256` inside the file → `CONFIG.MODEL.HIDDEN_DIM`

If two siblings fold to the same UPPER key (e.g. `MODEL.yaml` next to
`model.yaml`, or `HIDDEN_DIM` next to `hidden_dim`), `load_configs()`
raises a `ValueError` naming the file, the mapping and both keys; rename
one of them. In source code,
reference the UPPER form (`CONFIG.MODEL.HIDDEN_DIM`) — it is the only
shape the loader ever produces.
