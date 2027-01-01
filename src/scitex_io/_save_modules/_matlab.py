#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# Timestamp: "2025-05-16 12:28:15 (ywatanabe)"
# File: /data/gpfs/projects/punim2354/ywatanabe/scitex_repo/src/scitex/io/_save_modules/_matlab.py

from collections.abc import Mapping

import numpy as np

try:
    import scipy.io
except ImportError:  # optional: pip install scitex-io[all]
    scipy = None

_MATLAB_READ_METADATA = {"__header__", "__version__", "__globals__"}


def _matlab_payload(obj):
    """Remove the metadata entries that loadmat adds to v5 workspaces."""
    if isinstance(obj, Mapping) and _MATLAB_READ_METADATA.issubset(obj):
        return {
            key: value for key, value in obj.items() if key not in _MATLAB_READ_METADATA
        }
    return obj


def _validate_matlab_fields(value, *, nested=False):
    """Reject mapping names that SciPy would omit from a MAT file."""
    if not nested:
        value = _matlab_payload(value)
    if isinstance(value, Mapping):
        invalid_prefixes = "_0123456789" if nested else "_"
        for name, item in value.items():
            workspace = not nested and name == "__function_workspace__"
            if (
                not isinstance(name, str)
                or not name
                or (name[0] in invalid_prefixes and not workspace)
                or (nested and ("\x00" in name or not name.isascii()))
            ):
                raise ValueError(f"Invalid MATLAB field name: {name!r}")
            _validate_matlab_fields(item, nested=True)
    elif isinstance(value, (list, tuple)):
        for item in value:
            _validate_matlab_fields(item, nested=True)
    elif isinstance(value, (np.ndarray, np.void)) and value.dtype.hasobject:
        if value.dtype.names:
            for name in value.dtype.names:
                _validate_matlab_fields(value[name], nested=True)
        else:
            for item in value.flat:
                _validate_matlab_fields(item, nested=True)


def _save_matlab(obj, spath):
    """
    Save a Python dictionary to a MATLAB .mat file.

    Parameters
    ----------
    obj : dict
        Dictionary of arrays to save in MATLAB format.
    spath : str
        Path where the MATLAB file will be saved.

    Returns
    -------
    None
    """
    _validate_matlab_fields(obj)
    scipy.io.savemat(spath, _matlab_payload(obj))
