#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# Timestamp: "2025-04-10 08:07:03 (ywatanabe)"
# ----------------------------------------
import os
import warnings
from threading import Lock

__FILE__ = __file__
__DIR__ = os.path.dirname(__FILE__)
# ----------------------------------------

from typing import Any

_MATLAB_DTYPE_WARNING_LOCK = Lock()


def _reset_matlab_dtype_warning_lock() -> None:
    global _MATLAB_DTYPE_WARNING_LOCK
    _MATLAB_DTYPE_WARNING_LOCK = Lock()


if hasattr(os, "register_at_fork"):
    # A child cannot release a lock held at fork by a thread in the parent.
    os.register_at_fork(after_in_child=_reset_matlab_dtype_warning_lock)


def _load_matlab(lpath: str, **kwargs) -> Any:
    """Load MATLAB file."""
    if not lpath.lower().endswith(".mat"):
        raise ValueError("File must have .mat extension")

    try:
        from numpy.exceptions import ComplexWarning
    except ImportError:
        from numpy import ComplexWarning

    # SciPy supports MAT files before the HDF5-based v7.3 format.
    try:
        from scipy.io import loadmat

        if not (kwargs.get("mat_dtype") or kwargs.get("matlab_compatible")):
            return loadmat(lpath, **kwargs)

        # Serialize guarded reads on Python versions with process-wide warning filters.
        with _MATLAB_DTYPE_WARNING_LOCK, warnings.catch_warnings():
            warnings.simplefilter("error", ComplexWarning)
            return loadmat(lpath, **kwargs)
    except ComplexWarning as error:
        raise ValueError(
            "MATLAB load would discard imaginary values. Use the default load options "
            "to preserve complex data."
        ) from error
    except Exception as e1:
        # If SciPy cannot read the file, try pymatreader.
        try:
            from pymatreader import read_mat

            return read_mat(lpath, **kwargs)
        except Exception as e2:
            # Both methods failed
            raise ValueError(f"Error loading file {lpath}: {str(e1)}\nAnd: {str(e2)}")


# EOF
