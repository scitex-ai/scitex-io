---
description: |
  [TOPIC] Glob
  [DETAILS] Pattern-based file matching with natural sorting and
  optional path parsing into structured dicts.
tags: [scitex-io-glob, scitex-io, scitex-package]
---

# Glob

`sio.glob(expression, parse=False, ensure_one=False)` returns matching paths
in natural order. Use `**` for recursive matching. Braces act as placeholders,
so `{exp1,exp2}` matches any single path component. For a specific set of
directory names, make one call per directory.

## Natural sorting and recursive loading

Run from an empty working directory. This example creates three small CSV
files to demonstrate ordering and how `load()` handles a pattern.

```python
from pathlib import Path

import scitex_io as sio

folder = Path("results") / "group" / "experiment"
folder.mkdir(parents=True)
for run in (10, 1, 2):
    (folder / f"run_{run}.csv").write_text(f"count\n{run}\n", encoding="utf-8")

paths = sio.glob("results/**/run_*.csv")
assert [Path(path).stem for path in paths] == ["run_1", "run_2", "run_10"]
frames = sio.load("results/**/run_*.csv")
assert [frame["count"].iloc[0] for frame in frames] == [1, 2, 10]
```

`ensure_one=True` raises `AssertionError` for zero or multiple matches.
With the default `parse=False`, a single match still comes back in a list.
`sio.load()` raises `FileNotFoundError` if its pattern matches nothing.

## Extract values from filenames

Use each placeholder name once per pattern. A placeholder acts like `*`
within a path component. Parsed integer values become integers: `001`
becomes `1` and `-002` becomes `-2`. Text such as `pre` stays a string.
The example only parses paths and can use empty files.

```python
from pathlib import Path

import scitex_io as sio

for name in ("data/sub_001/run_pre.csv", "data/sub_002/run_-002.csv"):
    file = Path(name)
    file.parent.mkdir(parents=True, exist_ok=True)
    file.touch()

paths, fields = sio.parse_glob("data/sub_{id}/run_{stage}.csv")
assert fields == [{"id": 1, "stage": "pre"}, {"id": 2, "stage": -2}]
assert sio.glob("data/sub_001/*.csv", ensure_one=True) == [paths[0]]
```

`sio.parse_glob(pattern)` is shorthand for `sio.glob(pattern, parse=True)`.
When processing matches, iterate over `zip(paths, fields)`. Keep the path
returned by `sio.save()` when you need to read a routed output back.
