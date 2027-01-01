"""Keep Python bytes and fixed-width byte arrays when saving Zarr."""

import numpy as np
import pytest

from scitex_io import load, save
from scitex_io._load_modules._zarr import _load_zarr
from scitex_io._save_modules._zarr import _save_zarr

zarr = pytest.importorskip("zarr")


@pytest.fixture(params=[".zarr", ".zarr.zip"])
def store_path(tmp_path, request):
    return tmp_path / f"data{request.param}"


def _roundtrip(values, path, **kwargs):
    if path.suffix == ".zip":
        _save_zarr(values, str(path))
        return _load_zarr(str(path), **kwargs)
    return load(save(values, path), **kwargs)


def test_zarr_preserves_python_bytes(store_path):
    # Arrange
    values = {"payload": b"a\x00\xff", "empty": b"", "ascii": b"hello"}

    # Act
    actual = _roundtrip(values, store_path)

    # Assert
    assert actual == values


def test_zarr_preserves_fixed_width_byte_array(store_path):
    # Arrange
    values = np.array([[b"a\x00b", b"\xff"], [b"", b"cd"]], dtype="S3")

    # Act
    actual = _roundtrip({"values": values}, store_path, key="values")

    # Assert
    assert (
        isinstance(actual, np.ndarray)
        and actual.dtype == values.dtype
        and np.array_equal(actual, values)
    )


def test_zarr_preserves_numpy_byte_scalar(store_path):
    # Arrange
    value = np.bytes_(b"\xff")

    # Act
    actual = _roundtrip({"value": value}, store_path, key="value")

    # Assert
    assert actual == value


def test_zarr_preserves_text_and_uint8_array(store_path):
    # Arrange
    values = np.array([[0, 128, 255]], dtype=np.uint8)

    # Act
    actual = _roundtrip({"text": "Δ", "values": values}, store_path)

    # Assert
    assert (
        actual["text"] == "Δ"
        and actual["values"].dtype == values.dtype
        and np.array_equal(actual["values"], values)
    )


def test_zarr_custom_type_attribute_does_not_retype_uint8(tmp_path):
    # Arrange
    values = np.array([0, 128, 255], dtype=np.uint8)

    # Act
    path = save(
        {"values": values}, tmp_path / "numeric.zarr", attributes={"_type": "bytes"}
    )
    actual = load(path, key="values")

    # Assert
    assert isinstance(actual, np.ndarray) and np.array_equal(actual, values)


def test_zarr_preserves_custom_type_attribute_for_bytes(tmp_path):
    # Arrange
    value = b"hello"

    # Act
    path = save(
        {"value": value}, tmp_path / "tagged.zarr", attributes={"_type": "source"}
    )
    stored = zarr.open(path, mode="r")["value"]

    # Assert
    assert stored.attrs["_type"] == "source" and load(path, key="value") == value
