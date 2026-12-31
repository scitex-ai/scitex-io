"""An earlier file outlives a save that fails, and a save touches no other file."""

import pickle
import subprocess
import sys

import numpy as np
import pandas as pd
import pytest

import scitex_io as sio
from scitex_io._path_modules._old_file import old_files_kept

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
    left = {entry.name: entry.read_bytes() == b"earlier result" for entry in tmp_path.iterdir()}
    # Assert
    assert left == {path.name: False}


@pytest.mark.parametrize("name", ["notes.json", "notes.txt", "notes.csv"])
def test_save_into_the_script_folder_keeps_the_same_name_in_the_working_folder(
    tmp_path, name
):
    # Arrange
    work, scripts = tmp_path / "work", tmp_path / "scripts"
    work.mkdir()
    scripts.mkdir()
    (work / name).write_text("my own notes")
    value = "'new'" if name.endswith(".txt") else "{'a': [1]}"
    (scripts / "job.py").write_text(
        f"import scitex_io as sio\nsio.save({value}, {name!r}, verbose=False)\n"
    )
    # Act
    subprocess.run([sys.executable, str(scripts / "job.py")], cwd=work, check=True)
    # Assert
    assert ((work / name).read_text(), (scripts / "job_out" / name).is_file()) == (
        "my own notes",
        True,
    )


def test_interrupted_block_gives_files_and_links_back(tmp_path):
    # Arrange
    old, link = tmp_path / "old.pkl", tmp_path / "link.pkl"
    old.write_bytes(pickle.dumps("earlier"))
    link.symlink_to("old.pkl")
    # Act
    try:
        with old_files_kept([str(old), str(link)]):
            old.write_bytes(b"half")
            raise KeyboardInterrupt
    except KeyboardInterrupt:
        pass
    left = {entry.name: entry.is_symlink() for entry in tmp_path.iterdir()}
    # Assert
    assert (left, pickle.loads(link.read_bytes())) == (
        {"old.pkl": False, "link.pkl": True},
        "earlier",
    )


def test_folders_and_missing_files_are_left_alone(tmp_path):
    # Arrange
    folder = tmp_path / "store.zarr"
    folder.mkdir()
    # Act
    with old_files_kept([str(folder), str(tmp_path / "absent")], [str(folder)]):
        during = list(tmp_path.iterdir())
    # Assert
    assert (during, list(tmp_path.iterdir())) == ([folder], [folder])
