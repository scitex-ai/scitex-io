#!/usr/bin/env python3
"""Lists that a NumPy array would give back with other values."""

import numpy as np


def is_masked(data):
    """Whether a value is masked, also in one field of a structured array."""

    def any_masked(mask):
        if mask.dtype.names:
            return any(any_masked(mask[name]) for name in mask.dtype.names)
        return bool(mask.any())

    return any_masked(np.ma.getmask(data))


def refuse_masked(data, ending):
    """Raise if ``data``, or a list in it, hides values: the file would show them."""
    if isinstance(data, (list, tuple)):
        for item in data:
            refuse_masked(item, ending)
    elif isinstance(data, np.ma.MaskedArray) and is_masked(data):
        raise ValueError(
            f"A {ending} file cannot keep which values are masked. Save as .h5, .zarr "
            "or .pkl, or give the masked places a value first: array.filled(...)"
        )


def list_as_array(data):
    """The list ``data`` as an array, or None where its values would change."""
    try:
        values = np.asarray(data)
    except Exception:  # such as lists of different lengths
        return None
    return None if _changed(data, values) else values


def _changed(data, values):
    """Large integers beside a float are rounded, numbers beside text become text,
    and text and ``bytes`` lose zero bytes at their end."""
    kind = values.dtype.kind
    if kind in "biufc" and any(is_masked(item) for item in data if hasattr(item, "_mask")):
        return True  # a list of masked arrays
    if kind not in "fcSU" or (kind in "fc" and not (np.abs(values) >= 2**53).any()):
        return False
    before = np.asarray(data, dtype=object).ravel()
    if kind in "fc":
        return any(
            isinstance(item, (int, np.integer)) and int(item) != int(value)
            for item, value in zip(before, values.real.ravel())
            if np.isfinite(value)
        )
    expected, zero = (bytes, b"\0") if kind == "S" else (str, "\0")
    return any(not isinstance(item, expected) or item.endswith(zero) for item in before)


# EOF
