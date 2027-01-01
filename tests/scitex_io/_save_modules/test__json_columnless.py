"""Check the row representation of columnless frames in JSON."""

import pandas as pd
import pytest

from scitex_io import load, save


@pytest.mark.parametrize(
    "frame, expected",
    [
        (pd.DataFrame(index=range(3)), {"index": [0, 1, 2]}),
        (pd.DataFrame(), {}),
        (pd.DataFrame({"value": [4, 7]}), {"value": [4, 7]}),
        (pd.DataFrame(index=pd.Index(["a", "b"], name="row")), {"row": ["a", "b"]}),
        (
            pd.DataFrame(index=pd.MultiIndex.from_tuples([("a", 1), ("b", 2)])),
            {"level_0": ["a", "b"], "level_1": [1, 2]},
        ),
    ],
    ids=["plain-rows", "empty", "data", "named-rows", "multi-index"],
)
def test_nested_dataframe_row_representation(tmp_path, frame, expected):
    # Arrange
    path = tmp_path / "frame.json"
    # Act
    restored = load(save({"frame": frame}, path))
    # Assert
    assert restored == {"frame": expected}
