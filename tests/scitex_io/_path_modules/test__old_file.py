"""An earlier file outlives a save that fails, and a save touches no other file."""

import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

import scitex_io as sio
from scitex_io._path_modules._old_file import new_beside, old_file_kept

UNSAVABLE = {
    ".json": {"a": object()},
    ".yaml": {"a": object()},
    ".pkl": lambda: 0,
    ".xls": pd.DataFrame({"a": [1]}),
    ".xlsx": object(),
}


def _error(call, *args, **kwargs):
    try:
        call(*args, **kwargs)
    except Exception as caught:
        return type(caught)
    return None


@pytest.mark.parametrize("extension", sorted(UNSAVABLE))
def test_failed_save_leaves_the_earlier_file_as_it_was(tmp_path, extension):
    # Arrange
    path = tmp_path / f"result{extension}"
    path.write_bytes(b"earlier result")
    # Act
    error = _error(sio.save, UNSAVABLE[extension], str(path), verbose=False)
    left = {entry.name: entry.read_bytes() for entry in tmp_path.iterdir()}
    # Assert
    assert (error is not None, left) == (True, {path.name: b"earlier result"})


def test_failed_csv_save_leaves_the_earlier_file_as_it_was(tmp_path):
    # Arrange
    path = tmp_path / "result.csv"
    path.write_bytes(b"earlier result")
    table = pd.DataFrame({"a": ["plain", "\u6e29\u5ea6"]})
    # Act
    error = _error(sio.save, table, str(path), encoding="ascii", verbose=False)
    left = {entry.name: entry.read_bytes() for entry in tmp_path.iterdir()}
    # Assert
    assert (error, left) == (UnicodeEncodeError, {path.name: b"earlier result"})


def test_csv_rows_can_still_be_added(tmp_path):
    # Arrange
    path = tmp_path / "log.csv"
    sio.save(pd.DataFrame({"a": [1]}), str(path), verbose=False)
    # Act
    sio.save(pd.DataFrame({"a": [2]}), str(path), mode="a", header=False, verbose=False)
    # Assert
    assert path.read_text() == "a\n1\n2\n"


@pytest.mark.parametrize("extension", [".json", ".npy", ".pkl", ".csv", ".txt"])
def test_successful_save_leaves_only_the_new_file(tmp_path, extension):
    # Arrange
    path = tmp_path / f"result{extension}"
    path.write_bytes(b"earlier result")
    value = {".npy": np.arange(3), ".txt": "new"}.get(extension, {"a": [1]})
    # Act
    sio.save(value, str(path), verbose=False)
    left = {
        entry.name: entry.read_bytes() == b"earlier result"
        for entry in tmp_path.iterdir()
    }
    # Assert
    assert left == {path.name: False}


def _job(tmp_path, line):
    """Write a script in one folder, to be run from another one."""
    for name in ("work", "scripts"):
        (tmp_path / name).mkdir()
    (tmp_path / "scripts/job.py").write_text(f"import scitex_io as sio\n{line}\n")
    return tmp_path / "work"


def _run_job(tmp_path):
    script = str(tmp_path / "scripts/job.py")
    subprocess.run([sys.executable, script], cwd=tmp_path / "work", check=True)


@pytest.mark.parametrize("name", ["notes.json", "notes.txt", "notes.csv"])
def test_save_beside_the_script_keeps_the_same_name_in_the_working_folder(
    tmp_path, name
):
    # Arrange
    value = "'new'" if name.endswith(".txt") else "{'a': [1]}"
    work = _job(tmp_path, f"sio.save({value}, {name!r}, verbose=False)")
    (work / name).write_text("my own notes")
    # Act
    _run_job(tmp_path)
    saved = (tmp_path / "scripts/job_out" / name).is_file()
    # Assert
    assert ((work / name).read_text(), saved) == ("my own notes", True)


def test_link_in_the_working_folder_stays_without_a_request(tmp_path):
    # Arrange
    work = _job(tmp_path, "sio.save({'a': 1}, 'notes.json', verbose=False)")
    (tmp_path / "mine.txt").write_text("mine")
    (work / "notes.json").symlink_to(tmp_path / "mine.txt")
    # Act
    _run_job(tmp_path)
    # Assert
    assert (work / "notes.json").read_text() == "mine"


def test_requested_link_does_not_replace_a_real_file(tmp_path):
    # Arrange
    work = _job(
        tmp_path,
        "sio.save({'a': 1}, 'notes.json', symlink_from_cwd=True, verbose=False)",
    )
    (work / "notes.json").write_text("my own notes")
    # Act
    _run_job(tmp_path)
    # Assert
    assert (work / "notes.json").read_text() == "my own notes"


def test_requested_link_still_replaces_the_link_of_an_earlier_save(tmp_path):
    # Arrange
    work = _job(
        tmp_path,
        "sio.save({'a': 1}, 'notes.json', symlink_from_cwd=True, verbose=False)",
    )
    (tmp_path / "earlier.json").write_text("{}")
    (work / "notes.json").symlink_to(tmp_path / "earlier.json")
    # Act
    _run_job(tmp_path)
    # Assert
    assert sio.load(str(work / "notes.json")) == {"a": 1}


def test_file_stays_when_only_the_extra_link_fails(tmp_path):
    # Arrange
    path = tmp_path / "result.json"
    path.write_text('"earlier"')
    (tmp_path / "file").write_text("no folder")
    # Act
    error = _error(
        sio.save, {"a": 1}, str(path), symlink_to=str(tmp_path / "file/link.json")
    )
    # Assert
    assert (error is not None, sio.load(str(path))) == (True, {"a": 1})


FULL_DISK = """
import resource, signal, sys
import pandas as pd
import scitex_io as sio

signal.signal(signal.SIGXFSZ, signal.SIG_IGN)
# Without room Python 3.11 would leave cut .pyc files, which stop later programs.
sys.dont_write_bytecode = True
resource.setrlimit(resource.RLIMIT_FSIZE, (100_000, 100_000))
sio.save(pd.DataFrame({"a": [2] * 150_000}), sys.argv[1], mode=sys.argv[2], verbose=False)
"""


@pytest.mark.parametrize("mode", ["w", "a"])
def test_no_room_for_the_new_table_leaves_the_whole_earlier_one(tmp_path, mode):
    # Arrange
    path = tmp_path / "log.csv"
    path.write_text("a\n" + "1\n" * 150_000)
    before = path.read_bytes()
    # Act
    done = subprocess.run(
        [sys.executable, "-c", FULL_DISK, str(path), mode], capture_output=True
    )
    left = {entry.name: entry.read_bytes() == before for entry in tmp_path.iterdir()}
    # Assert
    assert (done.returncode != 0, left) == (True, {"log.csv": True})


@pytest.fixture
def closed_folder(tmp_path):
    folder = tmp_path / "closed"
    folder.mkdir()
    for name in ("result.json", "result.csv"):
        (folder / name).write_text("earlier")
    folder.chmod(0o555)
    if os.access(folder, os.W_OK):
        pytest.skip("this user may write everywhere")
    yield folder
    folder.chmod(0o755)


@pytest.mark.parametrize("name", ["result.json", "result.csv"])
def test_file_in_a_folder_without_write_permission_can_be_saved(closed_folder, name):
    # Arrange
    path = closed_folder / name
    # Act
    sio.save({"a": [1]}, str(path), verbose=False)
    # Assert
    assert path.read_text() != "earlier"


def test_failed_save_in_a_folder_without_write_permission(closed_folder):
    # Arrange
    path = closed_folder / "result.json"
    # Act
    error = _error(sio.save, {"a": object()}, str(path), verbose=False)
    # Assert
    assert (error, path.read_text()) == (TypeError, "earlier")


def test_several_threads_may_save_the_same_file(tmp_path):
    # Arrange
    path = str(tmp_path / "result.json")
    sio.save({"a": 0}, path, verbose=False)

    def save_often(number):
        return [_error(sio.save, {"a": number}, path, verbose=False) for _ in range(40)]

    # Act
    with ThreadPoolExecutor(4) as pool:
        errors = {error for part in pool.map(save_often, range(4)) for error in part}
    # Assert
    assert (errors, [entry.name for entry in tmp_path.iterdir()]) == (
        {None},
        ["result.json"],
    )


@pytest.mark.parametrize("in_place", [False, True])
def test_interrupted_block_gives_the_file_back(tmp_path, in_place):
    # Arrange
    path = tmp_path / "old.txt"
    path.write_text("earlier")
    # Act
    try:
        with old_file_kept(str(path), in_place):
            path.write_text("half")
            raise KeyboardInterrupt
    except KeyboardInterrupt:
        pass
    left = {entry.name: entry.read_text() for entry in tmp_path.iterdir()}
    # Assert
    assert left == {"old.txt": "earlier"}


def test_folder_at_the_path_is_left_alone(tmp_path):
    # Arrange
    folder = tmp_path / "store.zarr"
    folder.mkdir()
    # Act
    with old_file_kept(str(folder)):
        during = list(tmp_path.iterdir())
    # Assert
    assert (during, list(tmp_path.iterdir())) == ([folder], [folder])


def test_staged_directory_checks_the_original_before_discarding_it(tmp_path):
    # Arrange
    destination = tmp_path / "store"
    destination.mkdir()

    def reject_new_notes(prior):
        if (Path(prior) / "notes.txt").is_file():
            raise ValueError("Unexpected notes")

    def write_staged():
        with new_beside(destination, check_replaced=reject_new_notes) as staging:
            Path(staging).mkdir()
            (Path(staging) / "new").touch()
            (destination / "notes.txt").write_text("keep this")

    # Act
    error = _error(write_staged)
    remaining = {entry.name: entry.read_text() for entry in destination.iterdir()}

    # Assert
    assert (error, remaining) == (ValueError, {"notes.txt": "keep this"})
