"""JSON files have text keys only; no value may get lost over that."""

import numpy as np
import pandas as pd
import pytest

from scitex_io import load, save


def test_json_keys_become_text(tmp_path):
    # Arrange
    table = {7: "integer", 2.5: "float", True: "yes", None: "null"}
    # Act
    restored = load(save(table, tmp_path / "keys.json"))
    # Assert
    assert restored == {"7": "integer", "2.5": "float", "true": "yes", "null": "null"}


@pytest.mark.parametrize(
    "value",
    [
        {"a": {1: "integer", "1": "text"}},
        [{None: 1, "null": 2}],
        ({True: 1, "true": 2},),
        pd.DataFrame([[1, 2]], columns=[1, "1"]),
    ],
)
def test_json_keys_of_the_same_name_keep_the_earlier_file(tmp_path, value):
    # Arrange
    path = save({"earlier": 1}, tmp_path / "keys.json")
    # Act
    try:
        save(value, path)
    except ValueError as error:
        told = str(error)
    # Assert
    assert ("only the last value" in told, load(path)) == (True, {"earlier": 1})


def test_arrays_in_a_tuple_are_saved_to_json(tmp_path):
    # Arrange
    pair = {"pair": (np.arange(2), 3)}
    # Act
    restored = load(save(pair, tmp_path / "pair.json"))
    # Assert
    assert restored == {"pair": [[0, 1], 3]}
