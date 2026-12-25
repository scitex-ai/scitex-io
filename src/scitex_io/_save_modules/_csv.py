#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# Timestamp: "2025-05-16 12:12:18 (ywatanabe)"
# File: /data/gpfs/projects/punim2354/ywatanabe/scitex_repo/src/scitex/io/_save_modules/_csv.py

import numpy as np


def is_plain_index(index):
    """Whether ``index`` only counts the rows: 0, 1, 2, ... without a title."""
    import pandas as pd

    if index.nlevels > 1 or index.name is not None:
        return False
    if len(index) == 0:
        return True
    # False, True equals 0, 1 but does not count.
    counts = pd.api.types.infer_dtype(index) == "integer"
    return counts and index.equals(pd.RangeIndex(len(index)))


def refuse_same_names(names, what):
    """Raise if two of ``names`` are equal; a mapping would keep only the last."""
    if not names.is_unique:
        same = list(names[names.duplicated()].unique())
        raise ValueError(f"Cannot save a table with {what} of the same name: {same}")


def _n_values(x):
    """Number of values in an array, tensor or table; 0 for anything else."""
    shape = getattr(x, "shape", None)
    return int(np.prod(shape)) if isinstance(shape, tuple) and shape else 0


def refuse_shortened_arrays(table):
    """Raise if a cell holds an array that would be written with "..." in it."""
    longest = np.get_printoptions()["threshold"]
    for name, column in table.items() if table.ndim == 2 else [(table.name, table)]:
        if column.dtype == object and any(_n_values(x) > longest for x in column):
            raise ValueError(
                f"Cannot save the table: column {name!r} holds arrays of more than "
                f"{longest} values, and a cell would hold only a few of them. "
                "Save the arrays as .npz, .pkl or .h5."
            )


def _save_csv(obj, spath: str, **kwargs) -> None:
    """
    Save data to a CSV file, handling various input types appropriately.

    Parameters
    ----------
    obj : Any
        The object to save. Can be DataFrame, Series, ndarray, list, tuple, dict, or scalar.
    spath : str
        Path where the CSV file will be saved.
    **kwargs : dict
        Additional keyword arguments to pass to the pandas to_csv method.
        ``index`` is True by default unless the index only counts the rows.

    Returns
    -------
    None

    Raises
    ------
    ValueError
        If the object type cannot be converted to CSV format.
    """
    # Lazy import to avoid circular import issues
    import pandas as pd

    # Save the file based on type
    if isinstance(obj, (pd.Series, pd.DataFrame)):
        table = obj
    elif isinstance(obj, np.ndarray):
        table = pd.DataFrame(obj)
    elif isinstance(obj, (int, float)):
        table = pd.DataFrame([obj])
    elif isinstance(obj, (list, tuple)):
        if all(isinstance(x, (int, float)) for x in obj):
            table = pd.DataFrame(obj)
        elif all(isinstance(x, pd.DataFrame) for x in obj):
            table = pd.concat(obj)
            if all(is_plain_index(x.index) for x in obj):
                kwargs.setdefault("index", False)
        elif any(_n_values(x) for x in obj):
            raise ValueError(
                "Cannot save a list with arrays or Series in it to CSV: each would "
                "become the text of one cell. Give a table, such as "
                "numpy.vstack(arrays), or save the list as .pkl."
            )
        else:
            table = pd.DataFrame({"data": obj})
    elif isinstance(obj, dict):
        table = pd.DataFrame.from_dict(obj)
    elif callable(getattr(obj, "to_dataframe", None)):
        # PaperCollection or similar
        table = obj.to_dataframe()
    else:
        try:
            table = pd.DataFrame({"data": [obj]})
            refuse_shortened_arrays(table)
            table.to_csv(spath, **{"index": False, **kwargs})
        except Exception as e:
            raise ValueError(f"Unable to save type {type(obj)} as CSV") from e
        return

    refuse_shortened_arrays(table)
    kwargs.setdefault("index", not is_plain_index(table.index))
    table.to_csv(spath, **kwargs)
