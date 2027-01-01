#!/usr/bin/env python3
"""Load CatBoost models with their prediction interface."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from catboost import CatBoost


def _load_catboost(lpath: str, **kwargs) -> CatBoost:
    """Load a .cbm model, forwarding options to CatBoost.load_model."""
    try:
        from catboost import CatBoost, CatBoostError, to_classifier, to_regressor
    except ImportError as error:
        raise ImportError(
            "CatBoost is not installed. Please install with: pip install catboost"
        ) from error

    if Path(lpath).suffix.lower() != ".cbm":
        raise ValueError("File must have .cbm extension")

    model = CatBoost().load_model(lpath, **kwargs)
    # A classifier instance can load a regressor file, but its default
    # prediction looks up class labels that the file does not contain.
    if len(model.classes_):
        return to_classifier(model)
    try:
        return to_regressor(model)
    except CatBoostError:
        # Ranking and other objectives can still use the base predictor.
        return model
