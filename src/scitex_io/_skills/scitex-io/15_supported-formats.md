---
description: |
  [TOPIC] Supported formats
  [DETAILS] All 30+ supported file formats with extensions, load/save
  types, and per-format notes (tabular, array, image, model, time series).
tags: [scitex-io-supported-formats, scitex-io, scitex-package]
---

# Supported Formats

## Tabular

| Extension | Load | Save | Notes |
|-----------|------|------|-------|
| `.csv` | DataFrame | DataFrame, dict, list | Comma; pass `sep=";"` etc. for others |
| `.tsv` | DataFrame | str | Tab-separated; saves text only (for a DataFrame: `.csv` with `sep="\t"`) |
| `.xlsx` | DataFrame | DataFrame | Requires openpyxl. Text such as `=10+2` stays text; `allow_formulas=True` writes formulas |
| `.xls` | DataFrame | — | Legacy Excel; reading requires xlrd |
| `.xlsm` | DataFrame | — | Macro-enabled Excel |
| `.xlsb` | DataFrame | — | Binary Excel; reading requires pyxlsb |
| `.parquet` | DataFrame | DataFrame | Apache Parquet (requires pyarrow / fastparquet) |
| `.feather` | DataFrame | DataFrame | Apache Arrow Feather v2 (requires pyarrow) |
| `.db` / `.sqlite` | `scitex_db.SQLite3` | — | Requires scitex-db (`pip install 'scitex-io[db]'`) |

A save that fails leaves the earlier file as it was. For this the disk needs room for a second
copy of the file; without it, the save stops.
Rows added to a `.csv` with `mode="a"` are the exception: no copy is made, the earlier rows
stay, but a failure can leave part of a new row at the end.

## Array

| Extension | Load | Save | Notes |
|-----------|------|------|-------|
| `.npy` | ndarray | ndarray | Single array |
| `.npz` | ndarray/dict | dict of ndarray | Multiple arrays |
| `.mat` | dict | dict | MATLAB (scipy) |
| `.nc` | xarray.Dataset | — | netCDF; `pip install 'scitex-io[netcdf]'` |

MATLAB files written by `save()` store scalars as 1 × 1 arrays and
one-dimensional vectors as rows. To save a column vector, reshape the
array to `(n, 1)` before saving. Use the default load options to preserve
complex values. If you need logical variables as NumPy booleans, pass
`mat_dtype=True` and select those variables with `variable_names`.
Both `mat_dtype=True` and `matlab_compatible=True` raise an error if
SciPy would discard imaginary components.

## Hierarchical

| Extension | Load | Save | Notes |
|-----------|------|------|-------|
| `.h5` / `.hdf5` | ndarray/dict | ndarray/dict | Requires h5py |
| `.zarr` | ndarray/dict | ndarray/dict | Requires zarr |

## Config

| Extension | Load | Save | Notes |
|-----------|------|------|-------|
| `.yaml` / `.yml` | dict | dict | YAML |
| `.json` | dict | dict | JSON |
| `.jsonl` | list | list or DataFrame | One JSON value a line, UTF-8 |
| `.xml` | dict | — | XML |

A pandas Series is saved to `.json` as the list of its values. When its row names are more than
0, 1, 2, ... (after `value_counts()`, `groupby(...)` or a filter), `save` warns that the file does not
hold them. Keep them with one of:

```python
import pandas as pd
import scitex_io as sio

series = pd.Series([3, 1], index=["ctrl", "drug"], name="count")
table = sio.save(series.to_frame(), "table_counts.json")
mapping = sio.save(series.to_dict(), "mapping_counts.json")
assert sio.load(table) == {"index": ["ctrl", "drug"], "count": [3, 1]}
assert sio.load(mapping) == {"ctrl": 3, "drug": 1}
```

## Serialization

| Extension | Load | Save | Notes |
|-----------|------|------|-------|
| `.pkl` / `.pickle` | any | any | Python pickle |
| `.pkl.gz` | any | any | Compressed pickle |
| `.joblib` | any | any | Joblib |

## Image

| Extension | Load | Save | Notes |
|-----------|------|------|-------|
| `.png` | PIL.Image | Figure/PIL.Image | |
| `.jpg` / `.jpeg` | PIL.Image | Figure/PIL.Image | |
| `.tif` / `.tiff` | PIL.Image | Figure/PIL.Image | |
| `.gif` | — | Figure/PIL.Image | Animated GIF |
| `.svg` | — | Figure | Vector |
| `.pdf` | dict (`full_text`, `pages`, `tables`, ...) | Figure/PIL.Image | `mode="text"` returns a str |
| `.pdf` | `mode="figures"`: figure page, `bbox`, caption and result | — | PyMuPDF and a text layer. Heuristic pairing uses the first caption paragraph. Results: `paired`, `no caption` or `unknown` when ambiguous. |
| `.pdf` | `mode="images"`: extracted images with `page` and `bboxes` | — | PyMuPDF. PDF figure and image page numbers start at 1. |

Figure = matplotlib or plotly (plotly not for `.tif`). Arrays: convert with
`np.array(img)` after load and `PIL.Image.fromarray(arr)` before save. Data
files written next to a figure: [10_save-and-load](10_save-and-load.md#no_csv).
PDF figure boxes use points from the top left corner of the page.

### PDF tables, including scanned pages

Install `pdfplumber` for text-layer table extraction. For scanned pages,
install the three packages below and fetch the OCR models once.

```bash
pip install pdfplumber PyMuPDF 'scitex-cv[tables]>=0.5.0'
scitex-cv models fetch
```

```python
import scitex_io as sio

tables = sio.load("report.pdf", mode="tables")
for page, page_tables in tables.items():
    for table in page_tables:
        print(page, table.attrs["method"], table.attrs["bbox"])
        print(table)
```

This reads tables from the text layer. Add `ocr=True` for scanned pages; tables
read that way also have `table.attrs["ok"]` and `table.attrs["warnings"]`. PyMuPDF
then renders pages with fewer than five non-whitespace text characters at
`ocr_dpi` (default 300) for `scitex_cv.read_tables`. Fetch the OCR models
during setup. Pass `vlm=` (a `png_bytes -> html` callable) to let
it fall back to a vision model when the CPU reading fails its checks;
cells the two read differently come back missing and are listed in the
table's `warnings` attribute. Values stay strings unless you pass `numeric=True`
(cells that are exactly one printed number become floats; full-width digits,
commas and `△`/`▲` negatives are understood). For numeric text-layer tables,
install `pdfplumber` and `scitex-cv[tables]>=0.5.0`. Mapping rows and columns to
meaning (which column is which month, which row is which indicator) is the
caller's job. `pages=[0, 2]` reads only these pages, counted from 0.

A SciTeX host offers the same to its users as `POST /api/v1/io/tables/read` (tool
`io_tables_read`) for PDF files in a project: `path`, and optionally `page`
(counted from 1), `ocr` (needs `page`) and `numeric`.

## Text / Code

| Extension | Load | Save | Notes |
|-----------|------|------|-------|
| `.txt` | list[str] | str | Plain text |
| `.md` | str | str | Markdown, rendered to plain text with `scitex-io[markdown]`, otherwise as written (`style="html"` for HTML) |
| `.log` | list[str] | str | Log files |
| `.event` | list[str] | — | Event files |
| `.py` | list[str] | str | Python source |
| `.sh` | list[str] | str | Shell scripts |
| `.tex` | list[str] | str | LaTeX |
| `.css` | list[str] | str | CSS |
| `.js` | list[str] | str | JavaScript |

`list[str]` = stripped, non-empty lines. For the full text as one `str`:
`load(path, as_lines=False, strip=False)`.

## Documents

| Extension | Load | Save | Notes |
|-----------|------|------|-------|
| `.docx` | str | — | Requires python-docx |
| `.html` | — | str | HTML output |

## Bibliography

| Extension | Load | Save | Notes |
|-----------|------|------|-------|
| `.bib` | list[dict] | list[dict] | BibTeX entries |

## Video

| Extension | Load | Save | Notes |
|-----------|------|------|-------|
| `.mp4` | — | Figure with 3D axes | Rotating animation (needs ffmpeg); no frame sequences |

## ML / Deep Learning

| Extension | Load | Save | Notes |
|-----------|------|------|-------|
| `.pth` / `.pt` | state_dict | state_dict | PyTorch |
| `.cbm` | model | model | CatBoost |

## EEG / Neurophysiology

| Extension | Load | Save | Notes |
|-----------|------|------|-------|
| `.vhdr` / `.vmrk` | Raw | — | BrainVision (mne) |
| `.edf` / `.bdf` / `.gdf` | Raw | — | EDF/BDF/GDF (mne) |
| `.cnt` | Raw | — | Neuroscan (mne) |
| `.egi` | Raw | — | EGI (mne) |
| `.eeg` | Raw | — | Nihon Kohden (mne) |
| `.set` | Raw | — | EEGLAB (mne) |
| `.con` | DataFrame | — | Continuous data (mne), with a `samp_rate` column |
