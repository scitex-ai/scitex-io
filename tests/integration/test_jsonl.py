"""JSON Lines files through save() and load()."""

import numpy as np
import pandas as pd
import pytest

from scitex_io import load, save


@pytest.mark.parametrize(
    ("text", "values"),
    [
        ('{"city":"東京"}\r\n[1,null]\r\nfalse', [{"city": "東京"}, [1, None], False]),
        ('{"a": 1}\n\n{"a": 2}\n\n', [{"a": 1}, {"a": 2}]),
        ("", []),
    ],
)
def test_jsonl_lines_are_read_in_their_order(tmp_path, text, values):
    # Arrange
    path = tmp_path / "events.jsonl"
    path.write_bytes(text.encode())
    # Act
    result = load(path)
    # Assert
    assert result == values


def test_a_broken_jsonl_line_is_named(tmp_path):
    # Arrange
    path = tmp_path / "events.jsonl"
    path.write_text("{}\noops\n", encoding="utf-8")
    # Act
    failure = pytest.raises(ValueError, match=r"events\.jsonl, line 2")
    # Assert
    with failure:
        load(path)


@pytest.mark.parametrize(
    ("value", "text"),
    [
        (iter([{"city": "東京\n中央"}, [1, None]]), '{"city": "東京\\n中央"}\n[1, null]\n'),
        ([{"n": np.int64(3), "x": np.arange(2)}], '{"n": 3, "x": [0, 1]}\n'),
        (pd.DataFrame({"a": [1, 2], "b": ["x", "y"]}), '{"a": 1, "b": "x"}\n{"a": 2, "b": "y"}\n'),
    ],
)
def test_each_value_is_saved_on_its_own_jsonl_line(tmp_path, value, text):
    # Arrange
    path = tmp_path / "events.jsonl"
    # Act
    save(value, path, verbose=False)
    # Assert
    assert path.read_bytes() == text.encode()


@pytest.mark.parametrize(
    "value",
    [
        [{"new": 2}, object()],
        [{1: "a", "1": "b"}],
        {"a": 1},
        "text",
        5,
        pd.DataFrame({"a": [1, 2]}, index=["x", "y"]),
    ],
)
def test_what_jsonl_cannot_hold_keeps_the_earlier_file(tmp_path, value):
    # Arrange
    path = save([{"earlier": 1}], tmp_path / "events.jsonl", verbose=False)
    told = ""
    # Act
    try:
        save(value, path, verbose=False)
    except (TypeError, ValueError) as error:
        told = str(error)
    files = [file.name for file in tmp_path.iterdir()]
    # Assert
    assert (bool(told), load(path), files) == (True, [{"earlier": 1}], ["events.jsonl"])
