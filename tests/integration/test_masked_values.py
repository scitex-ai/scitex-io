"""Masked values: a file keeps the mask, or saving raises."""

import numpy as np
import pytest

from scitex_io import load, save

HIDDEN = np.ma.array([1.5, 77.0], mask=[False, True])
PLAIN = np.ma.array([1.5, 77.0])


@pytest.mark.parametrize(
    ("ending", "wrap"),
    [
        ("npy", lambda values: values),
        ("npy", lambda values: [values, values]),
        ("npz", lambda values: {"a": values}),
        ("npz", lambda values: [values]),
        ("npz", lambda values: {"a": [values, values]}),
        ("mat", lambda values: {"a": values}),
        ("mat", lambda values: {"s": {"a": values}}),
        ("mat", lambda values: {"a": [values, values]}),
    ],
)
def test_masked_values_raise_and_the_earlier_file_stays(tmp_path, ending, wrap):
    # Arrange
    pytest.importorskip("scipy")
    path = tmp_path / f"data.{ending}"
    save({"a": np.arange(3)}, path, verbose=False)
    earlier, told = path.read_bytes(), ""
    # Act
    try:
        save(wrap(HIDDEN), path, verbose=False)
    except ValueError as error:
        told = str(error)
    # Assert
    assert ("masked" in told, path.read_bytes() == earlier) == (True, True)


@pytest.mark.parametrize("ending", ["npz", "mat"])
def test_a_masked_array_that_hides_nothing_is_saved(tmp_path, ending):
    # Arrange
    pytest.importorskip("scipy")
    path = save({"a": PLAIN}, tmp_path / f"data.{ending}", verbose=False)
    # Act
    values = np.ravel(load(path)["a"]).tolist()
    # Assert
    assert values == [1.5, 77.0]


def test_a_dict_in_an_npy_file_keeps_the_mask(tmp_path):
    # Arrange
    path = save({"a": HIDDEN}, tmp_path / "data.npy", verbose=False)
    # Act
    values = load(path).item()["a"]
    # Assert
    assert values.tolist() == [1.5, None]
