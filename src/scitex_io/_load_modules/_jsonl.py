#!/usr/bin/env python3
"""JSON Lines: one JSON value a line."""

import json
from functools import partial

from ._json import _parse_float


def _load_jsonl(lpath, **kwargs):
    """Return the values of all lines as a list; empty lines are left out."""
    values = []
    parse_float = partial(_parse_float, source=lpath)
    with open(lpath, encoding="utf-8-sig") as file:
        for number, line in enumerate(file, start=1):
            if not line.strip():
                continue
            try:
                values.append(json.loads(line, parse_float=parse_float))
            except json.JSONDecodeError as error:
                raise ValueError(f"{lpath}, line {number}: {error}") from error
    return values


# EOF
