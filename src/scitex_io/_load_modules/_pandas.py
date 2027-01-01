#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# Time-stamp: "2024-11-14 07:41:31 (ywatanabe)"
# File: ./scitex_repo/src/scitex/io/_load_modules/_pandas.py

import os


def _set_missing_words(kwargs):
    """Take only the empty cell, NaN and nan as missing.

    By default pandas also takes None, NA, null, N/A ... for missing, which are
    names of groups in real tables. A caller who gives ``na_values`` or
    ``keep_default_na`` gets what pandas makes of them.
    """
    if "na_values" not in kwargs and "keep_default_na" not in kwargs:
        kwargs["na_values"] = ["", "NaN", "nan"]
        kwargs["keep_default_na"] = False
    return kwargs


def _load_csv(lpath, **kwargs):
    """Load CSV files."""
    # Lazy import to avoid circular import issues
    import pandas as pd

    from .._save_modules._csv import is_plain_index

    if not lpath.lower().endswith(".csv"):
        raise ValueError("File must have .csv extension")

    # Handle index column - default to None to match default index=False in saving
    index_col = kwargs.pop("index_col", None)
    kwargs = _set_missing_words(kwargs)
    obj = pd.read_csv(lpath, index_col=index_col, **kwargs)

    # A first column without title that only counts the rows is the index that
    # DataFrame.to_csv writes by default. Every other column is data.
    # So are columns the caller named, and the parts of a file read bit by bit.
    if not isinstance(obj, pd.DataFrame) or kwargs.keys() & {"names", "usecols"}:
        return obj
    if len(obj.columns) and obj.columns[0] == "Unnamed: 0":
        if is_plain_index(pd.Index(obj.iloc[:, 0].array)):
            obj = obj.iloc[:, 1:]

    return obj


# def _load_csv(lpath, **kwargs):
#     """Load CSV files."""
#     if not lpath.endswith('.csv'):
#         raise ValueError("File must have .csv extension")
#     index_col = kwargs.get("index_col", 0)
#     obj = pd.read_csv(lpath, **kwargs)
#     return obj.loc[:, ~obj.columns.str.contains("^Unnamed")]


def _load_tsv(lpath, **kwargs):
    """Load TSV files."""
    import pandas as pd

    if not lpath.lower().endswith(".tsv"):
        raise ValueError("File must have .tsv extension")
    return pd.read_csv(lpath, sep="\t", **_set_missing_words(kwargs))


def _load_excel(lpath, **kwargs):
    """Load Excel files."""
    import pandas as pd

    if not lpath.lower().endswith((".xls", ".xlsx", ".xlsm", ".xlsb")):
        raise ValueError("File must have Excel extension")
    return pd.read_excel(lpath, **_set_missing_words(kwargs))


def _load_parquet(lpath, **kwargs):
    """Load Parquet files."""
    import pandas as pd

    if not lpath.lower().endswith(".parquet"):
        raise ValueError("File must have .parquet extension")
    if not os.path.isfile(lpath) or kwargs.get("filesystem") is not None:
        return pd.read_parquet(lpath, **kwargs)  # such as a folder of parts
    # Given a name, pandas opens the file twice. Saved again in between, it would
    # be read with the description of the earlier one and seem to be corrupt.
    with open(lpath, "rb") as file:
        return pd.read_parquet(file, **kwargs)


def _load_feather(lpath, **kwargs):
    """Load Feather (Arrow IPC) files."""
    import pandas as pd

    if not lpath.lower().endswith(".feather"):
        raise ValueError("File must have .feather extension")
    return pd.read_feather(lpath, **kwargs)


# def _load_excel(lpath):
#     workbook = openpyxl.load_workbook(lpath)
#     all_text = []
#     for sheet in workbook:
#         for row in sheet.iter_rows(values_only=True):
#             all_text.append(
#                 " ".join(
#                     [str(cell) if cell is not None else "" for cell in row]
#                 )
#             )
#     return "\n".join(all_text)


# EOF
