#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Shell + symbolic-link helpers for scitex-io save().

Extracted from ``_save.py`` (which had grown past the module line limit) so
that file stays a focused save orchestrator. ``sh`` is a small subprocess
wrapper, kept for callers; ``_symlink`` / ``_symlink_to`` create the
convenience links that ``save(..., symlink_from_cwd=...)`` / ``symlink_to=...``
request. ``_save`` re-imports all three, so existing references keep working.

No import cycle: this module imports only ``.._utils`` and ``scitex_logging``,
never ``.._save``.
"""

import os as _os
import subprocess
import uuid
from pathlib import Path

from scitex_logging import getLogger as _getLogger

from .._utils import clean

logger = _getLogger(__name__)


def sh(command, *args, **kwargs):
    """Run ``command`` (a list of argv tokens) and return success boolean.

    Bug fix: previously this used ``shell=True`` with a list, which on
    POSIX runs only ``command[0]`` and silently discards the rest —
    ``sh(["ln", "-sfr", src, dst])`` was effectively just ``sh -c ln``.
    Switch to ``shell=False`` so the argv list is passed as-is.
    """
    result = subprocess.run(command, capture_output=True, text=True)
    return result.returncode == 0


def _is_self_link(target, link_path):
    """True when a symlink at ``link_path`` -> ``target`` would point at itself.

    Compares the two paths lexically via ``abspath`` (NOT ``realpath`` /
    ``Path.resolve``): the link may already be a broken or self-looping
    symlink, and resolving it would follow that loop and raise. The
    reported corruption (neurovista, scitex 2.30.1) is exactly the case
    where the saved file IS the cwd-relative location, so ``target`` and
    ``link_path`` denote the same absolute path — that is what we refuse.
    """
    return _os.path.abspath(target) == _os.path.abspath(link_path)


def _link(target, link_path):
    """Make a relative link at ``link_path``; warn on failure, note it for provenance.

    The link is made under a hidden name and then takes the place of the earlier
    one in one step, so that nobody finds no link in between.

    A created link is recorded on the active save's write capture so the
    post-save hook payload carries the ``symlink -> target`` relation (the
    target realpath is what observers hash). A failed link is logged at
    WARNING rather than ignored.
    """
    from .._observers._capture import note_symlink

    folder, name = _os.path.split(_os.path.abspath(link_path))
    folder = _os.path.realpath(folder)
    new = _os.path.join(folder, f".{uuid.uuid4().hex}")
    try:
        _os.symlink(_os.path.relpath(_os.path.realpath(target), folder), new)
        try:
            _os.replace(new, _os.path.join(folder, name))
        except OSError:
            _os.unlink(new)
            raise
    except OSError as error:
        logger.warning(f"symlink creation failed: {link_path} -> {target} ({error})")
        return
    note_symlink(link_path)


def _is_in_the_way(link_path, target):
    """True, with a warning, if a file or folder stands where the link would go."""
    if _os.path.islink(link_path) or not _os.path.exists(link_path):
        return False
    logger.warning(
        f"No link made: {link_path} is not a link and stays as it is. "
        f"The new file is {target}."
    )
    return True


def _is_folder_for_links(path, target):
    """True for a folder, or a link to one, that is to hold the link.

    Where nothing stands yet, a slash at the end means a folder, and so does a name
    without an ending, such as ``./data``, for a file that has one. If ``target`` is a folder itself, such as a ``.zarr`` store, a folder with the
    same ending is an earlier save and not a place for links.
    """
    path = str(path)
    ending = _os.path.splitext(target)[1]
    if not _os.path.lexists(path):
        return path.endswith(_os.sep) or bool(
            ending and not _os.path.splitext(path)[1]
        )
    if not _os.path.isdir(path):
        return False
    earlier = _os.path.splitext(_os.path.realpath(path))[1]
    return not (_os.path.isdir(target) and ending == earlier)


def _link_beside(symlink_to, target, ending):
    """Where the link to a file beside ``target`` goes, such as its CSV file."""
    if _is_folder_for_links(symlink_to, target):
        return f"{symlink_to}{_os.sep}"
    return _os.path.splitext(symlink_to)[0] + ending


def _symlink(spath, spath_cwd, symlink_from_cwd, verbose, spath_final=None):
    """Create a symbolic link from the current working directory.

    Uses ``spath_final`` (the path normalised through ``clean()``) as
    the link source when supplied; falls back to the raw ``spath`` for
    backward compatibility with callers that don't yet pass it.

    scitex-io#55 / neurovista 2026-06-27: when the save target already
    resolves under the cwd (the common case for
    ``save(obj, "./output/.../x.png", symlink_from_cwd=True)``), the link
    source and the link path are the SAME file, and a relative link collapses
    the relative target to the file's own basename — an ``x.png -> x.png``
    self-loop that overwrites the real artefact and crashes any reader
    doing ``Path.resolve()``. We refuse such a link (before anything changes)
    so the saved file survives untouched.
    """
    if symlink_from_cwd and (spath != spath_cwd):
        target = spath_final if spath_final is not None else spath
        if _is_self_link(target, spath_cwd):
            logger.warning(
                f"_symlink: refusing self-pointing link at {spath_cwd} "
                f"(target resolves to the link itself); keeping the real "
                f"file (scitex-io#55 / neurovista 2026-06-27)."
            )
            return
        if _is_in_the_way(spath_cwd, target):
            return
        _os.makedirs(_os.path.dirname(spath_cwd), exist_ok=True)
        _link(target, spath_cwd)
        if verbose:
            logger.success(f"(Symlinked to: {spath_cwd})")


def _symlink_to(spath_final, symlink_to, verbose):
    """Create a symbolic link at the specified path pointing to the saved file.

    Same self-loop guard as ``_symlink``: if ``symlink_to`` denotes the
    very file that was just saved, refuse the link (before anything changes) so
    the real artefact is not replaced by an ``x -> x`` self-loop.

    An earlier link is replaced, never followed: what it points to is the
    result of an earlier save. A real file stays. In a folder the link gets the
    name of the saved file.
    """
    if symlink_to:
        if isinstance(symlink_to, Path):
            symlink_to = str(symlink_to)
        if _is_folder_for_links(symlink_to, spath_final):
            symlink_to = _os.path.join(symlink_to, _os.path.basename(spath_final))
        folder, name = _os.path.split(_os.path.abspath(symlink_to))
        symlink_to = _os.path.join(clean(folder), name)
        if _is_self_link(spath_final, symlink_to):
            logger.warning(
                f"_symlink_to: refusing self-pointing link at {symlink_to} "
                f"(target resolves to the link itself); keeping the real "
                f"file (scitex-io#55 / neurovista 2026-06-27)."
            )
            return
        if _is_in_the_way(symlink_to, spath_final):
            return
        _os.makedirs(_os.path.dirname(symlink_to), exist_ok=True)
        _link(spath_final, symlink_to)
        if verbose:
            logger.success(f"(Symlinked to: {symlink_to})")


__all__ = ["sh", "_link", "_symlink", "_symlink_to", "_is_self_link"]

# EOF
