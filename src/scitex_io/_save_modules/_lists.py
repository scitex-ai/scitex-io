#!/usr/bin/env python3
"""Lists that a NumPy array would give back with other values."""

import numpy as np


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
    if kind not in "fSU" or (kind == "f" and not (np.abs(values) >= 2**53).any()):
        return False
    before = np.asarray(data, dtype=object).ravel()
    if kind == "f":
        return any(
            isinstance(item, (int, np.integer)) and int(item) != int(value)
            for item, value in zip(before, values.ravel())
            if np.isfinite(value)
        )
    expected, zero = (bytes, b"\0") if kind == "S" else (str, "\0")
    return any(not isinstance(item, expected) or item.endswith(zero) for item in before)


# EOF
