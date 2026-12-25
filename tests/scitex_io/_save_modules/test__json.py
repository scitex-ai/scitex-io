from __future__ import annotations

import re
import warnings

import pandas as pd
import pytest

import scitex_io as sio


def test_row_names_are_written_to_json(tmp_path):
    # Arrange
    path = str(tmp_path / "i.json")
    index = pd.Index(["ctrl", "drug"], name="group")
    # Act
    sio.save(pd.DataFrame({"m": [1.0, 2.0]}, index=index), path, verbose=False)
    # Assert
    assert sio.load(path) == {"group": ["ctrl", "drug"], "m": [1.0, 2.0]}


def test_dates_as_row_names_are_written_to_json(tmp_path):
    # Arrange
    path = str(tmp_path / "i.json")
    index = pd.to_datetime(["2020-01-01"])
    # Act
    sio.save(pd.DataFrame({"m": [1]}, index=index), path, verbose=False)
    # Assert
    assert sio.load(path) == {"index": ["2020-01-01 00:00:00"], "m": [1]}


NAMED = pd.Series([3, 1], index=["ctrl", "drug"], name="n")
ONE_WARNING = {
    "alone": (NAMED, r"the Series 'n' \('ctrl', 'drug'\); only"),
    "without a name": (NAMED.rename(None), r"a Series \('ctrl', 'drug'\); only"),
    "in a dict": ({"a": [NAMED]}, r"the Series 'n' \('ctrl', 'drug'\); only"),
    "two of them": ({"a": NAMED, "b": NAMED}, r"'drug'\) and of 1 more; only"),
    "filtered rows": (pd.Series(range(9))[lambda x: x > 4], r"\(5, 6, 7, ...\)"),
}


@pytest.mark.parametrize("case", ONE_WARNING)
def test_series_that_loses_its_row_names_warns_once(tmp_path, case):
    # Arrange
    obj, message = ONE_WARNING[case]
    # Act
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        sio.save(obj, str(tmp_path / "s.json"), verbose=False)
    said = [str(w.message) for w in caught if "row names" in str(w.message)]
    # Assert
    assert [bool(re.search(message, text)) for text in said] == [True]


@pytest.mark.parametrize(
    "obj",
    [
        pd.Series([3, 1]),
        pd.Series([], dtype=float),
        NAMED.to_frame(),
        NAMED.to_dict(),
        {"a": NAMED.reset_index(drop=True)},
    ],
    ids=["plain", "empty", "to_frame", "to_dict", "reset_index"],
)
def test_nothing_is_said_when_no_row_name_is_lost(tmp_path, obj):
    # Arrange
    path = str(tmp_path / "s.json")
    # Act
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        sio.save(obj, path, verbose=False)
    # Assert
    assert [str(w.message) for w in caught if "row names" in str(w.message)] == []


def test_values_of_a_series_are_still_saved_as_a_list(tmp_path):
    # Arrange
    path = str(tmp_path / "s.json")
    # Act
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", UserWarning)
        sio.save(NAMED, path, verbose=False)
    # Assert
    assert sio.load(path) == [3, 1]


@pytest.mark.parametrize(
    "keep, saved",
    [
        (pd.Series.to_frame, {"index": ["ctrl", "drug"], "n": [3, 1]}),
        (pd.Series.to_dict, {"ctrl": 3, "drug": 1}),
    ],
    ids=["to_frame", "to_dict"],
)
def test_the_named_ways_keep_the_row_names(tmp_path, keep, saved):
    # Arrange
    path = str(tmp_path / "s.json")
    # Act
    sio.save(keep(NAMED), path, verbose=False)
    # Assert
    assert sio.load(path) == saved


def test_plain_row_numbers_are_not_written_to_json(tmp_path):
    # Arrange
    path = str(tmp_path / "i.json")
    # Act
    sio.save(pd.DataFrame({"m": [5, 6]}), path, verbose=False)
    # Assert
    assert sio.load(path) == {"m": [5, 6]}


def test_two_columns_of_the_same_name_raise(tmp_path):
    # Arrange
    table = pd.DataFrame([[1, 2]], columns=["a", "a"])
    # Act
    # Assert
    with pytest.raises(ValueError, match="same name"):
        sio.save(table, str(tmp_path / "d.json"), verbose=False)


@pytest.mark.parametrize(
    "table, saved",
    [
        (
            pd.DataFrame({"index": [1, 2]}, index=[5, 7]),
            {"level_0": [5, 7], "index": [1, 2]},
        ),
        (
            pd.DataFrame({"g": ["x", "y"]}).set_index("g", drop=False),
            {"g": ["x", "y"]},
        ),
    ],
    ids=["title is taken", "names are a column as well"],
)
def test_row_names_beside_a_column_of_that_title(tmp_path, table, saved):
    # Arrange
    path = str(tmp_path / "i.json")
    # Act
    sio.save(table, path, verbose=False)
    # Assert
    assert sio.load(path) == saved


def test_row_names_and_another_column_of_the_same_title_raise(tmp_path):
    # Arrange
    index = pd.Index(["x", "y"], name="g")
    table = pd.DataFrame({"g": [1, 2]}, index=index)
    # Act
    # Assert
    with pytest.raises(ValueError, match="row names"):
        sio.save(table, str(tmp_path / "i.json"), verbose=False)


if __name__ == "__main__":
    import os

    import pytest

    pytest.main([os.path.abspath(__file__)])

# --------------------------------------------------------------------------------
# Start of Source Code from: /home/ywatanabe/proj/scitex-code/src/scitex/io/_save_modules/_json.py
# --------------------------------------------------------------------------------
# #!/usr/bin/env python3
# # -*- coding: utf-8 -*-
# # Timestamp: "2025-05-16 12:27:18 (ywatanabe)"
# # File: /data/gpfs/projects/punim2354/ywatanabe/scitex_repo/src/scitex/io/_save_modules/_json.py
#
# import json
# import re
# from typing import Any
#
#
# class PrecisionEncoder(json.JSONEncoder):
#     """
#     Custom JSON encoder that formats FixedFloat objects with fixed decimal places.
#
#     This encoder produces output like:
#         "position": [0.250, 0.294, 0.500, 0.412]
#
#     instead of:
#         "position": [0.25, 0.294, 0.5, 0.412]
#     """
#     def default(self, obj):
#         # Handle FixedFloat from _collect_figure_metadata
#         if hasattr(obj, 'value') and hasattr(obj, 'precision'):
#             # Return a special marker that we'll post-process
#             return f"__FIXED_{obj.precision}_{obj.value}__"
#         return super().default(obj)
#
#
# def _format_fixed_floats(json_str: str) -> str:
#     """
#     Post-process JSON string to format FixedFloat markers with proper precision.
#
#     Converts: "__FIXED_3_0.25__" -> 0.250
#     """
#     pattern = r'"__FIXED_(\d+)_([-\d.]+)__"'
#
#     def replacer(match):
#         precision = int(match.group(1))
#         value = float(match.group(2))
#         return f"{value:.{precision}f}"
#
#     return re.sub(pattern, replacer, json_str)
#
#
# def _convert_to_serializable(obj: Any) -> Any:
#     """
#     Convert non-JSON-serializable objects to serializable format.
#
#     Handles:
#     - FixedFloat -> marker string for post-processing
#     - DotDict -> dict
#     - DataFrame -> dict of lists
#     - numpy arrays -> lists
#     - etc.
#     """
#     # Handle FixedFloat (from _collect_figure_metadata)
#     if hasattr(obj, 'value') and hasattr(obj, 'precision') and hasattr(obj, '__class__') and obj.__class__.__name__ == 'FixedFloat':
#         return f"__FIXED_{obj.precision}_{obj.value}__"
#
#     # Handle DotDict
#     if hasattr(obj, "__class__") and obj.__class__.__name__ == "DotDict":
#         return _convert_to_serializable(dict(obj))
#
#     # Handle pandas DataFrame
#     if hasattr(obj, "__class__") and obj.__class__.__name__ == "DataFrame":
#         return obj.to_dict("list")
#
#     # Handle numpy arrays
#     if hasattr(obj, "tolist"):
#         return obj.tolist()
#
#     # Handle dict recursively
#     if isinstance(obj, dict):
#         return {key: _convert_to_serializable(value) for key, value in obj.items()}
#
#     # Handle list recursively
#     if isinstance(obj, list):
#         return [_convert_to_serializable(item) for item in obj]
#
#     # Handle tuple
#     if isinstance(obj, tuple):
#         return list(obj)
#
#     # Default: return as-is and let json.dump handle or error
#     return obj
#
#
# def _save_json(obj, spath):
#     """
#     Save a Python object as a JSON file.
#
#     Automatically converts DotDict objects and pandas DataFrames
#     to JSON-serializable formats. Supports FixedFloat objects for
#     consistent decimal place formatting.
#
#     Parameters
#     ----------
#     obj : dict, list, DotDict, or other JSON-serializable object
#         The object to serialize to JSON.
#     spath : str
#         Path where the JSON file will be saved.
#
#     Returns
#     -------
#     None
#     """
#     # Convert to serializable format
#     serializable_obj = _convert_to_serializable(obj)
#
#     # Use custom encoder and post-process for fixed-precision floats
#     json_str = json.dumps(serializable_obj, indent=4, cls=PrecisionEncoder)
#     json_str = _format_fixed_floats(json_str)
#
#     with open(spath, "w") as f:
#         f.write(json_str)

# --------------------------------------------------------------------------------
# End of Source Code from: /home/ywatanabe/proj/scitex-code/src/scitex/io/_save_modules/_json.py
# --------------------------------------------------------------------------------
