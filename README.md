# SciTeX IO (<code>scitex-io</code>)

<p align="center">
  <a href="https://scitex.ai">
    <img src="https://raw.githubusercontent.com/scitex-ai/scitex-io/v0.16.0/docs/scitex-icon-navy-inverted.png" alt="SciTeX" width="80">
  </a>
</p>

<p align="center"><b>Universal scientific data I/O with plugin registry</b></p>

<p align="center">
  <a href="https://scitex-io.readthedocs.io/">Full Documentation</a> · <code>python -m pip install scitex-io</code>
</p>

<!-- scitex-badges:start -->
<p align="center">
  <a href="https://pypi.org/project/scitex-io/"><img src="https://img.shields.io/pypi/v/scitex-io?label=pypi" alt="pypi"></a>
  <a href="https://pypi.org/project/scitex-io/"><img src="https://img.shields.io/pypi/pyversions/scitex-io?label=python" alt="python"></a>
  <a href="https://scitex-io.readthedocs.io/"><img src="https://img.shields.io/readthedocs/scitex-io?label=docs" alt="docs"></a>
</p>
<p align="center">
  <a href="https://github.com/scitex-ai/scitex-io/actions/workflows/ci.yml"><img src="https://img.shields.io/github/actions/workflow/status/scitex-ai/scitex-io/ci.yml?branch=develop&label=tests" alt="tests"></a>
  <a href="https://codecov.io/gh/scitex-ai/scitex-io"><img src="https://img.shields.io/codecov/c/github/scitex-ai/scitex-io/develop?label=cov" alt="cov"></a>
</p>
<!-- scitex-badges:end -->

---

> **Please update:** 0.1.0 to 0.16.3 can lose earlier data; 0.16.4 still can when several threads
> or programs save the same file or `.zarr` store; 0.2.12 to 0.16.5 can with `symlink_to=`.
> Up to 0.16.9, an `.h5` save on a full disk can make Python crash at the next one.
> Use 0.16.10 or later.
>
> Added to a `.bib` or `.csv` file, or saved a picture as `.PNG` or `.JPG` in capital letters?
> Look for the earlier data in a backup or in git.
> An `.h5` file "cannot be opened"? Keep it: `scitex_io.load()` still reads the earlier data.
> [What was lost, and what remains](https://scitex-io.readthedocs.io/en/latest/earlier-data.html)

## Problem and Solution

| # | Problem | Solution |
|---|---------|----------|
| 1 | **Format zoo** — every format has its own API (`pd.read_csv`, `np.load`, `pickle`, `h5py`, `torch.save`, …). | **One call** — `sio.save(obj, "x.ext")` / `sio.load("x.ext")` dispatches across 30+ formats. |
| 2 | **Outputs scatter** — saves land relative to cwd, drift away from the script that produced them. | **Caller-anchored paths** — `sio.save(df, "results.csv")` writes to `{caller}_out/results.csv`. |
| 3 | **Magic numbers everywhere** — hyperparameters, paths, thresholds duplicated across scripts. | **Centralized config** — `load_configs()` merges every `config/*.yaml` into one `DotDict`. |


## Quick Start

Save this as `quickstart.py` and run `python quickstart.py`. Pass the paths
returned by `save()` to `load()` to read the files back from `quickstart_out/`.

```python
import scitex_io as sio
import pandas as pd
import numpy as np

# Demo Data
df_orig = pd.DataFrame({"x": [1, 2, 3]})
arr_orig = np.array([1, 2, 3])
params_orig = {"lr": 1e-3, "epochs": 10}

# Unified Saving API
csv_path = sio.save(df_orig, "data.csv")
npy_path = sio.save(arr_orig, "data.npy")
yaml_path = sio.save(params_orig, "config.yaml")

# Unified Loading API
df_loaded = sio.load(csv_path)
arr_loaded = sio.load(npy_path)
params_loaded = sio.load(yaml_path)

# Round-trip check
assert df_loaded.equals(df_orig)
assert np.array_equal(arr_loaded, arr_orig)
assert params_loaded == params_orig
```


### Editing ZIP bundles

Use `scitex_io.bundle.ZipBundle` to update an existing ZIP bundle with
`mode="a"`. Untouched payloads, member metadata and archive comments are retained.
Changes commit on successful context exit; an exception or explicit `close()`
discards pending changes. `mode="w"` intentionally replaces the archive contents.
See the [runnable ZIP example](https://github.com/scitex-ai/scitex-io/blob/develop/docs/sphinx/quickstart.rst#editing-zip-bundles).

<details>
<summary><b>Supported Formats (30+) and Customization</b></summary>

<br>

| Category | Extensions |
|----------|-----------|
| Spreadsheet | `.csv`, `.tsv`, `.xlsx`, `.xls`, `.xlsm`, `.xlsb` |
| Columnar | `.parquet`, `.feather` |
| Scientific | `.npy`, `.npz`, `.mat`, `.hdf5`, `.h5`, `.zarr`, `.nc` (load only, with `scitex-io[netcdf]`) |
| Serialization | `.pkl`, `.pickle`, `.pkl.gz`, `.joblib` |
| ML/DL | `.pth`, `.pt`, `.cbm` |
| Config | `.json`, `.jsonl`, `.yaml`, `.yml`, `.xml` |
| Database | `.db` (SQLite3) |
| Documents | `.txt`, `.md`, `.pdf`, `.docx`, `.tex`, `.log` |
| Code | `.py`, `.sh`, `.css`, `.js` |
| Images | `.png`, `.jpg`, `.jpeg`, `.gif`, `.tiff`, `.tif`, `.svg` |
| Media | `.mp4` |
| Web | `.html` |
| Bibliography | `.bib` |
| EEG | `.vhdr`, `.vmrk`, `.edf`, `.bdf`, `.gdf`, `.cnt`, `.egi`, `.eeg`, `.set`, `.con` |

Need a format not listed above? Register a custom handler with
`register_saver` / `register_loader` and `sio.save()` / `sio.load()`
will dispatch to it by extension just like a built-in.

```python
import scitex_io as sio

@sio.register_saver(".custom")
def save_custom(obj, path, **kwargs):
    with open(path, "w", encoding="utf-8") as stream:
        stream.write(str(obj))

@sio.register_loader(".custom")
def load_custom(path, **kwargs):
    with open(path, encoding="utf-8") as stream:
        return stream.read()

path = sio.save("hello", "data.custom")
assert sio.load(path) == "hello"
```

</details>

## Installation

```bash
python -m pip install scitex-io
```

Python 3.11 or later is required. The base package covers the Quick Start.
For Excel (`.xlsx`), MATLAB, HDF5, and images, install
`python -m pip install "scitex-io[formats]"`.
The [five-format example](https://github.com/scitex-ai/scitex-io/blob/main/examples/load_wine_formats.py) uses the
[UCI Wine Quality dataset](https://doi.org/10.24432/C56S3T) (CC BY 4.0).
Download its ZIP, then run this from the repository root with a new output directory.

```bash
python examples/load_wine_formats.py wine+quality.zip incoming
```

Use `python -m pip install "scitex-io[mcp]"` for the MCP server.
The `scitex-io[server]` extra lets a SciTeX host read PDF tables.
This extra installs scitex-sdk, which is licensed under AGPL-3.0.
The `scitex-io[all]` extra also installs optional format, development, and
documentation dependencies.

## How it works

### 1. Format detection by extension

`save()` / `load()` pick the right reader/writer from the file
extension via a plugin registry — just as OS does. Custom handlers
can be available using `register_saver` / `register_loader`.

```mermaid
%%{init: {'flowchart': {'nodeSpacing': 20, 'rankSpacing': 40, 'curve': 'linear'}, 'themeVariables': {'fontSize': '12px'}}}%%
flowchart LR
    A["save(obj, 'x.ext')"] --> B{Registry}
    L["load('x.ext')"] --> B
    B -->|.csv .parquet .feather| C[pandas]
    B -->|.npy .npz| D[numpy]
    B -->|.h5 .zarr| E[h5py / zarr]
    B -->|.pkl .joblib| F[pickle / joblib]
    B -->|.pt .pth| G[torch]
    B -->|.png .jpg .svg| H[Pillow]
    B -->|.yaml .json| I[ruamel.yaml / json]
    B -->|.bib .pdf .docx ...| J[30+ handlers]
    B -.->|register_*| K[Custom format]
```

<sub><b>Figure 1.</b> Extension-based dispatch: <code>save()</code>/<code>load()</code> resolve the handler from the file extension via the plugin registry.</sub>

### 2. `save(obj, out.ext)` in `/path/to/script.py` → `/path/to/script_out/out.ext`

Relative paths in `save()` resolve **relative to the calling script /
notebook**, not the working directory. Scripts and outputs are tied as locations.

```
/path/to/project/
├── config/                              # see §3
│   └── ...
└── scripts/
    └── xxx/
        ├── filename.py                  # sio.save(df, "results.csv")
        └── filename_out/                # auto-created sibling of the script
            └── results.csv              # output lands here
```

> | Caller                          | `sio.save(df, "sub/dir/results.csv")` writes to  |
> |---------------------------------|--------------------------------------------------|
> | `/path/to/analysis.py` (script) | `/path/to/analysis_out/sub/dir/results.csv`      |
> | `/path/to/exp.ipynb` (notebook) | `/path/to/exp_out/sub/dir/results.csv`           |
> | `python -i` / IPython / REPL    | `~/.scitex/io/runtime/cache/sub/dir/results.csv` |

> **Bare filename or any relative path** — `"results.csv"`,
> `"sub/dir/results.csv"`, and `"./sub/dir/results.csv"` all work; the
> whole path is appended under the caller's output anchor.
>
> **Intermediate directories created automatically** — no
> `os.makedirs()` / `Path.mkdir()` calls needed on the caller side.

<details>
<summary><b>Advanced <code>save()</code> — absolute paths, symlinks, dry-run</b></summary>

<br>

> **Absolute paths bypass auto-routing.** `sio.save(df, "/data/x.csv")`
> writes to `/data/x.csv` as-is — caller-anchored routing (§2) only
> applies when the path is relative.

```python
sio.save(df, "/data/x.csv")                            # absolute → used as-is
```

> **Symlinks and dry-run.** `symlink_from_cwd=True` drops a symlink at
> `./results.csv` pointing into the auto-routed location;
> `symlink_to=…` plants a symlink at a custom path; `dry_run=True`
> prints the resolved path without writing.

```python
sio.save(df,  "results.csv", symlink_from_cwd=True)
sio.save(fig, "fig1.png",    symlink_to="/data/latest/fig1.png")
sio.save(df,  "results.csv", dry_run=True)             # print path, don't write
```

</details>

### 3. Centralized project configuration

Scientific projects benefit from keeping parameters — 
hyperparameters, paths, thresholds — out of the scripts that consume
them, as a single source of truth.

`CONFIG = load_configs()` collects every YAML under
`<project-root>/config/` into one nested `DotDict`. Parameters are
then accessible as `CONFIG.YAML_FILE_NAME.FIELD_NAME`.

> **UPPER_CASE normalisation.** YAML filenames and field names are
> recognised in UPPER_CASE, following Python's convention for
> user-defined parameters. `model.yaml` with `hidden_dim: 256` lands
> at `CONFIG.MODEL.HIDDEN_DIM` regardless of source casing.
>
> **Conflict handling.** When an UPPER/lower pair collide (e.g.
> `MODEL.yaml` next to `model.yaml`, or `HIDDEN_DIM` next to
> `hidden_dim`), `load_configs()` raises a `ValueError` naming both keys;
> rename one of them.


```
/path/to/project/
├── config/
│   ├── PATHS.yaml                       # DATA_DIR: /data/experiment_01
│   ├── PREPROCESS.yaml                  # SAMPLE_RATE: 1000, BANDPASS: [0.5, 40]
│   ├── MODEL.yaml                       # HIDDEN_DIM: 256, DROPOUT: 0.3
│   └── IS_DEBUG.yaml                    # IS_DEBUG: true
└── scripts/
    └── xxx/
        └── filename.py                  # CONFIG = sio.load_configs()
                                         #   CONFIG.MODEL.DROPOUT       → 0.3
                                         #   CONFIG.PREPROCESS.SAMPLE_RATE → 1000
```

```python
CONFIG = sio.load_configs()           # loads ./config/*.yaml
CONFIG.PREPROCESS.SAMPLE_RATE            # 1000

# Debug mode: DEBUG_ prefixed keys override their counterparts
# In MODEL.yaml: { HIDDEN_DIM: 256, DEBUG_HIDDEN_DIM: 32 }
CONFIG = sio.load_configs(IS_DEBUG=True)
CONFIG.MODEL.HIDDEN_DIM                  # 32 (debug value promoted)
```

<details>
<summary><b>Debug mode for parameters</b></summary>

<br>

When debugging or developing, flipping parameters speeds up iteration.
Any `DEBUG_*` sibling overrides its non-debug counterpart at load time
(e.g. `CONFIG.MY.DEBUG_PARAM` replaces `CONFIG.MY.PARAM`), so a single
`IS_DEBUG.yaml` flips the whole project between production and debug
values.

> **Equivalent triggers** — these three all enable debug mode:
> `IS_DEBUG.yaml` with `IS_DEBUG: true`, `load_configs(IS_DEBUG=True)`,
> or running under `CI=True`.

</details>

### 4. Linter for Migration and Hooks

`scitex-io` contributes the IO rules (`STX-IO*`: raw `np.save`,
`pd.read_csv`, `pickle`, `json`, `torch.save`, ... → `sio.save()` /
`sio.load()`) and the path rules (`STX-PA*`) to
[`scitex-dev`](https://github.com/scitex-ai/scitex-dev)'s linter through a
linter plugin. scitex-dev is already a dependency of `scitex-io`.

```bash
scitex-dev linter validate-files src/ --category io   # lint a tree
scitex-dev linter list-rules-all --category io        # live rule definitions
```

The full rule list is in the
[linting-rules skill](https://github.com/scitex-ai/scitex-io/blob/develop/src/scitex_io/_skills/scitex-io/21_linting-rules.md).

The [Claude Code hook setup](https://github.com/scitex-ai/scitex-io/blob/develop/docs/claude-code-hook.md)
runs the I/O linter after Python file edits.

### 5. Provenance hooks

`save()` and `load()` call registered post-save / post-load hooks
(`register_post_save_hook`, `register_post_load_hook`) for every file they
write or read, sidecars included, and for each file of a glob load. Other
packages subscribe through the `scitex_io.observers` entry point, so
`import scitex_io` alone activates them; scitex-io never imports its
observers.

Provenance loss is loud: if an observer hook raises, the failure is counted in
`scitex_io.observer_failures()` and logged as a WARNING (once per kind, with
the traceback). Set `SCITEX_IO_STRICT_PROVENANCE=1` to raise
`scitex_io.ProvenanceError` instead. See
[17_provenance-hooks](https://github.com/scitex-ai/scitex-io/blob/develop/src/scitex_io/_skills/scitex-io/17_provenance-hooks.md)
and [the native release contract](https://github.com/scitex-ai/scitex-io/blob/develop/docs/native-release.md).

### 6. Etc.

<details>
<summary><b>Glob, parse</b></summary>

<br>

```python
paths = sio.glob("data/**/*.csv")                        # natural sort: 1, 2, 10
paths = sio.glob("results/exp[12]/*.npy")                # {a,b} is not expanded
paths, parsed = sio.parse_glob("sub_{id}/ses_{session}/*.vhdr")
# parsed = [{'id': 1, 'session': 'pre'}, ...]          # all-digit values are int

dfs = sio.load("results/*.csv")                          # list of DataFrames
```

</details>

<details>
<summary><b>Embed provenance into figures (<code>embed_metadata</code>)</b></summary>

<br>

```python
sio.embed_metadata("figure.png", {
    "experiment": "exp_042", "model": "resnet50",
    "accuracy": 0.94, "timestamp": "2026-03-11",
})
meta = sio.read_metadata("figure.png")
meta["experiment"]              # "exp_042"
```

Supports PNG (tEXt), JPEG (EXIF), SVG (XML metadata), PDF (`/Subject` field).

</details>

## Four Interfaces

<details>
<summary><strong>Python API ⭐⭐⭐</strong></summary>

<br>

```python
from scitex_io import save, load, list_formats, register_saver, register_loader
from scitex_io import load_configs, DotDict
from scitex_io import embed_metadata, read_metadata, has_metadata

save(obj, "path.ext")        # Save any object
data = load("path.ext")      # Load any file
fmts = list_formats()        # Show all registered formats
cfg  = load_configs()        # Load ./config/*.yaml as DotDict
embed_metadata("fig.png", d) # Embed provenance into figure
```

> **[Full API reference](https://scitex-io.readthedocs.io/en/latest/api/scitex_io.html)**

</details>

<details>
<summary><strong>CLI Commands ⭐</strong></summary>

<br>

```bash
scitex-io show-info                     # registered formats and registry status
scitex-io load-configs                  # load and display ./config/*.yaml
scitex-io load-configs -d ./my-config --json
scitex-io list-reading-changes ./data   # what is read differently since 0.12.0
scitex-io list-python-apis -vv          # Python APIs with signatures
scitex-io --help-recursive              # every command
```

</details>

<details>
<summary><strong>MCP Server ⭐</strong></summary>

<br>

AI agents save, load, glob and inspect files with the same operations as the
Python API.

```bash
scitex-io mcp start                     # start the server
scitex-io mcp list-tools -vv            # every tool with its arguments
scitex-io mcp doctor                    # check server health
```

</details>

<details>
<summary><strong>Skills ⭐⭐</strong></summary>

<br>

Workflow pages for agents: save and load, centralized config, metadata
embedding, cache, glob, supported formats, path resolution, provenance hooks
and lint rules.

```bash
scitex-io skills list                   # available pages
scitex-io skills get 10_save-and-load   # one page
```

Also available via MCP: `io_skills_list` / `io_skills_get`.

</details>

## SciTeX Ecosystem

```mermaid
flowchart LR
    session["scitex-session"] -->|load_configs, save,<br/>provenance_scope| io["<b>scitex-io</b>"]
    io -->|post-load/save hooks<br/>entry point, no import| clew["scitex-clew"]
    io -->|.fig.zip / .plt.zip<br/>optional provider| fr["figrecipe"]
    io -->|.stats.zip<br/>optional provider| stats["scitex-stats"]
    io -->|STX-IO / STX-PA rules<br/>linter plugin| dev["scitex-dev"]
```

<p align="center"><sub><b>Figure 2.</b> scitex-io and the packages it is most often used with.</sub></p>

- **scitex-session** owns the run lifecycle. It calls `load_configs` for `./config/*.yaml`, `save` for the config snapshot, and opens one `provenance_scope` per run.
- **scitex-clew** records provenance. It registers on the `scitex_io.observers` entry point and subscribes to the post-load and post-save hooks; scitex-io never imports clew.
- **figrecipe** owns figure bundles. When it is installed, scitex-io registers `.fig.zip` / `.plt.zip` and dispatches to it.
- **scitex-stats** owns statistics results. When it is installed, scitex-io registers `.stats.zip` and dispatches to it.
- **scitex-dev** runs the linter; scitex-io contributes the IO and path rules as a plugin.

With the umbrella, one decorator and two calls give a recorded run:

```python
import scitex as stx

@stx.session
def main(CONFIG=stx.session.INJECTED):
    data = stx.io.load("input.csv")             # recorded as input
    stx.io.save(data.describe(), "summary.csv") # recorded as output
    return 0
```

## Part of SciTeX

`scitex-io` is part of [**SciTeX**](https://scitex.ai).

The SciTeX system follows the Four Freedoms for Scientific Research below, inspired by [the Free Software Definition](https://www.gnu.org/philosophy/free-sw.en.html):

>Four Freedoms for Scientific Research
>
>0. The freedom to **run** your research anywhere — your machine, your terms.
>1. The freedom to **study** how every step works — from raw data to final manuscript.
>2. The freedom to **redistribute** your workflows, not just your papers.
>3. The freedom to **modify** any module and share improvements with the community.
>
>AGPL-3.0 — because we believe research infrastructure deserves the same freedoms as the software it runs on.

---

<p align="center">
  <a href="https://scitex.ai" target="_blank"><img src="https://raw.githubusercontent.com/scitex-ai/scitex-io/v0.16.0/docs/scitex-icon-navy-inverted.png" alt="SciTeX" width="40"/></a>
</p>
