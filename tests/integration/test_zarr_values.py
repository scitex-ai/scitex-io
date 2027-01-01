"""Names and values that Zarr would change without an error."""

import numpy as np
import pytest

from scitex_io import ZarrExplorer, load, save
from scitex_io._load_modules._zarr import _load_zarr_dataset

zarr = pytest.importorskip("zarr")


@pytest.fixture
def path(tmp_path):
    return tmp_path / "data.zarr"


@pytest.mark.parametrize("name", ["data.zarr.zip", "data.ZARR.ZIP"])
def test_zarr_zip_suffix_round_trips_an_array(tmp_path, name):
    # Arrange
    path = tmp_path / name
    values = np.arange(6, dtype=np.int16).reshape(2, 3)
    # Act
    save({"x": values}, path, verbose=False)
    result = load(path)["x"]
    # Assert
    assert (path.is_file(), result.dtype, result.shape, result.tolist()) == (
        True,
        values.dtype,
        values.shape,
        values.tolist(),
    )


@pytest.mark.parametrize("name", ["data.zarr", "data.zarr.zip"])
def test_load_reads_an_existing_zarr_zip_archive(tmp_path, name):
    # Arrange
    source = tmp_path / "source.zarr"
    save({"x": [4, 5]}, source, store_type="zip", verbose=False)
    path = source.rename(tmp_path / name)
    # Act
    result = load(path)
    # Assert
    assert result["x"].tolist() == [4, 5]


@pytest.mark.parametrize(
    ("name", "store_type", "key"),
    [
        ("data.zarr", "directory", None),
        ("data.zarr.zip", "zip", None),
        ("older.zarr", "zip", "nested/x"),
    ],
)
def test_zarr_pickle_requires_explicit_permission(tmp_path, name, store_type, key):
    # Arrange
    path = tmp_path / name
    save({"x": [1, "a"]}, path, key="nested", store_type=store_type, verbose=False)

    # Act
    def read():
        return load(path, key=key)

    # Assert
    with pytest.raises(ValueError, match="allow_pickle=True"):
        read()


def test_trusted_zarr_zip_loads_a_selected_pickled_value(tmp_path):
    # Arrange
    path = tmp_path / "data.zarr.zip"
    save({"x": [1, "a"]}, path, key="nested", verbose=False)
    # Act
    result = load(path, key="nested/x", allow_pickle=True)
    # Assert
    assert result == [1, "a"]


@pytest.mark.parametrize("codec_role", ["compressors", "filters"])
def test_zarr_v2_rejects_pickle_codec_before_reading_chunks(path, codec_role):
    # Arrange
    from numcodecs import Pickle

    metadata = {"compressors": None, codec_role: [Pickle()]}
    array = zarr.create_array(str(path), shape=(0,), dtype="i4", zarr_format=2, **metadata)

    # Act
    def read():
        return _load_zarr_dataset(array)

    # Assert
    with pytest.raises(ValueError, match="pickle codec"):
        read()


def test_zarr_v2_loads_numeric_values_with_ordinary_codecs(path):
    # Arrange
    values = np.arange(4, dtype=np.int16)
    zarr.create_array(str(path), data=values, zarr_format=2)
    # Act
    result = load(path)
    # Assert
    assert (result.dtype, result.tolist()) == (values.dtype, values.tolist())


def test_zarr_explorer_requires_permission_for_pickled_values(path):
    # Arrange
    save({"x": [1, "a"]}, path, verbose=False)

    # Act
    def read():
        with ZarrExplorer(str(path)) as explorer:
            return explorer.load("x")

    # Assert
    with pytest.raises(ValueError, match="allow_pickle=True"):
        read()


def test_zarr_explorer_loads_a_trusted_pickled_value(path):
    # Arrange
    save({"x": [1, "a"]}, path, verbose=False)
    # Act
    with ZarrExplorer(str(path)) as explorer:
        result = explorer.load("x", allow_pickle=True)
    # Assert
    assert result == [1, "a"]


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
    result = load(path, allow_pickle=True)["x"]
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
    result = load(path, allow_pickle=True)["x"]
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


@pytest.mark.parametrize("hidden", [False, True])
def test_records_with_hidden_values_stay_as_they_are(tmp_path, hidden):
    # Arrange
    value = np.ma.array([(1, 2.5), (3, 4.5)], dtype=[("a", int), ("b", float)])
    value["b"][1] = np.ma.masked if hidden else 4.5
    path = save({"x": value}, tmp_path / "records.zarr", verbose=False)
    # Act
    result = load(path, allow_pickle=True)["x"]
    # Assert
    assert result.tolist() == value.tolist()


def test_a_list_of_arrays_keeps_what_is_hidden(tmp_path):
    # Arrange
    value = [np.ma.array([1, 2], mask=[False, True]), np.ma.array([3, 4])]
    path = save({"x": value}, tmp_path / "records.zarr", verbose=False)
    # Act
    result = load(path, allow_pickle=True)["x"]
    # Assert
    assert [item.tolist() for item in result] == [[1, None], [3, 4]]
