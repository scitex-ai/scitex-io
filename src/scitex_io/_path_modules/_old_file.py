#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# File: src/scitex_io/_path_modules/_old_file.py
"""Keep the earlier file until the new one is written."""

from __future__ import annotations

import os
import shutil
import uuid
from contextlib import contextmanager
from typing import Iterable, Iterator, List, Tuple


@contextmanager
def old_files_kept(move: Iterable[str] = (), copy: Iterable[str] = ()) -> Iterator[None]:
    """Put the earlier files back if the block fails, drop them if it succeeds.

    ``move``: files and links that must be out of the way while the block runs.
    ``copy``: files that the block goes on writing in place.
    Folders and missing paths are left alone. Until the block ends, an earlier
    file stands in the same folder as ``.<random name>.old``, so that it can be
    found again if the process is killed.
    """
    kept: List[Tuple[str, str]] = []
    try:
        for paths, keep in ((move, os.rename), (copy, shutil.copy2)):
            for path in paths:
                if os.path.islink(path) or os.path.isfile(path):
                    aside = os.path.join(
                        os.path.dirname(path), f".{uuid.uuid4().hex}.old"
                    )
                    kept.append((path, aside))
                    keep(path, aside)
        yield
    except BaseException:
        for path, aside in reversed(kept):
            if os.path.lexists(aside):
                os.replace(aside, path)
        raise
    for _, aside in kept:
        os.unlink(aside)


# EOF
