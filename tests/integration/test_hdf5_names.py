"""Names and values that HDF5 would change or put elsewhere without an error."""

import numpy as np
import pytest

from scitex_io import load, save

h5py = pytest.importorskip("h5py")


@pytest.fixture
def path(tmp_path):
    file = save({"original": 11}, tmp_path / "data.h5", verbose=False)
    return save({"old": 1}, file, key="run", verbose=False)


@pytest.mark.parametrize(
    ("value", "key"),
    [
        ({"v": 7}, "run\0hidden"),
        ({"v\0hidden": 7}, "run"),
        ({"v": 7, "/outside": 5}, "run"),
        ({"v": 7, "/run-other/v": 5}, "run"),
        ({"/run": 5}, "run"),
        ({"": 5}, "run"),
        ({"a/./b": 5, "a/b": 6}, "/"),
    ],
)
def test_names_that_hdf5_would_change_keep_the_earlier_file(path, value, key):
    # Arrange
    before = path.read_bytes()
    told = ""
    # Act
    try:
        save(value, path, key=key, verbose=False)
    except ValueError as error:
        told = str(error)
    # Assert
    assert ("Cannot save to HDF5" in told, path.read_bytes() == before) == (True, True)


@pytest.mark.parametrize(
    ("value", "key", "place"),
    [
        ({"v": 7}, ".", "v"),
        ({"v": 7}, "./run//x/.", "run/x/v"),
        ({"/v": 7}, "/", "v"),
        ({"/run/./new/v": 7}, "run", "run/new/v"),
        ({"run/v": 7}, "/", "run/v"),
    ],
)
def test_a_path_is_understood_as_hdf5_does(path, value, key, place):
    # Arrange
    save(value, path, key=key, verbose=False)
    # Act
    result = [load(path, key=name) for name in (place, "original")]
    # Assert
    assert result == [7, 11]


def test_no_value_is_found_under_a_name_with_a_zero_byte(path):
    # Arrange
    key = "run\0hidden"
    # Act
    result = load(path, key=key)
    # Assert
    assert result is None


@pytest.mark.parametrize(
    "value",
    [[2**63 + 1, 1], [2**63 + 1, -1], [1j, 2**53 + 1], [[2**53 + 1, 0.5]], [b"a\0", b"b"], [b"a", [b"b\0"]]],
)
def test_a_list_that_an_array_would_change_stays_a_list(tmp_path, value):
    # Arrange
    path = save({"x": value}, tmp_path / "data.h5", verbose=False)
    # Act
    result = load(path)["x"]
    # Assert
    assert result == value


@pytest.mark.parametrize("value", [[1, 2.5], [2**63, 1], [1e300, 2], [float("inf"), 1], [b"a", b"b"]])
def test_other_lists_are_still_arrays(tmp_path, value):
    # Arrange
    path = save({"x": value}, tmp_path / "data.h5", verbose=False)
    # Act
    result = load(path)["x"]
    # Assert
    assert (type(result), result.tolist()) == (np.ndarray, value)


def test_hidden_values_of_an_array_stay_hidden(tmp_path):
    # Arrange
    value = np.ma.array([1, 2], mask=[False, True])
    path = save({"x": value}, tmp_path / "data.h5", verbose=False)
    # Act
    result = load(path)["x"]
    # Assert
    assert result.tolist() == [1, None]


@pytest.mark.parametrize(
    "fields", [[("v\0hidden", "i4")], [("r", [("v\0hidden", "i4")])], [("r", [("μ", "i4")], (2,))]]
)
def test_field_names_of_records_stay_whole(tmp_path, fields):
    # Arrange
    value = np.zeros(2, dtype=fields)
    path = save({"x": value}, tmp_path / "data.h5", verbose=False)
    # Act
    result = load(path)["x"]
    # Assert
    assert (result.dtype, result.tobytes()) == (value.dtype, value.tobytes())


@pytest.mark.parametrize("hidden", [False, True])
def test_records_with_hidden_values_stay_as_they_are(tmp_path, hidden):
    # Arrange
    value = np.ma.array([(1, 2.5), (3, 4.5)], dtype=[("a", int), ("b", float)])
    value["b"][1] = np.ma.masked if hidden else 4.5
    path = save({"x": value}, tmp_path / "records.h5", verbose=False)
    # Act
    result = load(path)["x"]
    # Assert
    assert result.tolist() == value.tolist()


def test_a_list_of_arrays_keeps_what_is_hidden(tmp_path):
    # Arrange
    value = [np.ma.array([1, 2], mask=[False, True]), np.ma.array([3, 4])]
    path = save({"x": value}, tmp_path / "records.h5", verbose=False)
    # Act
    result = load(path)["x"]
    # Assert
    assert [item.tolist() for item in result] == [[1, None], [3, 4]]


@pytest.mark.parametrize("content", [b"\x00\xff", b"abc.", b"\x80ab"])
def test_an_opaque_value_is_read_as_it_is(tmp_path, content):
    # Arrange
    path = tmp_path / "data.h5"
    with h5py.File(path, "w") as file:
        file["value"] = np.void(content)
    # Act
    value = load(path)["value"]
    # Assert
    assert (type(value), value.tobytes()) == (np.void, content)


def test_a_value_without_an_hdf5_type_still_comes_back(tmp_path):
    # Arrange
    path = save({"value": {1, 2}}, tmp_path / "data.h5", verbose=False)
    # Act
    value = load(path)["value"]
    # Assert
    assert value == {1, 2}


@pytest.mark.skipif(
    not hasattr(getattr(np, "dtypes", None), "StringDType"), reason="needs NumPy 2"
)
def test_text_of_variable_length_stays_text(tmp_path):
    # Arrange
    words = np.array(["猫", "b"], np.dtypes.StringDType())
    path = save({"value": words}, tmp_path / "data.h5", verbose=False)
    # Act
    value = load(path)["value"]
    # Assert
    assert value.tolist() == ["猫", "b"]
