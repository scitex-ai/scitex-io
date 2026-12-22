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
| `.csv` | DataFrame | DataFrame, dict, list | Auto-detects separator |
| `.tsv` | DataFrame | — | Tab-separated |
| `.xlsx` | DataFrame | DataFrame | Requires openpyxl |
| `.xls` | DataFrame | DataFrame | Legacy Excel |
| `.xlsm` | DataFrame | — | Macro-enabled Excel |
| `.xlsb` | DataFrame | — | Binary Excel |
| `.parquet` | DataFrame | DataFrame | Apache Parquet (requires pyarrow / fastparquet) |
| `.feather` | DataFrame | DataFrame | Apache Arrow Feather v2 (requires pyarrow) |
| `.db` | DataFrame | — | SQLite3 database |

## Array

| Extension | Load | Save | Notes |
|-----------|------|------|-------|
| `.npy` | ndarray | ndarray | Single array |
| `.npz` | ndarray/dict | dict of ndarray | Multiple arrays |
| `.mat` | dict | dict | MATLAB (scipy) |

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
| `.xml` | dict | — | XML |

## Serialization

| Extension | Load | Save | Notes |
|-----------|------|------|-------|
| `.pkl` / `.pickle` | any | any | Python pickle |
| `.pkl.gz` | — | any | Compressed pickle |
| `.gz` | any | — | Gzipped pickle (load) |
| `.joblib` | any | any | Joblib |

## Image

| Extension | Load | Save | Notes |
|-----------|------|------|-------|
| `.png` | ndarray | ndarray/Figure | + auto CSV export |
| `.jpg` / `.jpeg` | ndarray | ndarray/Figure | + auto CSV export |
| `.tif` / `.tiff` | ndarray | ndarray/Figure | + auto CSV export |
| `.gif` | — | Figure | Animated GIF |
| `.svg` | — | Figure | Vector |
| `.pdf` | str (text) | Figure | Text extract on load, figure on save |

### PDF tables, including scanned pages

```python
tables = stx.io.load("report.pdf", mode="tables")            # text-layer pages (pdfplumber)
tables = stx.io.load("report.pdf", mode="tables", ocr=True)  # + image-only pages
df = tables[0][0]                    # Dict[0-based page, List[DataFrame]]
df.attrs["method"]                   # "pdfplumber" | "rapid" | "vlm" | "rapid+vlm"
df.attrs["bbox"]                     # [x0, top, x1, bottom] in PDF points
df.attrs["ok"], df.attrs["warnings"] # OCR tables: failed checks, read before trusting
```

With `ocr=True`, a page whose text layer is empty is rendered at `ocr_dpi`
(default 300) and read by `scitex_cv.read_tables` (needs
`pip install 'scitex-cv[tables]>=0.5.0'` and `scitex-cv models fetch` once; no
download at read time). Pass `vlm=` (a `png_bytes -> html` callable) to let
it fall back to a vision model when the CPU reading fails its checks;
cells the two read differently come back missing, listed in
`df.attrs["warnings"]`. Values stay strings unless you pass `numeric=True`
(cells that are exactly one printed number become floats; full-width digits,
commas and `△`/`▲` negatives are understood). Mapping rows and columns to
meaning (which column is which month, which row is which indicator) is the
caller's job.

## Text / Code

| Extension | Load | Save | Notes |
|-----------|------|------|-------|
| `.txt` | str | str | Plain text |
| `.md` | str | str | Markdown |
| `.log` | str | — | Log files |
| `.event` | str | — | Event files |
| `.py` | str | str | Python source |
| `.sh` | str | — | Shell scripts |
| `.tex` | str | str | LaTeX |
| `.css` | — | str | CSS |
| `.js` | — | str | JavaScript |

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
| `.mp4` | — | frames | Frame sequence |

## ML / Deep Learning

| Extension | Load | Save | Notes |
|-----------|------|------|-------|
| `.pth` / `.pt` | state_dict | state_dict | PyTorch |
| `.cbm` | — | model | CatBoost |

## EEG / Neurophysiology

| Extension | Load | Save | Notes |
|-----------|------|------|-------|
| `.vhdr` / `.vmrk` | Raw | — | BrainVision (mne) |
| `.edf` / `.bdf` / `.gdf` | Raw | — | EDF/BDF/GDF (mne) |
| `.cnt` | Raw | — | Neuroscan (mne) |
| `.egi` | Raw | — | EGI (mne) |
| `.eeg` | Raw | — | Nihon Kohden (mne) |
| `.set` | Raw | — | EEGLAB (mne) |
| `.con` | Raw | — | Continuous data (mne) |
