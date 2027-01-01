#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Save handler for Apache Parquet files (.parquet)."""

import scitex_logging as slogging

logger = slogging.getLogger(__name__)


def _save_parquet(obj, spath: str, **kwargs) -> None:
    """Save a DataFrame (or DataFrame-coercible object) to Parquet.

    Parameters
    ----------
    obj : pandas.DataFrame | dict | numpy.ndarray
        Object to save. Non-DataFrame inputs are coerced via `pd.DataFrame(obj)`.
    spath : str
        Output file path (must end in `.parquet`).
    **kwargs
        Forwarded to `pandas.DataFrame.to_parquet()`.

    Notes
    -----
    Requires `pyarrow` or `fastparquet` to be installed.
    """
    import pandas as pd

    from ._arrow import arrow_table

    if not isinstance(obj, pd.DataFrame):
        obj = pd.DataFrame(obj)
    # With a schema of their own, callers choose columns and types themselves.
    if kwargs.get("engine") != "fastparquet" and kwargs.get("schema") is None:
        index = kwargs.get("index")
        unnamed = isinstance(obj.index, pd.RangeIndex) and not index
        if len(obj) and not obj.shape[1] and (unnamed or index is False):
            raise ValueError(
                f"The table has {len(obj)} rows but no columns, and Parquet would "
                "lose the rows. Save with index=True, or as .feather."
            )
        for name, dtype in obj.dtypes.items():
            if isinstance(dtype, pd.CategoricalDtype) and not (
                pd.api.types.is_string_dtype(dtype.categories.dtype)
            ):
                logger.warning(
                    f"Column {name!r} comes back from Parquet as plain values, without "
                    "its categories. A .feather file keeps them."
                )
        obj = arrow_table(obj, logger.warning, index=index)
    obj.to_parquet(spath, **kwargs)


# EOF
