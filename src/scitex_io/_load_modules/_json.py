#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# Time-stamp: "2024-11-14 07:55:40 (ywatanabe)"
# File: ./scitex_repo/src/scitex/io/_load_modules/_json.py

import json
from functools import partial
from math import isfinite
from typing import Any


def _parse_float(text, *, source=None):
    value = float(text)
    if not isfinite(value):
        message = "number is too large for a finite float"
    elif value == 0 and any(
        digit in "123456789" for digit in text.lower().partition("e")[0]
    ):
        message = "nonzero number is too small to distinguish from zero"
    else:
        return value
    raise ValueError(f"{source}: {message}" if source is not None else message)


def _load_json(lpath: str, **kwargs) -> Any:
    """Load JSON file.

    Extension validation is handled by load() function, not here.
    This allows loading files without extensions when ext='json' is specified.
    """
    with open(lpath, "r") as f:
        return json.load(f, parse_float=partial(_parse_float, source=lpath))


# EOF
