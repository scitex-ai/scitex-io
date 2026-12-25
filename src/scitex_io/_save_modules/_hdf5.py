#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# Timestamp: "2025-07-14 05:28:34 (ywatanabe)"
# File: /ssh:sp:/home/ywatanabe/proj/scitex_repo/src/scitex/io/_save_modules/_hdf5.py
# ----------------------------------------
import os
__FILE__ = __file__
__DIR__ = os.path.dirname(__FILE__)
# ----------------------------------------

import fcntl
import pickle
import shutil
import tempfile
import time
import uuid

try:
    import h5py
except ImportError:  # optional: pip install scitex-io[all]
    h5py = None
import numpy as np

import scitex_logging as slogging

log = slogging.getLogger(__name__)


class SWMRFile:
    """Context manager for SWMR-enabled HDF5 files."""

    def __init__(self, filepath, mode="r", swmr=True, timeout=300):
        self.filepath = filepath
        self.mode = mode
        self.swmr = swmr
        self.timeout = timeout
        self.file = None
        self.temp_file = None

    def __enter__(self):
        if h5py is None:
            raise ImportError(
                "HDF5 file access requires h5py; install scitex-io[scientific]."
            )
        start_time = time.time()

        while time.time() - start_time < self.timeout:
            try:
                if self.mode in ["w", "w-"]:
                    # For write mode, create new file
                    self.file = h5py.File(
                        self.filepath, self.mode, libver="latest"
                    )
                    if self.swmr:
                        self.file.swmr_mode = True
                    return self.file

                elif self.mode == "a":
                    # For append mode, handle SWMR carefully
                    if os.path.exists(self.filepath):
                        # Try to open in read mode first to check SWMR status
                        try:
                            with h5py.File(self.filepath, "r") as test_file:
                                is_swmr = test_file.swmr_mode
                        except:
                            is_swmr = False

                        if is_swmr:
                            # File is in SWMR mode, we need to copy and modify
                            self.temp_file = tempfile.NamedTemporaryFile(
                                delete=False, suffix=".h5"
                            )
                            shutil.copy2(self.filepath, self.temp_file.name)
                            self.file = h5py.File(
                                self.temp_file.name, "r+", libver="latest"
                            )
                        else:
                            # Normal append mode
                            self.file = h5py.File(
                                self.filepath, "r+", libver="latest"
                            )
                            if self.swmr:
                                self.file.swmr_mode = True
                    else:
                        # Create new file
                        self.file = h5py.File(
                            self.filepath, "w", libver="latest"
                        )
                        if self.swmr:
                            self.file.swmr_mode = True
                    return self.file

                elif self.mode == "r":
                    # Read mode with SWMR
                    self.file = h5py.File(
                        self.filepath, "r", libver="latest", swmr=True
                    )
                    return self.file

            except (OSError, IOError) as e:
                if "Resource temporarily unavailable" in str(e):
                    time.sleep(
                        0.1 * (2 ** min(5, (time.time() - start_time) / 10))
                    )
                else:
                    raise

        raise TimeoutError(
            f"Could not open {self.filepath} within {self.timeout} seconds"
        )

    def __exit__(self, exc_type, exc_val, exc_tb):
        if self.file:
            self.file.close()

        # If we used a temp file, move it back
        if self.temp_file and exc_type is None:
            shutil.move(self.temp_file.name, self.filepath)
        elif self.temp_file:
            os.unlink(self.temp_file.name)


def _require_hdf5_save():
    """Refuse an unavailable HDF5 backend before public or direct save writes."""
    if h5py is None:
        raise ImportError(
            "HDF5 saving requires h5py; install scitex-io[scientific]."
        )


def _save_hdf5(
    obj,
    spath,
    key=None,
    override=True,
    swmr=True,
    compression="gzip",
    compression_opts=4,
    max_retries=10,
    **kwargs,
):
    """
    HDF5 save function with SWMR support for HPC environments.

    The new data is written to a file of its own first and moved into ``spath``
    only when all of it could be stored, so a failed save leaves ``spath`` as it
    was.

    Parameters:
    -----------
    obj : dict or any
        Object to save
    spath : str
        Path to HDF5 file
    key : str, optional
        Key/group path within HDF5 file. Other keys in the file are kept.
        Without it the whole file is replaced.
    override : bool
        Replace what is stored under ``key`` (default). If False, raise when
        ``key`` exists.
    swmr : bool
        Enable SWMR mode (default: True)
    compression : str
        Compression algorithm (default: 'gzip')
    compression_opts : int
        Compression level (default: 4)
    max_retries : int
        Maximum number of retry attempts

    Raises
    ------
    ValueError
        If something in ``obj`` cannot be stored, or if ``override=False`` and
        the key exists.
    """
    _require_hdf5_save()
    if not isinstance(obj, dict):
        obj = {"data": obj}
    names = [str(name) for name in obj]
    if len(set(names)) < len(names):
        raise ValueError(
            f"Cannot save to HDF5: two keys have the same name as text: {names}"
        )
    whole_file = key is None
    key = "/".join(part for part in (key or "").split("/") if part)

    # Ensure directory exists
    folder, filename = os.path.split(os.path.abspath(spath))
    os.makedirs(folder, exist_ok=True)

    new_path = os.path.join(folder, f".{filename}.{uuid.uuid4().hex}.tmp")
    try:
        with h5py.File(new_path, "w", libver="latest") as new_file:
            group = new_file.require_group(key) if key else new_file
            for name, data in zip(names, obj.values()):
                _save_dataset(
                    group, name, data, compression, compression_opts, **kwargs
                )
        moved = None if whole_file else [key] if key else names
        _move_into(new_path, spath, moved, override, swmr, max_retries)
    finally:
        if os.path.exists(new_path):
            os.unlink(new_path)


def _move_into(new_path, spath, names, override, swmr, max_retries):
    """Move ``names`` from the file ``new_path`` into ``spath``.

    ``names=None`` replaces the whole file.
    """
    # Lock file for coordination
    lock_file = f"{spath}.lock"

    for attempt in range(max_retries):
        try:
            # Use file locking for write coordination
            with open(lock_file, "w") as lock_fd:
                fcntl.flock(lock_fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                try:
                    if names is None or not os.path.exists(spath):
                        os.replace(new_path, spath)
                        return
                    with h5py.File(new_path, "r") as new_file:
                        with SWMRFile(spath, "a", swmr=swmr) as h5_file:
                            _replace(new_file, h5_file, names, override, spath)
                            h5_file.flush()
                finally:
                    fcntl.flock(lock_fd, fcntl.LOCK_UN)
                return  # Success

        except OSError:
            if attempt < max_retries - 1:
                time.sleep(0.1 * (2**attempt))
            else:
                raise


def _replace(new_file, h5_file, names, override, spath):
    """Copy ``names`` completely before the old ones are removed."""
    existing = [name for name in names if name in h5_file]
    if existing and not override:
        raise ValueError(
            f"{existing} already in {spath}; nothing was saved. "
            "Use override=True to replace."
        )
    for name in names:
        if "/" in name:
            h5_file.require_group(name.rsplit("/", 1)[0])
    staging = f"__new_{uuid.uuid4().hex}"
    try:
        for i, name in enumerate(names):
            new_file.copy(name, h5_file, name=f"{staging}_{i}")
        for i, name in enumerate(names):
            if name in h5_file:
                del h5_file[name]
            h5_file.move(f"{staging}_{i}", name)
    finally:
        for name in [n for n in h5_file if n.startswith(staging)]:
            del h5_file[name]


def _save_dataset(group, name, data, compression, compression_opts, **kwargs):
    """Save a single dataset with appropriate settings.

    What HDF5 has no type for (tables with text, arrays of text or dates,
    nested dicts, ...) is pickled. Raises when that is not possible either.
    """
    try:
        if isinstance(data, str) and "\0" not in data:
            group.create_dataset(name, data=data, dtype=h5py.string_dtype())
            return

        options = {}
        if hasattr(data, "__array__"):
            # NumPy arrays and array-like objects
            values = np.asarray(data)
            # Chunk and compress large arrays
            if values.size > 1000:
                options["chunks"] = True  # Let h5py auto-determine chunks
            if values.size > 100:
                options["compression"] = compression
                options["compression_opts"] = compression_opts
            options.update(kwargs)
        elif isinstance(data, (list, tuple)):
            try:
                values = np.asarray(data)
            except Exception:  # such as lists of different lengths
                values = None
        else:
            values = data

        if _has_hdf5_type(values):
            group.create_dataset(name, data=values, **options)
        else:
            group.create_dataset(name, data=np.void(pickle.dumps(data)))

    except OSError:
        raise
    except Exception as e:
        raise ValueError(
            f"Cannot save {name!r} ({type(data).__name__}) to HDF5: {e}"
        ) from e


def _has_hdf5_type(values):
    """Whether HDF5 can hold ``values`` without pickling."""
    if values is None or isinstance(values, (str, dict)):
        return False
    try:
        h5py.h5t.py_create(np.asarray(values).dtype, logical=True)
    except TypeError:
        return False
    return True


# EOF
