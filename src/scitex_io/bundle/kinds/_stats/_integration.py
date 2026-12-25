#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Statistical results as a bundle: the functions of scitex-stats, by their old names here.

scitex-stats owns the tests and the format of their results, so it also owns the
conversion (``scitex_stats.save_stats``, ``load_stats``, ``test_result_to_stats``).
This module holds no conversion of its own. scitex-stats is optional: importing
this module always works, and a call without it raises ``ImportError``.
"""

from __future__ import annotations

from scitex_dev import try_import_optional

from . import Stats

__all__ = [
    "Stats",
    "BUNDLE_AVAILABLE",
    "test_result_to_stats",
    "save_stats",
    "load_stats",
]

# scitex-io is always installed when this file imports; the flag remains for
# callers that ask for it.
BUNDLE_AVAILABLE = True


def _scitex_stats():
    """Return the module of scitex-stats that converts, or raise ``ImportError``.

    Imported at the call: that module imports ``scitex_io.bundle`` itself.
    Versions before 1.6.0 are refused, because they store p = 1.0 and statistic 0
    for a result they cannot read. They are known by their ``StatResult``, which
    has no place for a corrected p-value.
    """
    schema = try_import_optional(
        "scitex_stats._dataclasses", extra="stats", pkg="scitex-io"
    )
    fields = schema.StatResult.__dataclass_fields__ if schema else {}
    if "pvalue_adjusted" not in fields:
        raise ImportError(
            "Bundles of statistical results need scitex-stats 1.6.0 or later. "
            "Install it with `pip install 'scitex-io[stats]'`."
        )
    from scitex_stats import _bundle_io

    return _bundle_io


def test_result_to_stats(result: dict):
    """Convert the result of one test to ``Stats``.

    Parameters
    ----------
    result : dict
        A result of scitex-stats as it is, or a dict with ``name``, ``method``,
        ``statistic``, ``p_value``, ``effect_size``, ``ci95``, or the nested form
        ``{"method": {...}, "results": {...}}``.

    Returns
    -------
    Stats
        What the result does not say stays ``None``.
    """
    return _scitex_stats().test_result_to_stats(result)


def save_stats(comparisons, path, metadata=None, as_zip=False):
    """Save statistical results as a bundle.

    Parameters
    ----------
    comparisons : list of dict or Stats
        The results, each as in :func:`test_result_to_stats`.
    path : str or Path
        Output path.
    metadata : dict, optional
        Not used.
    as_zip : bool, optional
        If True, save as one ZIP file.

    Returns
    -------
    Path
        Path to the saved bundle.
    """
    return _scitex_stats().save_stats(
        comparisons, path, metadata=metadata, as_zip=as_zip
    )


def load_stats(path):
    """Load a bundle of statistical results.

    Parameters
    ----------
    path : str or Path
        Path to the bundle.

    Returns
    -------
    dict
        ``comparisons`` (name, p-value, corrected p-value, verdict, effect size
        of each result) and ``metadata``. What was not stored is ``None``. The
        statistic is in ``Bundle(path).stats``.

    Warns
    -----
    UserWarning
        When a result looks like the made-up numbers of older versions.
    """
    return _scitex_stats().load_stats(path)


# EOF
