#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# Time-stamp: "2024-11-25 00:31:08 (ywatanabe)"
# File: ./scitex_repo/src/scitex/io/_glob.py

THIS_FILE = "/home/ywatanabe/proj/scitex_repo/src/scitex/io/_glob.py"

import re as _re
from glob import glob as _glob
from pathlib import Path
from typing import Union

from ._utils import parse as _parse

try:
    from natsort import natsorted as _natsorted
except ImportError:
    _natsorted = sorted


def find_files(pattern: str):
    """Files that match ``pattern``, in natural order; ``**`` goes into all folders."""
    return _natsorted(_glob(pattern, recursive="**" in pattern))


def _unquoted(pattern: str) -> str:
    """The text of a pattern written as a Python string, ``f"data/{id}.txt"``.

    Config files hold such patterns. Any other pattern is returned as it is.
    """
    quoted = _re.fullmatch(
        r"""\s*[rRfFuU]{0,2}("{3}|'{3}|"|')(.*)\1\s*""", pattern, _re.DOTALL
    )
    return quoted.group(2) if quoted else pattern


def glob(expression: Union[str, Path], parse=False, ensure_one=False):
    """Perform a glob operation with natural sorting and extended pattern support.

    This function extends the standard glob functionality by adding natural sorting
    and ``{name}`` placeholders. Any ``{...}`` matches like ``*``; ``{a,b}`` is
    not expanded to ``a`` or ``b``.

    Parameters
    ----------
    expression : str or Path
        The glob pattern. Supports standard glob and ``{name}`` placeholders,
        each name at most once per pattern when parsing.
    parse : bool, optional
        Whether to parse the matched paths. Default is False.
    ensure_one : bool, optional
        Ensure exactly one match is found. Default is False.

    Returns
    -------
    list or tuple
        If ``parse=False``: naturally sorted file paths.
        If ``parse=True``: tuple of ``(paths, parsed_results)``.

    Examples
    --------
    >>> glob('data/*.txt')
    ['data/file1.txt', 'data/file2.txt', 'data/file10.txt']

    >>> paths, parsed = glob('data/subj_{id}/run_{run}.txt', parse=True)
    >>> paths
    ['data/subj_001/run_01.txt', 'data/subj_001/run_02.txt']
    >>> parsed
    [{'id': 1, 'run': 1}, {'id': 1, 'run': 2}]

    >>> paths, parsed = glob('data/subj_{id}/run_{run}.txt', parse=True, ensure_one=True)
    AssertionError  # if more than one file matches
    """
    # Convert Path objects to strings for consistency
    if isinstance(expression, Path):
        expression = str(expression)

    expression = _unquoted(expression)
    found_paths = find_files(_re.sub(r"{[^}]*}", "*", expression))

    if ensure_one:
        assert len(found_paths) == 1

    if parse:
        parsed = [_parse(found_path, expression) for found_path in found_paths]
        return found_paths, parsed

    else:
        return found_paths


def parse_glob(expression: Union[str, Path], ensure_one=False):
    """Convenience function for glob with parsing enabled.

    Parameters
    ----------
    expression : str or Path
        The glob pattern.
    ensure_one : bool, optional
        Ensure exactly one match is found. Default is False.

    Returns
    -------
    tuple
        Matched paths and parsed results.

    Examples
    --------
    >>> paths, parsed = pglob('data/subj_{id}/run_{run}.txt')
    >>> paths
    ['data/subj_001/run_01.txt', 'data/subj_001/run_02.txt']
    >>> parsed
    [{'id': 1, 'run': 1}, {'id': 1, 'run': 2}]

    >>> paths, parsed = pglob('data/subj_{id}/run_{run}.txt', ensure_one=True)
    AssertionError  # if more than one file matches
    """
    return glob(expression, parse=True, ensure_one=ensure_one)


# EOF
