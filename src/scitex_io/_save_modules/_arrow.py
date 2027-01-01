#!/usr/bin/env python3
"""What ``.parquet`` and ``.feather`` would change in a table without an error."""

import datetime
from collections.abc import Mapping

import numpy as np
import pandas as pd
from scitex_dev import try_import_optional

from ._lists import is_masked

pa = try_import_optional("pyarrow")


def _is_inexact(values):
    """Beside a missing value pandas reads integers as float64."""
    return any(int(float(value)) != int(value) for value in values)


def _moment(value):
    """A time without its zone, so that the same moment compares as equal."""
    time = pd.Timestamp(value)
    return time.tz_convert(None) if time.tzinfo else time


def _as_numbers(values):
    """``values`` as one array, or None where NumPy itself might change them."""
    if isinstance(values, np.ndarray):
        return values
    if not isinstance(values, (list, tuple)):
        return None
    try:
        numbers = np.asarray(values)
    except (TypeError, ValueError, OverflowError):  # such as lists of different lengths
        return None
    # Beside a float, NumPy rounds integers above 2**53.
    if numbers.dtype.kind == "f" and (np.abs(numbers) >= 2**53).any():
        return None
    return numbers


def _changed(before, after):
    """Whether a number, a time or text in ``before`` came back as another one."""
    if isinstance(before, np.ma.MaskedArray) and is_masked(before):
        return True  # Arrow writes the number under the mask
    if isinstance(before, (datetime.datetime, np.datetime64)):
        if pd.isna(before) or not isinstance(after, (datetime.date, np.datetime64)):
            return False
        return _moment(before) != _moment(after)
    if isinstance(before, np.generic):
        before = before.item()
    if isinstance(after, np.generic):
        after = after.item()
    if isinstance(before, Mapping) and isinstance(after, Mapping):
        return any(_changed(before[key], after.get(key)) for key in before)
    if isinstance(after, np.ndarray) and after.dtype.kind in "biuf":
        numbers = _as_numbers(before)
        if numbers is not None and numbers.dtype == after.dtype:
            return not np.array_equal(numbers, after, equal_nan=after.dtype.kind == "f")
    if isinstance(before, (list, tuple, np.ndarray)) and np.ndim(after) > 0:
        return any(map(_changed, before, after))
    if isinstance(before, (int, float)) and isinstance(after, (int, float)):
        return before == before and before != after
    return isinstance(before, (str, bytes)) and isinstance(after, (str, bytes)) and (
        type(before) is not type(after)
    )


def _check_values(values, place):
    """Raise if Arrow gives a column of Python objects back with other values."""
    kinds = ("mixed", "date")  # also "mixed-integer" and "datetime"
    if values.dtype != object or not pd.api.types.infer_dtype(values).startswith(kinds):
        return
    try:
        back = pa.array(values, from_pandas=True).to_pandas()
    except (pa.ArrowException, TypeError, ValueError, OverflowError):
        return  # the writer says itself what it cannot save
    if any(map(_changed, values, back)):
        raise ValueError(
            f"Some values would change in the file: {place}. "
            "Give them one type that holds them all, for example text."
        )


def _check_index(index):
    multi = isinstance(index, pd.MultiIndex)
    for number in range(index.nlevels):
        level = index.levels[number] if multi else index
        missing = (index.codes[number] == -1).any() if multi else level.hasnans
        present = level.dropna()
        whole = pd.api.types.infer_dtype(present) == "integer"
        if whole and missing and _is_inexact(present):
            raise ValueError(
                "The row names have a missing value and integers above 2**53, which "
                "would change. Make them a column of type Int64 before they are row names."
            )
        _check_values(pd.Series(level), "row names")


def _as_text(name):
    if isinstance(name, tuple):
        return tuple(map(_as_text, name))
    return "" if pd.isna(name) else str(name)


def _check_columns(columns, warn):
    """Send the column names through Arrow, without the values, and compare."""
    names, multi = list(columns), isinstance(columns, pd.MultiIndex)
    if all(type(name) is str for name in names):
        return
    if len(set(map(_as_text, names))) < len(set(names)):
        raise ValueError("Two columns have the same name once it is text, as 1 and '1'.")
    try:
        header = pa.Table.from_pandas(pd.DataFrame(columns=columns, dtype=float))
    except (pa.ArrowException, TypeError, ValueError):
        return  # the writer says itself what it cannot save
    try:
        back = list(header.to_pandas().columns)
    except Exception as error:  # pandas raises many kinds here
        raise ValueError(
            "With these column names the file could not be read again. "
            "Use text: table.columns = table.columns.map(str)"
        ) from error
    if list(map(_as_text, back)) != list(map(_as_text, names)):
        raise ValueError("The column names would come back as others. Use text.")
    kinds = [[list(map(type, n)) if multi else type(n) for n in x] for x in (names, back)]
    if (multi or columns.dtype == object) and kinds[0] != kinds[1]:
        warn("Column names of several types are saved as text, 1 as '1'.")


def arrow_table(table, warn, index=None):
    """Return ``table`` ready for Arrow; raise where values would be lost."""
    if pa is None:
        return table
    if isinstance(table.columns, pd.CategoricalIndex):
        # Written as categories, the names stop pandas when it reads the file.
        table = table.set_axis(table.columns.astype(table.columns.categories.dtype), axis=1)
    _check_columns(table.columns, warn)
    if index is not False:
        _check_index(table.index)
    exact = {}
    for number in range(table.shape[1]):
        values = table.iloc[:, number]
        if values.dtype != object:
            continue
        if pd.api.types.infer_dtype(values) == "integer" and values.hasnans:
            present = values.dropna()
            if _is_inexact(present):
                signed = max(present) < 2**63
                exact[number] = values.astype("Int64" if signed else "UInt64")
        _check_values(values, f"column {table.columns[number]!r}")
    if exact:
        columns = [exact.get(n, table.iloc[:, n]) for n in range(table.shape[1])]
        names = table.columns
        table = pd.concat(columns, axis=1)
        table.columns = names
    return table


# EOF
