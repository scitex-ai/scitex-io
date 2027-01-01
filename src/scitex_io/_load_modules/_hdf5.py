#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# Timestamp: "2025-07-12 07:04:14 (ywatanabe)"
# ----------------------------------------
import os

__FILE__ = __file__
__DIR__ = os.path.dirname(__FILE__)
# ----------------------------------------

import time

try:
    import h5py
except ImportError:  # optional: pip install scitex-io[all]
    h5py = None
import numpy as np

from .._save_modules._hdf5 import _BINARY_ATTR, SWMRFile


def _load_hdf5(lpath, key=None, swmr=True, max_retries=10, **kwargs):
    """Load HDF5 file with SWMR support."""
    for attempt in range(max_retries):
        try:
            with SWMRFile(lpath, "r", swmr=swmr) as h5_file:
                if key:
                    # HDF5 would look for the part before a zero byte.
                    if "\0" in str(key) or key not in h5_file:
                        return None
                    target = h5_file[key]
                else:
                    target = h5_file

                # Load data recursively
                return _load_h5_object(target)

        except (OSError, IOError) as e:
            if attempt < max_retries - 1:
                time.sleep(0.1 * (2**attempt))
            else:
                raise

    return None


def _load_h5_object(h5_obj):
    """Recursively load HDF5 object."""
    if isinstance(h5_obj, h5py.Group):
        result = {}
        # Load datasets
        for key in h5_obj.keys():
            result[key] = _load_h5_object(h5_obj[key])
        # Load attributes
        for key in h5_obj.attrs.keys():
            result[f"_attr_{key}"] = h5_obj.attrs[key]
        return result

    elif isinstance(h5_obj, h5py.Dataset):
        data = h5_obj[()]
        if h5_obj.ndim == 1 and h5_obj.dtype == np.dtype("uint8"):
            binary = h5_obj.attrs.get(_BINARY_ATTR)
            if isinstance(binary, (bool, np.bool_)) and binary:
                return data.tobytes()

        # Handle different data types
        if isinstance(data, bytes):
            return data.decode("utf-8")
        elif isinstance(data, np.void) and data.dtype.names is None:
            # save() stores what HDF5 has no type for as a pickle in such a value.
            # Opaque values of other programs, or an np.void, are given as they are.
            content = data.tobytes()
            if content[:1] != b"\x80" or content[-1:] != b".":
                return data
            import pickle

            return pickle.loads(content)
        else:
            return data
    else:
        return h5_obj


# EOF
