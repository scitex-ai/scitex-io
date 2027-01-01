"""Keep predictions after a public CatBoost save and load."""

import numpy as np
import pytest

from scitex_io import load, save


@pytest.mark.parametrize(
    ("estimator", "target"),
    [
        ("CatBoostRegressor", [0.5, 1.7, 3.2, 4.9]),
        ("CatBoostClassifier", ["left", "right", "right", "left"]),
    ],
)
def test_catboost_predictions_survive_roundtrip(tmp_path, estimator, target):
    # Arrange
    catboost = pytest.importorskip("catboost")
    features = np.arange(8).reshape(4, 2)
    estimator_type = getattr(catboost, estimator)
    model = estimator_type(
        iterations=3, verbose=False, thread_count=1, allow_writing_files=False
    )
    model.fit(features, target)

    # Act
    actual = load(save(model, tmp_path / "model.cbm"))

    # Assert
    assert isinstance(actual, estimator_type) and np.array_equal(
        actual.predict(features, thread_count=1),
        model.predict(features, thread_count=1),
    )


def test_catboost_ranking_predictions_survive_roundtrip(tmp_path):
    # Arrange
    catboost = pytest.importorskip("catboost")
    features = np.arange(8).reshape(4, 2)
    model = catboost.CatBoostRanker(
        iterations=3, verbose=False, thread_count=1, allow_writing_files=False
    )
    model.fit(features, [0, 1, 0, 1], group_id=[0, 0, 1, 1])

    # Act
    actual = load(save(model, tmp_path / "ranking.cbm"))

    # Assert
    assert np.array_equal(
        actual.predict(features, thread_count=1),
        model.predict(features, thread_count=1),
    )
