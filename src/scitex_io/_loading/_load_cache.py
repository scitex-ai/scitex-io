#!/usr/bin/env python3
"""The former load cache: its functions still answer, but have no effect.

``load`` reads the file every time.
"""

import sys
import warnings
from typing import Any, Dict, Optional

_warned = False


def warn_no_cache() -> None:
    """Say once per process that there is no load cache any more."""
    global _warned
    if _warned:
        return
    _warned = True

    # Point at the line of the caller outside the scitex packages.
    level = 2
    frame = sys._getframe(1)
    while frame.f_back is not None and frame.f_globals.get("__name__", "").startswith(
        "scitex"
    ):
        frame = frame.f_back
        level += 1
    warnings.warn(
        "scitex_io.load reads the file every time; there is no load cache any "
        "more. The argument cache= and configure_cache, get_cache_info and "
        "clear_load_cache have no effect and will be removed.",
        DeprecationWarning,
        stacklevel=level,
    )


def clear_cache() -> None:
    """No effect: there is no load cache any more."""
    warn_no_cache()


def get_cache_info() -> Dict[str, Any]:
    """Return zeros in the former form: there is no load cache any more."""
    warn_no_cache()
    return {
        "stats": {"hits": 0, "misses": 0, "evictions": 0},
        "config": {"enabled": False, "max_size": 0, "verbose": False},
        "metadata_size": 0,
        "data_size": 0,
    }


def configure_cache(
    enabled: Optional[bool] = None,
    max_size: Optional[int] = None,
    verbose: Optional[bool] = None,
) -> None:
    """No effect: there is no load cache any more."""
    warn_no_cache()


# EOF
