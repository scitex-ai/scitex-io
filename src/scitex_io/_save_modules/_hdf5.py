#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# Timestamp: "2025-07-14 05:28:34 (ywatanabe)"
# ----------------------------------------
import os
__FILE__ = __file__
__DIR__ = os.path.dirname(__FILE__)
# ----------------------------------------

import errno
import fcntl
import functools
import io
import pickle
import shutil
import signal
import tempfile
import threading
import time
import uuid
from contextlib import contextmanager

try:
    import h5py
except ImportError:  # optional: pip install scitex-io[all]
    h5py = None
import numpy as np

import scitex_logging as slogging

log = slogging.getLogger(__name__)

# Marks the uint8 dataset that was saved from Python bytes.
_BINARY_ATTR = "_scitex_binary"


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


# Disk full, quota used up, file too large: trying again does not help.
_NO_ROOM = {errno.ENOSPC, errno.EDQUOT, errno.EFBIG}


class _SignalsLater:
    """Ctrl-C and other signals wait while HDF5 is at work.

    HDF5 calls ``_Disk`` back. An exception raised there, such as the
    KeyboardInterrupt of a Ctrl-C, would go through HDF5 and h5py, which do not
    stand it: it can be lost, come out as another error, or never end. So the
    signals are noted, and delivered by ``deliver`` or at the end.
    """

    def __enter__(self):
        self._handlers, self._came, self._ended = {}, [], False
        # Python runs handlers in the main thread only.
        if threading.current_thread() is threading.main_thread():
            try:
                for number in signal.valid_signals():
                    handler = signal.getsignal(number)
                    if callable(handler):
                        self._handlers[number] = handler
                        signal.signal(number, self._note)
            except BaseException:  # a signal that came just now
                self._restore()
                raise
        return self

    def _note(self, number, frame):
        self._came.append((number, frame))

    def _restore(self):
        done = False
        try:
            for number, handler in self._handlers.items():
                if signal.getsignal(number) == self._note:
                    signal.signal(number, handler)
            done = True
        finally:
            if not done:  # a signal that came just now: the others as well
                self._restore()

    def deliver(self):
        while self._came:
            number, frame = self._came.pop(0)
            done = False
            try:
                self._handlers[number](number, frame)
                done = True
            finally:
                if not done and self._ended:  # it raised: the others as well
                    self.deliver()

    def __exit__(self, *_):
        self._ended = True
        try:
            self._restore()
        finally:
            self.deliver()


def _error_kept(method):
    """Keep what goes wrong in a method of ``_Disk``; then do it without the disk."""

    @functools.wraps(method)
    def kept(self, *args):
        at, size = self._at, self._size
        try:
            return method(self, *args)
        except BaseException as error:  # also what a debugger raises
            if self.error is None:
                # Its traceback would keep what h5py opened the file with until
                # the program ends, which is too late: a segmentation fault.
                self.error = error.with_traceback(None)
        self._at, self._size = at, size
        return method(self, *args)

    return kept


class _Disk(io.RawIOBase):
    """The file HDF5 writes to. HDF5 is never told of an error, such as a full disk.

    After one failed write HDF5 ends the whole program (segmentation fault)
    at the next file it opens. So the first error is kept here, for ``check``,
    and everything HDF5 writes from then on is only remembered by its size.
    """

    def __init__(self, path, mode, signals):
        self._signals = signals
        self._file = open(path, mode, buffering=0)
        self._at = 0
        self._size = os.path.getsize(path)
        self._small = {}  # what HDF5 may want to read again after an error
        self.error = None

    def check(self):
        self._signals.deliver()
        if self.error is not None:
            raise self.error

    def readable(self):
        return True

    writable = seekable = readable

    @_error_kept
    def seek(self, offset, whence=os.SEEK_SET):
        self._at = offset + {0: 0, 1: self._at, 2: self._size}[whence]
        return self._at

    @_error_kept
    def tell(self):
        return self._at

    @_error_kept
    def readinto(self, buffer):
        view = memoryview(buffer).cast("B")
        size = max(0, min(len(view), self._size - self._at))
        done = 0
        while self.error is None and done < size:
            part = os.pread(self._file.fileno(), size - done, self._at + done)
            if not part:
                break
            view[done : done + len(part)] = part
            done += len(part)
        view[done:size] = bytes(size - done)
        for start, data in self._small.items():
            first = max(start, self._at)
            last = min(start + len(data), self._at + size)
            if first < last:
                piece = data[first - start : last - start]
                view[first - self._at : last - self._at] = piece
        self._at += size
        return size

    @_error_kept
    def write(self, data):
        view = memoryview(data).cast("B")
        done = 0
        while self.error is None and done < len(view):
            done += os.pwrite(self._file.fileno(), view[done:], self._at + done)
        if self.error is not None and len(view) <= 65536:
            self._small.pop(self._at, None)
            self._small[self._at] = bytes(view)
        self._at += len(view)
        self._size = max(self._size, self._at)
        return len(view)

    @_error_kept
    def truncate(self, size=None):
        self._size = self._at if size is None else size
        if self.error is None:
            self._file.truncate(self._size)
        return self._size

    def close(self):
        if not self.closed:
            self._file.close()
        super().close()


@contextmanager
def _hdf5_on_disk(path, mode, libver="latest"):
    """An HDF5 file to write to, and its disk: ``mode`` is "w" (new) or "r+".

    ``disk.check()`` after a flush raises what went wrong so far.
    """
    with (
        _SignalsLater() as signals,
        _Disk(path, {"w": "w+b", "r+": "r+b"}[mode], signals) as disk,
    ):
        try:
            with h5py.File(disk, mode, libver=libver) as file:
                yield file, disk
        except Exception:
            if disk.error is None:
                signals.deliver()
                raise
        # Not inside ``except``: h5py's error would hang on to ours, and with it
        # what h5py opened the file with, until the program ends.
        disk.check()


def _require_hdf5_save():
    """Refuse an unavailable HDF5 backend before public or direct save writes."""
    if h5py is None:
        raise ImportError(
            "HDF5 saving requires h5py; install scitex-io[scientific]."
        )


def _path_in_file(path):
    """``path`` as HDF5 understands it: ``/a//./b/`` is ``a/b``."""
    if "\0" in path:
        raise ValueError(f"Cannot save to HDF5: a zero byte ends the name {path!r}.")
    return "/".join(part for part in path.split("/") if part not in ("", "."))


def _name_under(key, name):
    """The path of ``name`` below ``key``; one that begins with / starts at the top."""
    path = _path_in_file(name)
    if key and name.startswith("/"):
        if not path.startswith(f"{key}/"):
            raise ValueError(f"Cannot save to HDF5: {name!r} is outside of {key!r}.")
        path = path[len(key) + 1 :]
    if not path:
        raise ValueError(f"Cannot save to HDF5: {name!r} is no name for a value.")
    return path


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
    Save to an HDF5 file, whole or under one key.

    Everything is written to new files beside ``spath``; the complete one takes
    its place at the end, so a failed save leaves ``spath`` as it was. With
    ``key`` the file is copied for that: the disk holds it twice for a moment.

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
        Has no effect on saving any more; still accepted.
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
    whole_file = key is None
    key = _path_in_file(key or "")
    names = [_name_under(key, str(name)) for name in obj]
    if len(set(names)) < len(names):
        raise ValueError(
            f"Cannot save to HDF5: two keys have the same name as text: {names}"
        )

    # Ensure directory exists
    spath = os.path.realpath(spath)
    folder, filename = os.path.split(spath)
    os.makedirs(folder, exist_ok=True)

    new_path = os.path.join(folder, f".{filename}.{uuid.uuid4().hex}.tmp")
    try:
        with _hdf5_on_disk(new_path, "w") as (new_file, disk):
            group = new_file.require_group(key) if key else new_file
            for name, data in zip(names, obj.values()):
                _save_dataset(
                    group, name, data, compression, compression_opts, **kwargs
                )
                disk.check()
        moved = None if whole_file else [key] if key else names
        _move_into(new_path, spath, moved, override, max_retries)
    finally:
        if os.path.exists(new_path):
            os.unlink(new_path)


def _move_into(new_path, spath, names, override, max_retries):
    """Move ``names`` from the file ``new_path`` into ``spath``.

    ``names=None`` replaces the whole file.
    """
    # Lock file for coordination
    lock_file = f"{spath}.lock"
    complete = f"{new_path}.complete"

    for attempt in range(max_retries):
        try:
            # Use file locking for write coordination
            with open(lock_file, "w") as lock_fd:
                fcntl.flock(lock_fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                try:
                    if not os.path.exists(spath):
                        os.replace(new_path, spath)
                        return
                    if names is None:
                        shutil.copymode(spath, new_path)
                        os.replace(new_path, spath)
                        return
                    # Never in the file itself: broken off in between, HDF5
                    # cannot open it any more.
                    shutil.copy2(spath, complete)
                    with h5py.File(new_path, "r") as new_file:
                        with _hdf5_on_disk(complete, "r+") as (h5_file, _):
                            _replace(new_file, h5_file, names, override, spath)
                            h5_file.flush()
                    os.utime(complete)
                    os.replace(complete, spath)
                finally:
                    if os.path.exists(complete):
                        os.unlink(complete)
                    fcntl.flock(lock_fd, fcntl.LOCK_UN)
                return  # Success

        except OSError as error:
            full = error.errno in _NO_ROOM or "No space left" in str(error)
            if attempt < max_retries - 1 and not full:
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
            written = group.create_dataset(
                name, data=data, dtype=h5py.string_dtype()
            )
            group.file.flush()
            del written
            return

        if isinstance(data, bytes):
            # As a string, HDF5 would end it at a zero byte.
            dataset = group.create_dataset(
                name, data=np.frombuffer(data, dtype=np.uint8)
            )
            dataset.attrs[_BINARY_ATTR] = True
            return

        options = {}
        if np.ma.is_masked(data):
            values = None  # HDF5 would show what the mask hides
        elif hasattr(data, "__array__"):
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
            if values is not None and _changes_as_array(data, values):
                values = None
        else:
            values = data

        if _has_hdf5_type(values):
            written = group.create_dataset(name, data=values, **options)
        else:
            written = group.create_dataset(name, data=np.void(pickle.dumps(data)))
        # h5py hides an error, such as a full disk, that comes up when a dataset
        # is closed. While ``written`` is open, flush() raises it.
        group.file.flush()
        del written

    except OSError:
        raise
    except Exception as e:
        raise ValueError(
            f"Cannot save {name!r} ({type(data).__name__}) to HDF5: {e}"
        ) from e


def _changes_as_array(data, values):
    """Whether the list ``data`` has other values as the array ``values``.

    Large integers beside a float are rounded, and ``bytes`` lose zero bytes at
    their end.
    """
    if values.dtype.kind == "f":
        if not (np.abs(values) >= 2**53).any():
            return False
        before = np.asarray(data, dtype=object).ravel()
        return any(
            isinstance(item, (int, np.integer)) and int(item) != int(value)
            for item, value in zip(before, values.ravel())
            if np.isfinite(value)
        )
    if values.dtype.kind == "S":
        before = np.asarray(data, dtype=object).ravel()
        return any(bytes(item).endswith(b"\0") for item in before)
    return False


def _names_end_early(dtype):
    """Whether a field name has a zero byte, where HDF5 would end it."""
    if dtype.subdtype:
        dtype = dtype.base
    return any(
        "\0" in name or _names_end_early(dtype[name]) for name in dtype.names or ()
    )


def _has_hdf5_type(values):
    """Whether HDF5 can hold ``values`` without pickling."""
    if values is None or isinstance(values, (str, dict)):
        return False
    dtype = np.asarray(values).dtype
    if _names_end_early(dtype):
        return False
    try:
        h5py.h5t.py_create(dtype, logical=True)
    except TypeError:
        return False
    return True


# EOF
