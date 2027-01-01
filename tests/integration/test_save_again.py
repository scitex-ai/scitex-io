#!/usr/bin/env python3
"""Every format saved again: other sizes, failures, several savers, a killed program.

The earlier data must be there, or the new data, each of them whole.
"""

import errno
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
    ending = os.path.splitext(path)[1].lower()
    if ending == ".h5":
        with h5py.File(path, "r") as file:
            return file["v"][()].tolist()
    if ending == ".txt":
        with open(path) as file:
            return [int(line) for line in file]
    found = _load(path)
    found = found if ending == ".npy" else found["v"]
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


@pytest.mark.parametrize("ending", [e for e in ENDINGS if e != ".pkl.gz"])
def test_ending_in_capitals_is_saved_over_and_loaded(tmp_path, ending):
    # Arrange
    path = tmp_path / f"x{ending.upper()}"
    _save(_value(ending, 1, 40), str(path))
    # Act
    _save(_value(ending, 2, 30), str(path))
    # Assert
    assert (_numbers(path), path.is_file()) == (list(range(2, 32)), True)


_SAVES_WITHOUT_ROOM = """
import resource, signal, sys
import numpy as np, pandas as pd
import scitex_io as sio

signal.signal(signal.SIGXFSZ, signal.SIG_IGN)
# Without room Python 3.11 would leave cut .pyc files, which stop later programs.
sys.dont_write_bytecode = True
resource.setrlimit(resource.RLIMIT_FSIZE, (20_000, 20_000))
values = np.random.default_rng(0).random(20_000)
for path in sys.argv[1:]:
    ending = "." + path.rsplit(".", 1)[1]
    value = {"v": values}
    if ending in (".csv", ".xlsx", ".parquet", ".feather"):
        value = pd.DataFrame(value)
    elif ending == ".npy":
        value = values
    elif ending == ".txt":
        value = str(values.tolist())
    elif ending in (".json", ".yaml"):
        value = {"v": values[:3000].tolist()}
    try:
        sio.save(value, path, verbose=False, track=False)
    except Exception:
        continue
    print("saved without room:", ending)
"""


@pytest.mark.skipif(sys.platform == "win32", reason="no limit for files there")
@pytest.mark.parametrize(
    "endings", [[e for e in ENDINGS if e != ".h5"], [".h5"]], ids=["others", "h5"]
)
def test_earlier_files_survive_a_full_disk(tmp_path, endings):
    # Arrange: HDF5 stands alone, because it can end the whole program
    paths = [tmp_path / f"x{ending}" for ending in endings]
    for ending, path in zip(endings, paths):
        _save(_value(ending, 1, 50), str(path))
    earlier = [path.read_bytes() for path in paths]
    command = [sys.executable, "-c", _SAVES_WITHOUT_ROOM, *map(str, paths)]
    # Act
    run = subprocess.run(command, capture_output=True, text=True, timeout=60)
    # Assert: no save ends without an error, and every file is the earlier one.
    # The YAML library prints the value it could not write, so look for our line.
    wrong = [line for line in run.stdout.splitlines() if "without room" in line]
    assert ([p.read_bytes() for p in paths] == earlier, wrong) == (True, [])


_H5_AFTER_A_FULL_DISK = """
import resource, signal, sys
import numpy as np
import scitex_io as sio

signal.signal(signal.SIGXFSZ, signal.SIG_IGN)
# Without room Python 3.11 would leave cut .pyc files, which stop later programs.
sys.dont_write_bytecode = True
resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
resource.setrlimit(resource.RLIMIT_FSIZE, (20_000, resource.RLIM_INFINITY))
path, key = sys.argv[1], sys.argv[2] or None
values = np.random.default_rng(0).random(int(sys.argv[3]))
for _ in range(3):
    try:
        sio.save({"v": values}, path, key=key, verbose=False, track=False)
    except OSError as error:
        print("error", error.errno)
resource.setrlimit(resource.RLIMIT_FSIZE, (resource.RLIM_INFINITY,) * 2)
sio.save({"v": values}, path, key=key, verbose=False, track=False)
print("saved with room")
"""


@pytest.mark.skipif(sys.platform == "win32", reason="no limit for files there")
@pytest.mark.parametrize(
    "key, size",
    # With "g" and 2400 the new values fit, but not beside the earlier ones.
    [("", "3000"), ("", "900000"), ("g", "2400"), ("g", "20000"), ("g", "900000")],
)
def test_program_goes_on_after_h5_found_the_disk_full(tmp_path, key, size):
    # Arrange
    path = tmp_path / "x.h5"
    _save({"earlier": np.arange(900.0)}, str(path))
    command = [sys.executable, "-c", _H5_AFTER_A_FULL_DISK, str(path), key, size]
    # Act: HDF5 itself ends the whole program at the next file
    run = subprocess.run(command, capture_output=True, text=True, timeout=60)
    # Assert
    said = ["error 27"] * 3 + ["saved with room"]
    assert (run.returncode, run.stdout.splitlines()) == (0, said)


_COMPRESS_ON_A_FULL_DISK = """
import resource, signal, sys
import h5py
from scitex_io.utils import compress_hdf5

signal.signal(signal.SIGXFSZ, signal.SIG_IGN)
# Without room Python 3.11 would leave cut .pyc files, which stop later programs.
sys.dont_write_bytecode = True
resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
resource.setrlimit(resource.RLIMIT_FSIZE, (20_000, 20_000))
for _ in range(3):
    try:
        compress_hdf5(sys.argv[1], sys.argv[2])
    except OSError as error:
        print("error", error.errno)
"""


@pytest.mark.skipif(sys.platform == "win32", reason="no limit for files there")
def test_program_goes_on_after_compressing_h5_found_the_disk_full(tmp_path):
    # Arrange
    path, target = tmp_path / "x.h5", tmp_path / "y.h5"
    _save({"v": np.random.default_rng(0).random(20_000)}, str(path))
    command = [sys.executable, "-c", _COMPRESS_ON_A_FULL_DISK, str(path), str(target)]
    # Act
    run = subprocess.run(command, capture_output=True, text=True, timeout=60)
    said = [line for line in run.stdout.splitlines() if line.startswith("error")]
    # Assert
    assert (run.returncode, said, target.exists()) == (0, ["error 27"] * 3, False)


_CTRL_C_WHILE_H5_IS_WRITTEN = """
import signal, sys
import numpy as np
import scitex_io as sio
from scitex_io._save_modules import _hdf5

path, event, way = sys.argv[1:]
wrong, handler = [], signal.getsignal(signal.SIGINT)
for method in ("write", "seek", "truncate", "tell", "readinto"):
    for number in (0, 1, 4):
        sio.save({"earlier": 1}, path, verbose=False, track=False)
        earlier, calls, found = open(path, "rb").read(), [], None

        def watch(frame, now, _):
            code = frame.f_code
            if (now, code.co_name, code.co_filename) == (event, method, _hdf5.__file__):
                calls.append(now)
                if len(calls) == number + 1 and way == "debugger":
                    raise KeyboardInterrupt
                if len(calls) == number + 1:
                    signal.raise_signal(signal.SIGINT)

        sys.setprofile(watch)
        try:
            sio.save({"v": np.arange(9000.0), "w": "t"}, path, verbose=False, track=False)
        except BaseException as error:
            found = type(error)
        sys.setprofile(None)
        same = open(path, "rb").read() == earlier
        if len(calls) > number and (found, same) != (KeyboardInterrupt, True):
            wrong.append((method, number, str(found), same))
print("wrong:", wrong, signal.getsignal(signal.SIGINT) is handler)
"""


@pytest.mark.parametrize("way", ["signal", "debugger"])
@pytest.mark.parametrize("event", ["call", "return"])
def test_ctrl_c_while_h5_is_written_stays_a_ctrl_c(tmp_path, event, way):
    # Arrange: a program of its own, since a fault here can make it hang
    path = str(tmp_path / "x.h5")
    command = [sys.executable, "-c", _CTRL_C_WHILE_H5_IS_WRITTEN, path, event, way]
    # Act
    run = subprocess.run(command, capture_output=True, text=True, timeout=60)
    # Assert
    said = run.stdout.splitlines()[-1:]
    assert (run.returncode, said) == (0, ["wrong: [] True"])


_CTRL_C_AT_ANY_MOMENT = """
import os, random, signal, sys, threading, time
import numpy as np
from scitex_io._save_modules._hdf5 import _save_hdf5

values, found = {"v": np.arange(60_000.0), "w": "t"}, set()
_save_hdf5(values, sys.argv[1])
start = time.perf_counter()
_save_hdf5(values, sys.argv[1])
took = time.perf_counter() - start
for number in range(60):
    moment = took * random.Random(number).random()
    timer = threading.Timer(moment, os.kill, (os.getpid(), signal.SIGINT))
    try:
        timer.start()
        try:
            _save_hdf5(values, sys.argv[1])
        finally:
            timer.join()
            time.sleep(0)
    except BaseException as error:
        found.add(type(error).__name__)
_save_hdf5(values, sys.argv[1])
print("found:", sorted(found))
"""


@pytest.mark.skipif(sys.platform == "win32", reason="os.kill ends a program there")
def test_ctrl_c_at_any_moment_of_an_h5_save_stays_a_ctrl_c(tmp_path):
    # Arrange
    command = [sys.executable, "-c", _CTRL_C_AT_ANY_MOMENT, str(tmp_path / "x.h5")]
    # Act
    run = subprocess.run(command, capture_output=True, text=True, timeout=60)
    # Assert
    said = run.stdout.splitlines()[-1:]
    assert (run.returncode, said) == (0, ["found: ['KeyboardInterrupt']"])


_CTRL_C_BETWEEN_THE_HANDLERS = """
import signal, sys
from scitex_io._save_modules import _hdf5

def own(number, frame):
    pass

others = [signal.SIGHUP, signal.SIGTERM, signal.SIGUSR1, signal.SIGUSR2]
for number in others:
    signal.signal(number, own)
default, came = signal.getsignal(signal.SIGINT), []

def watch(frame, event, _):
    names = frame.f_code.co_name, frame.f_back and frame.f_back.f_code.co_name
    if (event, *names) == ("return", "signal", sys.argv[1]) and not came:
        if signal.getsignal(signal.SIGINT) is default:
            came.append(1)
            signal.raise_signal(signal.SIGINT)

sys.setprofile(watch)
try:
    with _hdf5._SignalsLater():
        pass
except KeyboardInterrupt:
    came.append("KeyboardInterrupt")
sys.setprofile(None)
kept = [signal.getsignal(number) is own for number in others]
print(came, all(kept), signal.getsignal(signal.SIGINT) is default)
"""


@pytest.mark.skipif(sys.platform == "win32", reason="these signals are not there")
@pytest.mark.parametrize("moment", ["__enter__", "_restore"])
def test_ctrl_c_between_the_signal_handlers_loses_none_of_them(moment):
    # Arrange
    command = [sys.executable, "-c", _CTRL_C_BETWEEN_THE_HANDLERS, moment]
    # Act
    run = subprocess.run(command, capture_output=True, text=True, timeout=60)
    # Assert
    assert run.stdout.splitlines()[-1:] == ["[1, 'KeyboardInterrupt'] True True"]


_TWO_SIGNALS_WAIT = """
import signal
from scitex_io._save_modules import _hdf5

came = []
signal.signal(signal.SIGTERM, lambda number, frame: came.append("SIGTERM"))
try:
    with _hdf5._SignalsLater():
        signal.raise_signal(signal.SIGINT)
        signal.raise_signal(signal.SIGTERM)
        came.append("end of the work")
except KeyboardInterrupt:
    came.append("KeyboardInterrupt")
print(came)
"""


def test_second_signal_is_delivered_when_the_first_one_raises():
    # Arrange
    command = [sys.executable, "-c", _TWO_SIGNALS_WAIT]
    # Act
    run = subprocess.run(command, capture_output=True, text=True, timeout=60)
    # Assert
    assert run.stdout.strip() == "['end of the work', 'SIGTERM', 'KeyboardInterrupt']"


_DISK_CANNOT_BE_READ = """
import os, sys
import numpy as np
from scitex_io._save_modules import _hdf5

path = sys.argv[1]
_hdf5._save_hdf5({"v": np.arange(9000.0)}, path)
earlier = open(path, "rb").read()

def watch(frame, event, _):
    if (event, frame.f_code.co_name) == ("call", "readinto"):
        file = frame.f_locals["self"]._file  # from now on for writing only
        os.dup2(os.open(file.name, os.O_WRONLY), file.fileno())
        sys.setprofile(None)

sys.setprofile(watch)
try:
    _hdf5._save_hdf5({"v": np.arange(9000.0)}, path, key="k", max_retries=1)
except OSError as error:
    print("error", error.errno, open(path, "rb").read() == earlier)
"""


def test_program_ends_well_after_the_disk_could_not_be_read(tmp_path):
    # Arrange
    command = [sys.executable, "-c", _DISK_CANNOT_BE_READ, str(tmp_path / "x.h5")]
    # Act
    run = subprocess.run(command, capture_output=True, text=True, timeout=60)
    # Assert
    assert (run.returncode, run.stdout.split()) == (0, ["error", str(errno.EBADF), "True"])


def test_failed_h5_save_after_a_ctrl_c_gives_its_own_error(tmp_path):
    # Arrange
    path = tmp_path / "x.h5"
    found = None
    # Act: such as a program that saves what it has when it is stopped
    try:
        raise KeyboardInterrupt
    except KeyboardInterrupt:
        try:
            _save(_unsavable(".h5"), str(path))
        except BaseException as error:
            found = type(error)
    # Assert
    assert found is ValueError


# EOF
