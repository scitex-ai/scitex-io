"""Serialize final moves that can change several files in a directory."""

import os
from contextlib import contextmanager


@contextmanager
def publication_lock(folder):
    """Hold the directory's lock only for publication, including preflight."""
    if os.name == "nt":
        with _windows_directory_lock(folder):
            yield
        return

    import fcntl

    descriptor = os.open(folder, os.O_RDONLY | os.O_DIRECTORY)
    try:
        fcntl.flock(descriptor, fcntl.LOCK_EX)
        try:
            yield
        finally:
            # A fork can have inherited the descriptor in the meantime.
            fcntl.flock(descriptor, fcntl.LOCK_UN)
    finally:
        os.close(descriptor)


@contextmanager
def _windows_directory_lock(folder):
    # A named mutex coordinates processes without leaving a file in the output.
    import ctypes
    from ctypes import wintypes
    from hashlib import sha256

    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.CreateMutexW.argtypes = (wintypes.LPVOID, wintypes.BOOL, wintypes.LPCWSTR)
    kernel.CreateMutexW.restype = wintypes.HANDLE
    kernel.WaitForSingleObject.argtypes = (wintypes.HANDLE, wintypes.DWORD)
    kernel.WaitForSingleObject.restype = wintypes.DWORD
    kernel.ReleaseMutex.argtypes = (wintypes.HANDLE,)
    kernel.CloseHandle.argtypes = (wintypes.HANDLE,)

    identity = os.path.normcase(os.path.realpath(folder, strict=True))
    name = "Global\\scitex-io-publication-" + sha256(os.fsencode(identity)).hexdigest()
    handle = kernel.CreateMutexW(None, False, name)
    if not handle:
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        status = kernel.WaitForSingleObject(handle, 0xFFFFFFFF)
        if status not in (0, 0x80):  # WAIT_OBJECT_0 or WAIT_ABANDONED
            raise ctypes.WinError(ctypes.get_last_error())
        try:
            yield
        finally:
            kernel.ReleaseMutex(handle)
    finally:
        kernel.CloseHandle(handle)
