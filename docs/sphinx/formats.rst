Supported Formats
=================

scitex-io supports **30+ file formats** out of the box. Format is determined
automatically from the file extension.

Format Table
------------

.. list-table:: **Table 1.** Built-in formats. All formats use the same ``save()``/``load()`` API.
   :header-rows: 1
   :widths: 20 20 10 10 40

   * - Category
     - Extensions
     - Save
     - Load
     - Backend
   * - **Spreadsheet**
     - ``.csv``, ``.tsv``
     - Yes (``.tsv``: text only)
     - Yes
     - pandas
   * - **Excel**
     - ``.xlsx``, ``.xls``, ``.xlsm``, ``.xlsb``
     - ``.xlsx`` only
     - Yes
     - openpyxl / xlrd
   * - **Columnar**
     - ``.parquet``, ``.feather``
     - Yes
     - Yes
     - pyarrow / fastparquet
   * - **NumPy**
     - ``.npy``, ``.npz``
     - Yes
     - Yes
     - numpy
   * - **HDF5**
     - ``.hdf5``, ``.h5``
     - Yes
     - Yes
     - h5py
   * - **Zarr**
     - ``.zarr``, ``.zarr.zip``
     - Yes
     - Yes
     - zarr
   * - **MATLAB**
     - ``.mat``
     - Yes
     - Yes
     - scipy.io
   * - **netCDF**
     - ``.nc``
     - No
     - Yes
     - xarray (``pip install 'scitex-io[netcdf]'``)
   * - **Pickle**
     - ``.pkl``, ``.pickle``, ``.pkl.gz``
     - Yes
     - Yes
     - pickle / gzip
   * - **Joblib**
     - ``.joblib``
     - Yes
     - Yes
     - joblib
   * - **PyTorch**
     - ``.pth``, ``.pt``
     - Yes
     - Yes
     - torch
   * - **CatBoost**
     - ``.cbm``
     - Yes
     - Yes
     - catboost
   * - **JSON**
     - ``.json``
     - Yes
     - Yes
     - json (stdlib)
   * - **JSON Lines**
     - ``.jsonl``
     - Yes
     - Yes
     - json (stdlib)
   * - **YAML**
     - ``.yaml``, ``.yml``
     - Yes
     - Yes
     - ruamel.yaml (YAML 1.2)
   * - **Text**
     - ``.txt``, ``.md``, ``.log``, ``.event``, ``.py``, ``.sh``
     - Yes (not ``.event``)
     - Yes
     - built-in open()
   * - **PDF**
     - ``.pdf``
     - Yes (figures)
     - Yes (text extract)
     - matplotlib / pdfplumber
   * - **Word**
     - ``.docx``
     - No
     - Yes
     - python-docx
   * - **Code**
     - ``.css``, ``.js``
     - Yes
     - Yes
     - built-in open()
   * - **Images**
     - ``.png``, ``.jpg``, ``.jpeg``, ``.gif``, ``.tiff``, ``.tif``, ``.svg``
     - Yes
     - Yes (not ``.gif``, ``.svg``)
     - PIL / matplotlib
   * - **Video**
     - ``.mp4``
     - Yes
     - No
     - matplotlib.animation
   * - **HTML**
     - ``.html``
     - Yes
     - No
     - built-in
   * - **LaTeX**
     - ``.tex``
     - Yes
     - Yes
     - built-in
   * - **BibTeX**
     - ``.bib``
     - Yes
     - Yes
     - bibtexparser
   * - **SQLite**
     - ``.db``, ``.sqlite``
     - No
     - Yes
     - scitex-db (``pip install 'scitex-io[db]'``)
   * - **XML**
     - ``.xml``
     - No
     - Yes
     - xml.etree (stdlib)
   * - **Optuna**
     - (study objects)
     - Yes
     - Yes
     - optuna
   * - **EEG**
     - ``.vhdr``, ``.vmrk``, ``.edf``, ``.bdf``, ``.gdf``, ``.cnt``, ``.egi``, ``.eeg``, ``.set``, ``.con``
     - No
     - Yes
     - mne

MATLAB files written by ``save()`` store scalars as 1 × 1 arrays and
one-dimensional vectors as rows. To save a column vector, reshape the
array to ``(n, 1)`` before saving. Use the default load options to preserve
complex values. If you need logical variables as NumPy booleans, pass
``mat_dtype=True`` and select those variables with ``variable_names``.
Both ``mat_dtype=True`` and ``matlab_compatible=True`` raise an error if
SciPy would discard imaginary components.


Two-Tier Registry
-----------------

.. code-block:: text

   ┌──────────────────────────────────────────┐
   │           Format Lookup Order             │
   ├──────────────────────────────────────────┤
   │  1. User-registered handlers  (priority) │
   │  2. Built-in handlers         (fallback) │
   └──────────────────────────────────────────┘

User handlers always take precedence. This means you can:

- **Override** a built-in format (e.g., use a custom CSV parser)
- **Extend** with new formats (e.g., ``.arrow``, ``.orc``, custom binary)

Zarr stores that contain pickled values require ``load(path, allow_pickle=True)``
(or ``explorer.load(key, allow_pickle=True)``). Enable this only for trusted stores.
- **Swap** backends without changing calling code


Optional Dependencies
---------------------

Not all backends are installed by default. If a format's backend is missing,
``save()``/``load()`` will raise an ``ImportError`` with installation instructions.

.. code-block:: python

   >>> load("data.hdf5")
   ImportError: h5py is required for HDF5 support.
   Install with: pip install h5py
