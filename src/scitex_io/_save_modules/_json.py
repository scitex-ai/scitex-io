#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# Timestamp: "2025-05-16 12:27:18 (ywatanabe)"
# File: /data/gpfs/projects/punim2354/ywatanabe/scitex_repo/src/scitex/io/_save_modules/_json.py

import json
import warnings
from typing import Any

from ._csv import is_plain_index, refuse_same_names

_JSON_TYPES = (str, int, float, bool, type(None))


def _row_names(table):
    """The row names of a table, one list a level, titled as by ``reset_index``."""
    index = table.index
    titles = [f"level_{i}" if n is None else n for i, n in enumerate(index.names)]
    if index.nlevels == 1 and index.name is None and "index" not in table.columns:
        titles = ["index"]
    names = {}
    for i, title in enumerate(titles):
        values = index.get_level_values(i).tolist()
        if title in table.columns and table[title].tolist() == values:
            continue
        if title in names or title in table.columns:
            raise ValueError(
                f"Cannot save to JSON: {title!r} is the title of row names and of "
                "something else in the table."
            )
        names[title] = [x if isinstance(x, _JSON_TYPES) else str(x) for x in values]
    return names


def _warn_of_lost_row_names(lost):
    """One warning for all Series of a file that lose their row names."""
    title = "a Series" if lost[0].name is None else f"the Series {lost[0].name!r}"
    names = ", ".join(repr(x) for x in lost[0].index[:3].tolist())
    if len(lost[0]) > 3:
        names += ", ..."
    others = f" and of {len(lost) - 1} more" if len(lost) > 1 else ""
    warnings.warn(
        f"The JSON file has no row names of {title} ({names}){others}; only the "
        "values are saved. To keep the row names, save series.to_frame() or "
        "series.to_dict().",
        UserWarning,
        stacklevel=3,
    )


def _keys_kept_apart(table):
    """``table``, unless two of its keys have the same name in a JSON file."""
    if all(isinstance(key, str) for key in table):
        return table
    seen = {}
    for key in table:
        name = next(iter(json.loads(json.dumps({key: 0}))))
        if name in seen:
            raise ValueError(
                f"Cannot save to JSON: the keys {seen[name]!r} and {key!r} are both "
                f"{name!r} there, and only the last value would be read back."
            )
        seen[name] = key
    return table


def _convert_to_serializable(obj: Any, lost: list) -> Any:
    """
    Convert non-JSON-serializable objects to serializable format.

    Handles:
    - DotDict -> dict
    - DataFrame -> dict of lists; row names come first, as a list of their own
    - Series -> list of its values; one with row names is put in ``lost``
    - numpy arrays -> lists
    - etc.
    """
    # Handle DotDict
    if hasattr(obj, '__class__') and obj.__class__.__name__ == 'DotDict':
        return _convert_to_serializable(dict(obj), lost)

    # Handle pandas DataFrame
    if hasattr(obj, '__class__') and obj.__class__.__name__ == 'DataFrame':
        refuse_same_names(obj.columns, "columns")
        # Rows without columns are only in the index.
        rows_only = len(obj.index) and not len(obj.columns)
        plain = is_plain_index(obj.index) and not rows_only
        names = {} if plain else _row_names(obj)
        return _keys_kept_apart({**names, **obj.to_dict("list")})

    if hasattr(obj, '__class__') and obj.__class__.__name__ == 'Series':
        if not is_plain_index(obj.index):
            lost.append(obj)

    # Handle numpy arrays
    if hasattr(obj, 'tolist'):
        return obj.tolist()

    # Handle dict recursively
    if isinstance(obj, dict):
        _keys_kept_apart(obj)
        return {key: _convert_to_serializable(value, lost) for key, value in obj.items()}

    # Handle list and tuple recursively
    if isinstance(obj, (list, tuple)):
        return [_convert_to_serializable(item, lost) for item in obj]

    # Default: return as-is and let json.dump handle or error
    return obj


def _save_json(obj, spath):
    """
    Save a Python object as a JSON file.

    Automatically converts DotDict objects and pandas DataFrames
    to JSON-serializable formats.

    Parameters
    ----------
    obj : dict, list, DotDict, or other JSON-serializable object
        The object to serialize to JSON.
    spath : str
        Path where the JSON file will be saved.

    Returns
    -------
    None
    """
    # Convert to serializable format
    lost = []
    serializable_obj = _convert_to_serializable(obj, lost)
    if lost:
        _warn_of_lost_row_names(lost)

    with open(spath, "w") as f:
        json.dump(serializable_obj, f, indent=4)
