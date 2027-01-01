"""Reject mapping fields that MATLAB serialization would omit."""

import numpy as np
import pytest

from scitex_io import load, save
from scitex_io._save_modules._matlab import _save_matlab

scipy = pytest.importorskip("scipy")
scipy_io = pytest.importorskip("scipy.io")


@pytest.mark.parametrize(
    ("payload", "field"),
    [
        ({"valid": 3, "_omitted": 5}, "_omitted"),
        ({"data": {"valid": 3, 4: 5}}, "4"),
        ({"data": [{"valid": 3, "1hidden": 5}]}, "1hidden"),
        ({"data": np.array([{"valid": 3, "_hidden": 5}], dtype=object)}, "_hidden"),
        ({"data": {"valid": 3, "truncated\x00field": 5}}, "truncated"),
        ({"data": {"valid": 3, "café": 5}}, "café"),
    ],
)
def test_matlab_save_rejects_omitted_mapping_fields(tmp_path, payload, field):
    # Arrange
    path = tmp_path / "invalid.mat"

    # Act
    expectation = pytest.raises(ValueError, match=field)

    # Assert
    with expectation:
        save(payload, path)


def test_matlab_direct_saver_keeps_destination_on_invalid_field(tmp_path):
    # Arrange
    path = tmp_path / "existing.mat"
    _save_matlab({"valid": np.array([1, 2])}, path)
    original = path.read_bytes()

    # Act
    try:
        _save_matlab({"valid": np.array([9, 10]), "_omitted": 5}, path)
    except ValueError:
        pass

    # Assert
    assert path.read_bytes() == original


def test_public_matlab_save_keeps_destination_on_invalid_field(tmp_path):
    # Arrange
    path = save({"valid": np.array([1, 2])}, tmp_path / "existing.mat")
    original = path.read_bytes()

    # Act
    try:
        save({"data": {"valid": 3, 4: 5}}, path)
    except ValueError:
        pass

    # Assert
    assert path.read_bytes() == original


def test_matlab_uppercase_suffix_preserves_numeric_arrays(tmp_path):
    # Arrange
    values = np.array([[1, 2], [3, 4]], dtype=np.int16)

    # Act
    actual = load(save({"signal": values}, tmp_path / "signal.MAT"))["signal"]

    # Assert
    assert actual.dtype == values.dtype and np.array_equal(actual, values)


OLD_SCIPY = tuple(map(int, scipy.__version__.split(".")[:2])) < (1, 18)


@pytest.mark.skipif(not OLD_SCIPY, reason="SciPy saves the workspace from 1.18 on")
def test_a_workspace_that_old_scipy_drops_keeps_the_earlier_file(tmp_path):
    # Arrange
    path = save({"signal": [1]}, tmp_path / "data.mat")
    told = ""
    # Act
    try:
        save({"signal": [2], "__function_workspace__": np.array([[3]])}, path)
    except ValueError as error:
        told = str(error)
    # Assert
    assert ("1.18 or later" in told, load(path)["signal"].tolist()) == (True, [[1]])


@pytest.mark.skipif(OLD_SCIPY, reason="needs SciPy 1.18")
def test_matlab_load_then_save_preserves_workspace_variables(tmp_path):
    # Arrange
    source = tmp_path / "source.mat"
    signal = np.array([[1, 2]], dtype=np.int16)
    workspace = np.array([[3, 4]], dtype=np.uint8)
    scipy_io.savemat(source, {"signal": signal, "__function_workspace__": workspace})

    # Act
    result = load(save(load(source), tmp_path / "copy.mat"))

    # Assert
    assert np.array_equal(result["signal"], signal) and np.array_equal(
        result["__function_workspace__"], workspace
    )
