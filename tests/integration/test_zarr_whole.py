"""Saving to a .zarr store without ``key=``: all of it, or nothing."""

import threading
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import pytest

import scitex_io as sio

zarr = pytest.importorskip("zarr")


class Unsavable:
    def __array__(self, *args, **kwargs):
        raise TypeError("cannot be saved")


def _error(call, *args, **kwargs):
    try:
        call(*args, **kwargs)
    except Exception as caught:
        return type(caught).__name__


def _content(path, store_type="auto"):
    store = zarr.storage.ZipStore(path, mode="r") if store_type == "zip" else path
    group = zarr.open_group(store, mode="r")
    return {name: group[name][...].tolist() for name in group.array_keys()}


def _break_second_save(path, **options):
    sio.save({"a": np.arange(3)}, path, verbose=False, **options)
    return _error(
        sio.save, {"b": np.arange(4), "c": Unsavable()}, path, verbose=False, **options
    )


def test_failed_save_adds_no_part_to_the_store(tmp_path):
    # Arrange
    path = str(tmp_path / "x.zarr")
    # Act
    error = _break_second_save(path)
    # Assert
    assert (error, _content(path)) == ("TypeError", {"a": [0, 1, 2]})


def test_failed_save_leaves_no_work_folder(tmp_path):
    # Arrange
    path = tmp_path / "x.zarr"
    # Act
    _break_second_save(str(path))
    # Assert
    assert [entry.name for entry in path.iterdir() if entry.is_dir()] == ["a"]


def test_name_that_exists_is_refused_before_anything_is_written(tmp_path):
    # Arrange
    path = str(tmp_path / "x.zarr")
    sio.save({"a": np.arange(3)}, path, verbose=False)
    # Act
    error = _error(
        sio.save, {"b": np.arange(4), "a": np.arange(5)}, path, verbose=False
    )
    # Assert
    assert (error, _content(path)) == ("ContainsArrayError", {"a": [0, 1, 2]})


def test_arrays_of_other_names_are_added(tmp_path):
    # Arrange
    path = str(tmp_path / "x.zarr")
    sio.save({"a": np.arange(3), "g/one": np.arange(2)}, path, verbose=False)
    # Act
    sio.save({"b": np.arange(4), "g/two": np.arange(1)}, path, verbose=False)
    group = zarr.open_group(path, mode="r")
    # Assert
    assert (sorted(_content(path)), sorted(group["g"].array_keys())) == (
        ["a", "b"],
        ["one", "two"],
    )


def test_name_below_an_array_is_refused(tmp_path):
    # Arrange
    path = str(tmp_path / "x.zarr")
    sio.save({"a": np.arange(3)}, path, verbose=False)
    # Act
    error = _error(sio.save, {"a/b": np.arange(4)}, path, verbose=False)
    # Assert
    assert (error, _content(path)) == ("ContainsArrayError", {"a": [0, 1, 2]})


def test_failed_save_leaves_no_new_zip_store(tmp_path):
    # Arrange
    path = tmp_path / "x.zarr"
    # Act
    error = _error(
        sio.save, {"b": np.arange(4), "c": Unsavable()}, str(path),
        store_type="zip", verbose=False,
    )
    # Assert
    assert (error, list(tmp_path.iterdir())) == ("TypeError", [])


def _save_at_once(jobs):
    """Run all saves at the same moment; the names of their errors."""
    start = threading.Barrier(len(jobs))

    def run(job):
        start.wait()
        return _error(job)

    with ThreadPoolExecutor(len(jobs)) as pool:
        return list(pool.map(run, jobs))


@pytest.mark.parametrize("store_type", ["zip", "directory"])
def test_groups_added_by_several_savers_are_all_there(tmp_path, store_type):
    # Arrange
    path = str(tmp_path / "x.zarr")
    options = {"store_type": store_type, "verbose": False}
    jobs = [
        lambda n=n: sio.save({"a": np.arange(9)}, path, key=f"g{n}", **options)
        for n in range(6)
    ]
    # Act
    errors = _save_at_once(jobs)
    store = zarr.storage.ZipStore(path, mode="r") if store_type == "zip" else path
    groups = sorted(zarr.open_group(store, mode="r").group_keys())
    # Assert
    assert (errors, groups) == ([None] * 6, [f"g{n}" for n in range(6)])


def test_one_name_added_by_several_savers_is_saved_once(tmp_path):
    # Arrange
    path = str(tmp_path / "x.zarr")
    sio.save({"first": np.arange(3)}, path, verbose=False)
    saved = []
    # Act
    for turn in range(8):
        jobs = [
            lambda n=n: sio.save(
                {f"a{turn}": np.full(50_000, n)}, path, chunks=(5_000,), verbose=False
            )
            for n in range(6)
        ]
        errors = _save_at_once(jobs)
        values = set(zarr.open_group(path, mode="r")[f"a{turn}"][...].tolist())
        saved.append((errors.count(None), len(values)))
    # Assert
    assert saved == [(1, 1)] * 8


# EOF
