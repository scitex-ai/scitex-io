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


def _put_back(aside: str, path: str) -> None:
    """Let the earlier file stand at ``path`` again; the block wrote nothing.

    Another thread may be writing there by now. A link never replaces its file.
    """
    logger.warning(f"Nothing was written to {path}; the earlier file stays.")
    try:
        os.link(aside, path)
    except FileExistsError:
        pass
    except OSError:  # no hard links on this disk
        shutil.copy2(aside, path)


@contextmanager
def old_file_kept(path: str, in_place: bool = False) -> Iterator[None]:
    """Give the earlier file ``path`` back if the block fails or writes nothing.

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
            elif os.path.isdir(path):  # the block has begun a folder there
                shutil.rmtree(path)
                os.replace(aside, path)
            else:
                os.replace(aside, path)
        raise
    if aside is not None:
        if not os.path.lexists(path):
            _put_back(aside, path)
        os.unlink(aside)


def _exchange(new: str, path: str, old: str) -> None:
    """Put ``new`` at ``path``; what stood there goes to ``old``."""
    if os.path.isfile(new) and not os.path.isdir(path):
        # One step, also when others are saving the same file at this moment.
        if os.path.isfile(path):
            shutil.copymode(path, new)
        os.replace(new, path)
        return
    if os.path.isdir(path) and os.path.isdir(new):
        shutil.copymode(path, new)
    if os.path.lexists(path):
        os.rename(path, old)
    os.rename(new, path)


@contextmanager
def old_files_kept(paths, *, discover=tuple) -> Iterator[None]:
    """Give the earlier files and folders ``paths`` back if the block fails.

    For a block that writes several files itself. They are copied first, into a
    folder ``.<random name>.old`` beside them; without room for that, the block
    does not begin. If the process is killed, that folder stays. On failure,
    remove new outputs at the named paths or returned by ``discover()``.
    """
    named = tuple(map(os.path.abspath, paths))
    outputs = dict.fromkeys((*named, *map(os.path.abspath, discover())))
    present = {path for path in outputs if os.path.lexists(path)}
    earlier = [path for path in outputs if os.path.exists(path)]
    dangling_targets = {os.path.realpath(path) for path in present.difference(earlier)}
    room = None
    if earlier:
        room = os.path.join(os.path.dirname(earlier[0]), f".{uuid.uuid4().hex}.old")
        os.mkdir(room, 0o700)
    remove = True
    try:
        for path in earlier:
            copy = os.path.join(room, os.path.basename(path))
            if os.path.isdir(path):
                shutil.copytree(path, copy, symlinks=True)
            else:
                shutil.copy2(path, copy)
        try:
            yield
        except BaseException:
            remove = False
            for path in earlier:
                _take_back(os.path.join(room, os.path.basename(path)), path)
            new = set(named).union(map(os.path.abspath, discover()), dangling_targets)
            for path in sorted(new - present):
                if os.path.isdir(path) and not os.path.islink(path):
                    shutil.rmtree(path)
                elif os.path.lexists(path):
                    os.unlink(path)
            remove = True
            raise
    finally:
        if room is not None and remove:
            shutil.rmtree(room, ignore_errors=True)
        elif room is not None:
            logger.error(f"Earlier files are in {room}")


def _take_back(copy: str, path: str) -> None:
    """Put ``copy`` in the place of ``path``. A link stays one: its target gets it.

    The target may be on another disk, and that one full: what failed goes first.
    """
    path = os.path.realpath(path)
    if os.path.isdir(path):
        shutil.rmtree(path)
    shutil.move(copy, path)


@contextmanager
def new_beside(path, follow_links: bool = True) -> Iterator[str]:
    """Give a free path for a new file or folder that is to replace ``path``.

    When the block ends well, what it wrote takes the place of ``path``; when it
    fails, ``path`` stays as it was. A link is followed: what it points to is
    replaced; without ``follow_links`` the link itself is replaced. The new one is built in a folder ``.<random name>`` beside
    ``path``, closed to other users. If the process is killed, that folder
    stays; killed between the two steps of replacing a folder, it holds the
    earlier one with ``.old`` after its name.

    If the folder of an existing file allows nothing new, the file is written
    in place at the end.
    """
    path = os.path.realpath(path) if follow_links else os.path.abspath(path)
    folder, name = os.path.split(path)
    in_place = os.path.isfile(path) and not os.access(folder, os.W_OK)
    if in_place:
        room = tempfile.mkdtemp()
    else:
        room = os.path.join(folder, f".{uuid.uuid4().hex}")
        os.mkdir(room, 0o700)
    new = os.path.join(room, name)
    old = f"{new}.old"
    done = False
    try:
        yield new
        if in_place:
            with old_file_kept(path, in_place=True):
                shutil.copyfile(new, path)
        else:
            _exchange(new, path, old)
        done = True
    finally:
        # The earlier one is removed only when the new one stands in its place.
        if not done and os.path.lexists(old) and not os.path.lexists(path):
            os.rename(old, path)
        if not done and os.path.lexists(old):
            logger.error(f"The earlier {path} is in {old}")
        else:
            shutil.rmtree(room, ignore_errors=True)
            if os.path.exists(room):
                logger.warning(
                    f"{room} could not be removed; it is not needed any more."
                )


# EOF
