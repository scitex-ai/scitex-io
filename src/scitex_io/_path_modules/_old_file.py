#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# File: src/scitex_io/_path_modules/_old_file.py
"""Keep the earlier file until the new one is written."""

from __future__ import annotations

import filecmp
import os
import shutil
import tempfile
import uuid
from contextlib import contextmanager
from typing import Iterator, Optional

from scitex_logging import getLogger as _getLogger

logger = _getLogger(__name__)


def _copy(path: str, aside: str) -> Optional[str]:
    """Copy ``path`` to ``aside``; a copy that breaks off is removed."""
    try:
        shutil.copy2(path, aside)
    except BaseException as error:
        if os.path.lexists(aside):
            os.unlink(aside)
        if isinstance(error, FileNotFoundError):
            return None  # another process has just moved it
        raise
    return aside


def _copy_to_temporary_folder(path: str) -> Optional[str]:
    handle, aside = tempfile.mkstemp(suffix=".old")
    os.close(handle)
    return _copy(path, aside)


def _write_back(aside: str, path: str) -> None:
    """Put the old content into ``path``, whose folder allows no new files."""
    try:
        if not filecmp.cmp(aside, path, shallow=False):
            shutil.copyfile(aside, path)
    except BaseException:
        logger.error(f"The earlier content of {path} is in {aside}")
        raise
    os.unlink(aside)


@contextmanager
def old_file_kept(path: str, in_place: bool = False) -> Iterator[None]:
    """Give the earlier file ``path`` back if the block fails.

    The block finds no file at ``path``; with ``in_place`` it finds the earlier
    one and may write into it. Until the block ends, the earlier file stands in
    the same folder as ``.<random name>.old``, so that it can be found again if
    the process is killed. If the folder allows no new files, the block writes
    in place and the copy stands in the system's temporary folder.
    """
    if not os.path.isfile(path):
        yield
        return
    beside = os.path.join(os.path.dirname(path), f".{uuid.uuid4().hex}.old")
    aside = None
    elsewhere = False
    try:
        try:
            if in_place:
                aside = _copy(path, beside)
            else:
                aside = beside
                os.rename(path, beside)
        except FileNotFoundError:
            aside = None  # another process has just moved it
        except PermissionError:
            aside = None
            aside = _copy_to_temporary_folder(path)
            elsewhere = True
        yield
    except BaseException:
        if aside is not None and os.path.exists(aside):
            if elsewhere:
                _write_back(aside, path)
            else:
                os.replace(aside, path)
        raise
    if aside is not None:
        os.unlink(aside)



def _remove(path: str) -> None:
    if os.path.isdir(path) and not os.path.islink(path):
        shutil.rmtree(path)
    elif os.path.lexists(path):
        os.unlink(path)


@contextmanager
def new_beside(path) -> Iterator[str]:
    """Give a free name in the folder of ``path`` for a new file or folder.

    When the block ends well, what stands under that name takes the place of
    ``path``. When it fails, it is removed, and ``path`` stays as it was.
    """
    path = os.path.abspath(path)
    name = uuid.uuid4().hex
    folder, suffix = os.path.dirname(path), os.path.splitext(path)[1]
    new = os.path.join(folder, f".{name}{suffix}")
    old = os.path.join(folder, f".{name}.old")
    try:
        yield new
        if os.path.isdir(path) and not os.path.islink(path):
            os.rename(path, old)
        os.replace(new, path)
    except BaseException:
        if os.path.lexists(old) and not os.path.lexists(path):
            os.rename(old, path)
        _remove(new)
        raise
    _remove(old)


# EOF
