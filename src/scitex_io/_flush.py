#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# Time-stamp: "2024-11-02 03:23:44 (ywatanabe)"
# File: ./scitex_repo/src/scitex/io/_flush.py

import sys
import warnings


def flush(sys=sys, *, sync_fn=None):
    """Flush this process's stdout and stderr.

    Nothing is forced to disk. ``os.sync()`` used to run here: it writes back
    the unwritten data of the whole machine and waits for it, which held up
    callers for minutes on a busy host. For one file that must be on disk,
    call :func:`os.fsync` on it.

    ``sync_fn`` is called after the streams are flushed, if one is given.
    """
    if sys is None:
        warnings.warn("flush needs sys. Skipping.")
        return
    sys.stdout.flush()
    sys.stderr.flush()
    if sync_fn is not None:
        sync_fn()


# EOF
