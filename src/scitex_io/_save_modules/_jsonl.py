#!/usr/bin/env python3
"""JSON Lines: one JSON value a line."""

import json
from collections.abc import Iterable, Mapping

from ._csv import is_plain_index, refuse_same_names
from ._json import _convert_to_serializable, _warn_of_lost_row_names


def _rows(table):
    """The rows of a pandas table, one dict each."""
    refuse_same_names(table.columns, "columns")
    if not is_plain_index(table.index):
        raise ValueError(
            "Cannot save row names to JSON Lines; make them a column with "
            "table.reset_index()."
        )
    return table.to_dict("records")


def _save_jsonl(obj, spath):
    """Write each item of ``obj``, or each row of a table, on a line of its own."""
    if type(obj).__name__ == "DataFrame":
        obj = _rows(obj)
    if isinstance(obj, (str, bytes, bytearray, Mapping)) or not isinstance(obj, Iterable):
        raise TypeError(
            f"JSON Lines takes a list of values or a table, not {type(obj).__name__}."
        )
    lost = []
    with open(spath, "w", encoding="utf-8", newline="\n") as file:
        for value in obj:
            line = json.dumps(_convert_to_serializable(value, lost), ensure_ascii=False)
            file.write(line + "\n")
    if lost:
        _warn_of_lost_row_names(lost)


# EOF
