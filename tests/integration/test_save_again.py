#!/usr/bin/env python3
"""Every format saved again: other sizes, failures, several savers, a killed program.

The earlier data must be there, or the new data, each of them whole.
"""

import os
import signal
import subprocess
import sys
import threading
import time
from functools import partial

import h5py
import numpy as np
import pandas as pd
import pytest

import scitex_io as sio

pytest.importorskip("pyarrow")
pytest.importorskip("joblib")
pytest.importorskip("openpyxl")
pytest.importorskip("scipy")

TABLES = (".csv", ".xlsx", ".parquet", ".feather")
ARRAYS = (".npz", ".pkl", ".pkl.gz", ".joblib", ".mat", ".h5")
TEXTS = (".json", ".yaml", ".txt")
ENDINGS = (*TABLES, ".npy", *ARRAYS, *TEXTS)


# Without provenance: these tests save about a thousand times.
_save = partial(sio.save, verbose=False, track=False)
_load = partial(sio.load, cache=False)


class Unsavable:
    """No format can save it."""

    def __reduce__(self):
        raise TypeError("cannot be saved")

    def __str__(self):
        raise TypeError("cannot be saved")

    __repr__ = __str__


def _value(ending, number, size):
    """Data of ``size`` values that differ from number to number."""
    numbers = np.arange(size) + number
    if ending in TABLES:
        return pd.DataFrame({"v": numbers})
    if ending == ".txt":
        return "\n".join(map(str, numbers))
    if ending == ".npy":
        return numbers
    return {"v": numbers if ending in ARRAYS else numbers.tolist()}


def _numbers(path):
    """The values in the file at ``path``."""
    path = str(path)
    if path.endswith(".h5"):
        with h5py.File(path, "r") as file:
            return file["v"][()].tolist()
    if path.endswith(".txt"):
        with open(path) as file:
            return [int(line) for line in file]
    found = _load(path)
    found = found if path.endswith(".npy") else found["v"]
    return np.asarray(found).ravel().astype(int).tolist()


def _unsavable(ending):
    good = _value(ending, 5, 50)
    if ending in TABLES:
        return good.astype(object).assign(w=[Unsavable()] * 50)
    if ending == ".npy":
        return np.array([1, Unsavable()], dtype=object)
    if ending == ".txt":
        return f"{good}\ud800"
    if ending == ".mat":  # SciPy writes an unknown object as an empty entry
        return {**good, "w": None}
    return {**good, "w": Unsavable()}


@pytest.mark.parametrize("sizes", [(1, 3000), (3000, 1), (1999, 2001)])
@pytest.mark.parametrize("ending", ENDINGS)
def test_file_saved_again_holds_the_new_values_only(tmp_path, ending, sizes):
    # Arrange
    path = tmp_path / f"x{ending}"
    _save(_value(ending, 1, sizes[0]), str(path))
    # Act
    _save(_value(ending, 2, sizes[1]), str(path))
    # Assert
    assert _numbers(path) == list(range(2, 2 + sizes[1]))


@pytest.mark.parametrize("ending", ENDINGS)
def test_failed_save_leaves_the_earlier_file_as_it_was(tmp_path, ending):
    # Arrange
    path = tmp_path / f"x{ending}"
    _save(_value(ending, 1, 3000), str(path))
    earlier = path.read_bytes()
    failed = False
    # Act
    try:
        _save(_unsavable(ending), str(path))
    except Exception:
        failed = True
    # Assert: the lock of an HDF5 file stays beside it
    left = {name for name in os.listdir(tmp_path) if not name.endswith(".lock")}
    assert (failed, path.read_bytes() == earlier, left) == (True, True, {path.name})


@pytest.mark.parametrize("sizes", [(1, 20_000, 100), (4999, 5000, 5001), (100,) * 12])
def test_groups_added_to_an_h5_file_keep_the_earlier_ones(tmp_path, sizes):
    # Arrange
    path = tmp_path / "x.h5"
    # Act
    for number, size in enumerate(sizes):
        group = {"v": np.arange(size) + number}
        _save(group, str(path), key=f"g{number}")
    # Assert
    with h5py.File(path, "r") as file:
        found = [file[f"g{n}/v"][()].tolist() for n in range(len(sizes))]
    assert found == [list(range(n, n + size)) for n, size in enumerate(sizes)]


def _save_from_threads(save, look, savers=4, turns=5):
    """What ``look`` saw while ``savers`` threads saved."""
    threads = [
        threading.Thread(target=lambda n=n: [save(n * turns + t) for t in range(turns)])
        for n in range(savers)
    ]
    seen = []
    for thread in threads:
        thread.start()
    while any(thread.is_alive() for thread in threads):
        seen.append(look())
    return seen


@pytest.mark.parametrize("ending", [*ARRAYS, ".parquet", ".feather", ".xlsx"])
def test_file_saved_by_several_threads_is_always_whole(tmp_path, ending):
    # Arrange
    path = tmp_path / f"x{ending}"
    values = [_value(ending, number, 500) for number in range(20)]
    _save(values[0], str(path))

    def look():
        found = _numbers(path)
        return found == list(range(found[0], found[0] + 500))

    # Act
    seen = _save_from_threads(
        lambda number: _save(values[number], str(path)), look
    )
    # Assert
    assert set(seen) == {True}


def test_groups_added_to_an_h5_file_by_several_threads_are_all_there(tmp_path):
    # Arrange
    path = tmp_path / "x.h5"
    # Act
    _save_from_threads(
        lambda n: _save({"v": [n]}, str(path), key=f"g{n}"),
        lambda: time.sleep(0.01),
    )
    # Assert
    with h5py.File(path, "r") as file:
        assert set(file) == {f"g{number}" for number in range(20)}


_SAVES_WITHOUT_END = """
import itertools, sys
import numpy as np
import scitex_io as sio
for number in itertools.count():
    values = np.arange(200_000) + number
    sio.save(values, sys.argv[1] + "/x.npy", verbose=False, track=False)
    sio.save({"v": values}, sys.argv[1] + "/x.h5", verbose=False, track=False)
    sio.save({"v": values[:5000].tolist()}, sys.argv[1] + "/x.json", verbose=False, track=False)
    print(number, flush=True)
"""


@pytest.mark.skipif(not hasattr(signal, "SIGKILL"), reason="no SIGKILL here")
@pytest.mark.parametrize("wait", [0.0, 0.013, 0.031, 0.057])
def test_program_killed_while_it_saves_leaves_whole_files(tmp_path, wait):
    # Arrange
    command = [sys.executable, "-c", _SAVES_WITHOUT_END, str(tmp_path)]
    program = subprocess.Popen(command, stdout=subprocess.PIPE, text=True)
    program.stdout.readline()
    time.sleep(wait)
    # Act
    program.kill()
    program.communicate()
    # Assert
    found = {
        ending: _numbers(tmp_path / f"x{ending}") for ending in (".npy", ".h5", ".json")
    }
    whole = [v == list(range(v[0], v[0] + len(v))) for v in found.values()]
    sizes = [len(v) for v in found.values()]
    assert (whole, sizes) == ([True] * 3, [200_000, 200_000, 5000])


def test_parquet_replaced_while_it_is_loaded_is_read_as_one_file(tmp_path):
    # Arrange: the sizes differ, so parts of two files do not fit together
    path = str(tmp_path / "x.parquet")
    tables = [pd.DataFrame({"v": np.arange(size)}) for size in (500, 700, 300)]
    _save(tables[0], path)
    # Act
    seen = _save_from_threads(
        lambda number: _save(tables[number % 3], path),
        lambda: len(_load(path)),
        turns=200,
    )
    # Assert
    assert set(seen) <= {500, 700, 300}


def test_parquet_folder_of_parts_is_loaded_as_one_table(tmp_path):
    # Arrange
    folder = tmp_path / "x.parquet"
    folder.mkdir()
    for part in range(2):
        pd.DataFrame({"v": [part]}).to_parquet(folder / f"{part}.parquet")
    # Act
    loaded = _load(str(folder))
    # Assert
    assert sorted(loaded["v"]) == [0, 1]


# EOF
