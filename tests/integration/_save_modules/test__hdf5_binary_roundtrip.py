"""Preserve binary values and native structured records in HDF5."""

import numpy as np
import pytest

from scitex_io import load, save

pytest.importorskip("h5py")


@pytest.mark.parametrize("payload", [b"ascii", b"", b"a\x00b", b"\xff\xfe"])
def test_hdf5_preserves_bytes(tmp_path, payload):
    # Arrange
    path = tmp_path / "data.h5"

    # Act
    actual = load(save({"payload": payload}, path), key="payload")

    # Assert
    assert isinstance(actual, bytes) and actual == payload


def test_hdf5_preserves_structured_scalar(tmp_path):
    # Arrange
    dtype = np.dtype([("count", "i4"), ("size", "f8")])
    record = np.array((5, 1.25), dtype=dtype)[()]

    # Act
    actual = load(save({"record": record}, tmp_path / "record.h5"), key="record")

    # Assert
    assert isinstance(actual, np.void) and actual.dtype == dtype and actual == record


def test_hdf5_preserves_text_and_unmarked_byte_array(tmp_path):
    # Arrange
    values = np.array([0, 128, 255], dtype=np.uint8)
    text = "Δ"

    # Act
    actual = load(save({"text": text, "values": values}, tmp_path / "controls.h5"))

    # Assert
    assert (
        actual["text"] == text
        and actual["values"].dtype == values.dtype
        and np.array_equal(actual["values"], values)
    )
