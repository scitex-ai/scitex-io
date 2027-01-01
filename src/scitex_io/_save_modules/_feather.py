#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Save handler for Apache Arrow Feather v2 files (.feather)."""

import scitex_logging as slogging

logger = slogging.getLogger(__name__)


def _save_feather(obj, spath: str, **kwargs) -> None:
    """Save a DataFrame to Feather v2.

    Parameters
    ----------
    obj : pandas.DataFrame | dict | numpy.ndarray
        Object to save. Non-DataFrame inputs are coerced via `pd.DataFrame(obj)`.
    spath : str
        Output file path (must end in `.feather`).
    **kwargs
        Forwarded to `pandas.DataFrame.to_feather()`.

    Notes
    -----
    Requires `pyarrow` to be installed.
    """
    import pandas as pd

    from ._arrow import arrow_table

    if not isinstance(obj, pd.DataFrame):
        obj = pd.DataFrame(obj)
    # The old version 1 has no row names.
    index = False if kwargs.get("version") == 1 else None
    arrow_table(obj, logger.warning, index=index).to_feather(spath, **kwargs)


# EOF
