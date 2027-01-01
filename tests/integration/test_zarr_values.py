"""Names and values that Zarr would change without an error."""

import numpy as np
import pytest

from scitex_io import load, save

pytest.importorskip("zarr")


@pytest.fixture
def path(tmp_path):
    return tmp_path / "data.zarr"


@pytest.mark.parametrize(
    "value",
    [
        [2**63 + 1, 1],
        [1, "a"],
        ["a\0", "b"],
        [b"a\0", b"b"],
        [[1], [1, 2]],
        "a\0",
        2**70,
    ],
)
def test_what_an_array_would_change_comes_back_the_same(path, value):
    # Arrange
    save({"x": value}, path, verbose=False)
    # Act
    result = load(path)["x"]
    # Assert
    assert result == value


@pytest.mark.parametrize("value", [[1, 2], [1, 2.5], ["a", "b"], [True, False]])
def test_other_lists_are_still_arrays(path, value):
    # Arrange
    save({"x": value}, path, verbose=False)
    # Act
    result = load(path)["x"]
    # Assert
    assert (type(result), result.tolist()) == (np.ndarray, value)


def test_hidden_values_of_an_array_stay_hidden(path):
    # Arrange
    save({"x": np.ma.array([1, 2], mask=[False, True])}, path, verbose=False)
    # Act
    result = load(path)["x"]
    # Assert
    assert result.tolist() == [1, None]


@pytest.mark.parametrize("name", ["zarr.json", "a/.zattrs", "", "a\0b"])
def test_names_zarr_cannot_have_leave_the_store_alone(path, name):
    # Arrange
    save({"earlier": 1}, path, verbose=False)
    told = ""
    # Act
    try:
        save({name: 5}, path, verbose=False)
    except ValueError as error:
        told = str(error)
    # Assert
    assert ("cannot have the name" in told, list(load(path))) == (True, ["earlier"])
