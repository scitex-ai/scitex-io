"""Saving to HDF5: what was given comes back, or save raises."""

import contextlib

import h5py
import numpy as np
import pandas as pd
import pytest

import scitex_io as sio


def _save_and_load(obj, path, **kwargs):
    sio.save(obj, str(path), verbose=False, **kwargs)
    return sio.load(str(path))


def test_table_with_a_text_column_comes_back(tmp_path):
    # Arrange
    table = pd.DataFrame({"id": ["s1", "s2"], "v": [1.5, 2.5]})
    # Act
    loaded = _save_and_load(table, tmp_path / "t.h5")
    # Assert
    assert loaded["data"].equals(table)


@pytest.mark.parametrize(
    "values",
    [
        np.array(["a", "b"]),
        np.array(["2020-01-01", "NaT"], dtype="datetime64[D]"),
        np.array(["a", None], dtype=object),
    ],
    ids=["text", "dates", "objects"],
)
def test_array_without_hdf5_type_comes_back(tmp_path, values):
    # Arrange
    path = tmp_path / "t.h5"
    # Act
    loaded = _save_and_load({"x": values}, path)
    # Assert
    assert loaded["x"].tolist() == values.tolist()


def test_integer_keys_are_stored_as_text(tmp_path):
    # Arrange
    data = {1: np.zeros(2), 2: np.ones(2)}
    # Act
    loaded = _save_and_load(data, tmp_path / "t.h5")
    # Assert
    assert {k: v.tolist() for k, v in loaded.items()} == {"1": [0, 0], "2": [1, 1]}


def test_numbers_stay_plain_hdf5_datasets(tmp_path):
    # Arrange
    path = tmp_path / "t.h5"
    # Act
    sio.save({"x": np.arange(2000.0)}, str(path), verbose=False)
    # Assert
    with h5py.File(path, "r") as f:
        assert f["x"].dtype == np.float64


@pytest.mark.parametrize(
    "data",
    [{"x": 1, "f": lambda: 0}, {1: 1, "1": 2}, {"a/b": 1, "a": 2}],
    ids=["function", "same name as text", "group and dataset"],
)
def test_what_cannot_be_stored_raises(tmp_path, data):
    # Arrange
    path = tmp_path / "t.h5"
    # Act
    # Assert
    with pytest.raises(ValueError):
        sio.save(data, str(path), verbose=False)


@pytest.mark.parametrize("kwargs", [{}, {"key": "g"}], ids=["file", "key"])
def test_failed_save_leaves_the_file_as_it_was(tmp_path, kwargs):
    # Arrange
    path = tmp_path / "t.h5"
    sio.save({"x": np.arange(3)}, str(path), verbose=False)
    before = path.read_bytes()
    # Act
    with contextlib.suppress(ValueError):
        sio.save({"y": 1, "f": lambda: 0}, str(path), verbose=False, **kwargs)
    # Assert
    assert path.read_bytes() == before


def test_failed_save_leaves_no_other_files(tmp_path):
    # Arrange
    path = tmp_path / "t.h5"
    sio.save({"x": 1}, str(path), verbose=False)
    before = sorted(p.name for p in tmp_path.iterdir())
    # Act
    with contextlib.suppress(ValueError):
        sio.save({"f": lambda: 0}, str(path), verbose=False)
    # Assert
    assert sorted(p.name for p in tmp_path.iterdir()) == before


def test_saving_again_under_a_key_replaces_it(tmp_path):
    # Arrange
    path = tmp_path / "t.h5"
    sio.save({"x": np.zeros(3)}, str(path), key="g/h", verbose=False)
    # Act
    loaded = _save_and_load({"x": np.ones(3)}, path, key="g/h")
    # Assert
    assert loaded["g"]["h"]["x"].tolist() == [1.0, 1.0, 1.0]


def test_saving_under_a_key_keeps_the_other_keys(tmp_path):
    # Arrange
    path = tmp_path / "t.h5"
    sio.save({"x": np.zeros(3)}, str(path), key="g/other", verbose=False)
    # Act
    loaded = _save_and_load({"x": np.ones(3)}, path, key="g/h")
    # Assert
    assert loaded["g"]["other"]["x"].tolist() == [0.0, 0.0, 0.0]


@pytest.mark.parametrize("size", [5_000, 200_000])
def test_large_array_under_a_new_key_keeps_the_other_keys(tmp_path, size):
    # Arrange
    path = tmp_path / "large.h5"
    sio.save({"a": np.arange(9)}, str(path), key="one", verbose=False)
    # Act
    sio.save({"a": np.arange(size)}, str(path), key="two", verbose=False)
    with h5py.File(path, "r") as file:
        sums = {key: int(file[key]["a"][...].sum()) for key in file}
    # Assert
    assert sums == {"one": 36, "two": size * (size - 1) // 2}


@pytest.mark.parametrize("key", [None, "two"])
def test_private_file_stays_private(tmp_path, key):
    # Arrange
    path = tmp_path / "private.h5"
    sio.save({"a": 1}, str(path), key="one", verbose=False)
    path.chmod(0o600)
    # Act
    sio.save({"a": 2}, str(path), key=key, verbose=False)
    # Assert
    assert path.stat().st_mode & 0o777 == 0o600


@pytest.mark.parametrize("key", [None, "two"])
def test_link_to_the_file_stays_a_link(tmp_path, key):
    # Arrange
    sio.save({"a": 1}, str(tmp_path / "real.h5"), key="one", verbose=False)
    link = tmp_path / "link.h5"
    link.symlink_to(tmp_path / "real.h5")
    # Act
    sio.save({"b": 2}, str(link), key=key, verbose=False)
    with h5py.File(tmp_path / "real.h5", "r") as file:
        added = (key or "") + "/b" in file
    # Assert
    assert (link.is_symlink(), added) == (True, True)


def test_override_false_raises_when_the_key_exists(tmp_path):
    # Arrange
    path = tmp_path / "t.h5"
    sio.save({"x": 0}, str(path), key="g", verbose=False)
    # Act
    # Assert
    with pytest.raises(ValueError, match="already in"):
        sio.save({"x": 1}, str(path), key="g", override=False, verbose=False)


def test_override_false_saves_a_new_key(tmp_path):
    # Arrange
    path = tmp_path / "t.h5"
    sio.save({"x": 0}, str(path), key="g", verbose=False)
    # Act
    loaded = _save_and_load({"x": 1}, path, key="h", override=False)
    # Assert
    assert loaded["h"]["x"] == 1


if __name__ == "__main__":
    import os

    import pytest

    pytest.main([os.path.abspath(__file__)])

# --------------------------------------------------------------------------------
# Start of Source Code from: ~/proj/scitex-code/src/scitex/io/_save_modules/_hdf5.py
# --------------------------------------------------------------------------------
# #!/usr/bin/env python3
# # -*- coding: utf-8 -*-
# # Timestamp: "2025-07-14 05:28:34 (ywatanabe)"
# # File: /ssh:sp:~/proj/scitex_repo/src/scitex/io/_save_modules/_hdf5.py
# # ----------------------------------------
# import os
#
# __FILE__ = __file__
# __DIR__ = os.path.dirname(__FILE__)
# # ----------------------------------------
#
# import fcntl
# import pickle
# import shutil
# import tempfile
# import time
#
# import h5py
# import numpy as np
#
#
# class SWMRFile:
#     """Context manager for SWMR-enabled HDF5 files."""
#
#     def __init__(self, filepath, mode="r", swmr=True, timeout=300):
#         self.filepath = filepath
#         self.mode = mode
#         self.swmr = swmr
#         self.timeout = timeout
#         self.file = None
#         self.temp_file = None
#
#     def __enter__(self):
#         start_time = time.time()
#
#         while time.time() - start_time < self.timeout:
#             try:
#                 if self.mode in ["w", "w-"]:
#                     # For write mode, create new file
#                     self.file = h5py.File(self.filepath, self.mode, libver="latest")
#                     if self.swmr:
#                         self.file.swmr_mode = True
#                     return self.file
#
#                 elif self.mode == "a":
#                     # For append mode, handle SWMR carefully
#                     if os.path.exists(self.filepath):
#                         # Try to open in read mode first to check SWMR status
#                         try:
#                             with h5py.File(self.filepath, "r") as test_file:
#                                 is_swmr = test_file.swmr_mode
#                         except:
#                             is_swmr = False
#
#                         if is_swmr:
#                             # File is in SWMR mode, we need to copy and modify
#                             self.temp_file = tempfile.NamedTemporaryFile(
#                                 delete=False, suffix=".h5"
#                             )
#                             shutil.copy2(self.filepath, self.temp_file.name)
#                             self.file = h5py.File(
#                                 self.temp_file.name, "r+", libver="latest"
#                             )
#                         else:
#                             # Normal append mode
#                             self.file = h5py.File(self.filepath, "r+", libver="latest")
#                             if self.swmr:
#                                 self.file.swmr_mode = True
#                     else:
#                         # Create new file
#                         self.file = h5py.File(self.filepath, "w", libver="latest")
#                         if self.swmr:
#                             self.file.swmr_mode = True
#                     return self.file
#
#                 elif self.mode == "r":
#                     # Read mode with SWMR
#                     self.file = h5py.File(
#                         self.filepath, "r", libver="latest", swmr=True
#                     )
#                     return self.file
#
#             except (OSError, IOError) as e:
#                 if "Resource temporarily unavailable" in str(e):
#                     time.sleep(0.1 * (2 ** min(5, (time.time() - start_time) / 10)))
#                 else:
#                     raise
#
#         raise TimeoutError(
#             f"Could not open {self.filepath} within {self.timeout} seconds"
#         )
#
#     def __exit__(self, exc_type, exc_val, exc_tb):
#         if self.file:
#             self.file.close()
#
#         # If we used a temp file, move it back
#         if self.temp_file and exc_type is None:
#             shutil.move(self.temp_file.name, self.filepath)
#         elif self.temp_file:
#             os.unlink(self.temp_file.name)
#
#
# def _save_hdf5(
#     obj,
#     spath,
#     key=None,
#     override=False,
#     swmr=True,
#     compression="gzip",
#     compression_opts=4,
#     max_retries=10,
#     **kwargs,
# ):
#     """
#     HDF5 save function with SWMR support for HPC environments.
#
#     Parameters:
#     -----------
#     obj : dict or any
#         Object to save
#     spath : str
#         Path to HDF5 file
#     key : str, optional
#         Key/group path within HDF5 file
#     override : bool
#         Whether to override existing keys
#     swmr : bool
#         Enable SWMR mode (default: True)
#     compression : str
#         Compression algorithm (default: 'gzip')
#     compression_opts : int
#         Compression level (default: 4)
#     max_retries : int
#         Maximum number of retry attempts
#     """
#     if not isinstance(obj, dict):
#         obj = {"data": obj}
#
#     # Ensure directory exists
#     os.makedirs(os.path.dirname(spath) or ".", exist_ok=True)
#
#     # Lock file for coordination
#     lock_file = f"{spath}.lock"
#
#     for attempt in range(max_retries):
#         try:
#             # Use file locking for write coordination
#             with open(lock_file, "w") as lock_fd:
#                 fcntl.flock(lock_fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
#
#                 try:
#                     mode = "a" if os.path.exists(spath) else "w"
#
#                     with SWMRFile(spath, mode, swmr=swmr) as h5_file:
#                         if key:
#                             # Check if key exists
#                             if key in h5_file and not override:
#                                 return
#
#                             if key in h5_file and override:
#                                 del h5_file[key]
#
#                             # Create group structure
#                             parts = [p for p in key.split("/") if p]
#                             current_group = h5_file
#
#                             for part in parts[:-1]:
#                                 if part:
#                                     current_group = current_group.require_group(part)
#
#                             final_key = parts[-1] if parts else ""
#                             if final_key:
#                                 target_group = current_group.create_group(final_key)
#                             else:
#                                 target_group = current_group
#                         else:
#                             target_group = h5_file
#
#                         # Save datasets with chunking for large arrays
#                         for dataset_name, data in obj.items():
#                             _save_dataset(
#                                 target_group,
#                                 dataset_name,
#                                 data,
#                                 compression,
#                                 compression_opts,
#                                 **kwargs,
#                             )
#
#                         # Flush to ensure data is written
#                         h5_file.flush()
#
#                 finally:
#                     fcntl.flock(lock_fd, fcntl.LOCK_UN)
#
#                 return  # Success
#
#         except (OSError, IOError) as e:
#             if attempt < max_retries - 1:
#                 time.sleep(0.1 * (2**attempt))
#             else:
#                 raise
#
#     raise RuntimeError(f"Failed to save to {spath} after {max_retries} attempts")
#
#
# def _save_dataset(group, name, data, compression, compression_opts, **kwargs):
#     """Save a single dataset with appropriate settings."""
#     try:
#         if isinstance(data, str):
#             group.create_dataset(name, data=data, dtype=h5py.string_dtype())
#
#         elif hasattr(data, "__array__"):
#             # NumPy arrays and array-like objects
#             data_array = np.asarray(data)
#
#             # Determine chunk size for large arrays
#             chunks = None
#             if data_array.size > 1000:
#                 chunks = True  # Let h5py auto-determine chunks
#
#             # Check if we should use compression
#             use_compression = compression if data_array.size > 100 else None
#
#             group.create_dataset(
#                 name,
#                 data=data_array,
#                 compression=use_compression,
#                 compression_opts=compression_opts if use_compression else None,
#                 chunks=chunks,
#                 **kwargs,
#             )
#
#         elif isinstance(data, (list, tuple)) and len(data) > 0:
#             # Try to convert to array
#             try:
#                 data_array = np.asarray(data)
#                 if data_array.dtype != np.object_:
#                     group.create_dataset(name, data=data_array)
#                 else:
#                     # Pickle complex objects
#                     pickled_data = pickle.dumps(data)
#                     group.create_dataset(name, data=np.void(pickled_data))
#             except:
#                 # Pickle if conversion fails
#                 pickled_data = pickle.dumps(data)
#                 group.create_dataset(name, data=np.void(pickled_data))
#
#         else:
#             # For all other types, try direct save or pickle
#             try:
#                 group.create_dataset(name, data=data)
#             except:
#                 pickled_data = pickle.dumps(data)
#                 group.create_dataset(name, data=np.void(pickled_data))
#
#     except Exception as e:
#         print(f"Warning: Could not save dataset '{name}': {e}")
#
#
# # EOF

# --------------------------------------------------------------------------------
# End of Source Code from: ~/proj/scitex-code/src/scitex/io/_save_modules/_hdf5.py
# --------------------------------------------------------------------------------


import pytest


@pytest.fixture(params=["absent", "existing"])
def missing_hdf5_destination(request, tmp_path):
    """Two actual destination states, prepared only inside the owned fixture."""
    target = tmp_path / "output" / "result.h5"
    expected = False
    if request.param == "existing":
        target.parent.mkdir()
        expected = b"existing HDF5 destination sentinel"
        target.write_bytes(expected)
    before = sorted(str(p.relative_to(tmp_path)) for p in tmp_path.rglob("*"))
    return target, before, expected


def test_missing_h5py_refuses_before_directory_lock_or_destination_mutation(missing_hdf5_destination, tmp_path, attr_restore):
    # Arrange: genuine destination states provided by the owned fixture.
    import importlib

    saver = importlib.import_module("scitex_io._save_modules._hdf5")
    target, before, expected = missing_hdf5_destination
    attr_restore.set(saver, "h5py", None)
    # Act
    try:
        saver._save_hdf5({"data": [1, 2]}, str(target))
    except ImportError:
        pass
    # Assert
    after = sorted(str(p.relative_to(tmp_path)) for p in tmp_path.rglob("*"))
    assert (after, target.read_bytes() if target.exists() else False) == (before, expected)


def test_missing_h5py_refuses_before_directory_lock_or_destination_mutation_raises_required_dependency_error(missing_hdf5_destination, tmp_path, attr_restore):
    # Arrange: genuine destination states provided by the owned fixture.
    import importlib

    saver = importlib.import_module("scitex_io._save_modules._hdf5")
    target, before, expected = missing_hdf5_destination
    attr_restore.set(saver, "h5py", None)
    # Act
    # Assert
    with pytest.raises(ImportError, match="requires h5py"):
        saver._save_hdf5({"data": [1, 2]}, str(target))


def test_missing_h5py_swmr_entry_refuses_before_timeout_or_file_open(tmp_path, attr_restore):
    # Arrange: real SWMR context manager, including an immediate timeout.
    import importlib

    saver = importlib.import_module("scitex_io._save_modules._hdf5")
    target = tmp_path / "result.h5"
    attr_restore.set(saver, "h5py", None)
    # Act
    try:
        with saver.SWMRFile(str(target), mode="w", timeout=0):
            raise AssertionError("missing h5py entered the context")
    except ImportError:
        pass
    # Assert
    assert not target.exists()


def test_missing_h5py_swmr_entry_refuses_before_timeout_or_file_open_raises_required_dependency_error(tmp_path, attr_restore):
    # Arrange: real SWMR context manager, including an immediate timeout.
    import importlib

    saver = importlib.import_module("scitex_io._save_modules._hdf5")
    target = tmp_path / "result.h5"
    attr_restore.set(saver, "h5py", None)
    # Act
    # Assert
    with pytest.raises(ImportError, match="requires h5py"):
        with saver.SWMRFile(str(target), mode="w", timeout=0):
            raise AssertionError("missing h5py entered the context")
