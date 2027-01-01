"""Chunked CSV loading through the public I/O API."""

import pytest

from scitex_io import load


@pytest.mark.parametrize("options", [{"chunksize": 2}, {"iterator": True}])
def test_csv_chunked_load_returns_readable_chunks(tmp_path, options):
    # Arrange
    path = tmp_path / "events.csv"
    path.write_text("value\n1\n2\n3\n", encoding="utf-8")
    # Act
    with load(path, **options) as reader:
        batches = [reader.get_chunk(2)["value"].tolist() for _ in range(2)]
    # Assert
    assert batches == [[1, 2], [3]]


def test_csv_chunked_load_keeps_blank_header_columns(tmp_path):
    # Arrange
    path = tmp_path / "events.csv"
    path.write_text(",value\n0,3\n1,4\n", encoding="utf-8")
    # Act
    with load(path, chunksize=1) as reader:
        first = next(reader).to_dict("list")
    # Assert
    assert first == {"Unnamed: 0": [0], "value": [3]}


@pytest.mark.parametrize(
    "options", [{"usecols": ["Unnamed: 0", "value"]}, {"header": 0, "names": ["Unnamed: 0", "value"]}]
)
def test_csv_keeps_a_column_the_caller_asked_for(tmp_path, options):
    # Arrange
    path = tmp_path / "events.csv"
    path.write_text(",value\n0,3\n1,4\n", encoding="utf-8")
    # Act
    table = load(path, **options)
    # Assert
    assert list(table.columns) == ["Unnamed: 0", "value"]
