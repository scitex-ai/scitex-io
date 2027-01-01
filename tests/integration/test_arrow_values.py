"""Values, names and rows of a table in .parquet and .feather files."""

import datetime

import numpy as np
import pandas as pd
import pytest

from scitex_io import load, save

pytest.importorskip("pyarrow")
pytestmark = pytest.mark.parametrize("ending", ["parquet", "feather"])
BIG = 2**53 + 1


def _column(*values):
    return pd.DataFrame({"a": pd.Series(values, dtype=object)})


@pytest.mark.parametrize("value", [BIG, -BIG, 2**64 - 1])
def test_a_large_integer_beside_a_missing_value_stays_exact(tmp_path, ending, value):
    # Arrange
    path = save(_column(value, None), tmp_path / f"t.{ending}", verbose=False)
    # Act
    result = load(path)["a"]
    # Assert
    assert (int(result[0]), bool(pd.isna(result[1]))) == (value, True)


def test_the_table_of_the_caller_stays_as_it_was(tmp_path, ending):
    # Arrange
    table = _column(BIG, None)
    # Act
    save(table, tmp_path / f"t.{ending}", verbose=False)
    # Assert
    assert table["a"].tolist() == [BIG, None]


@pytest.mark.parametrize(
    "table",
    [
        _column("x", b"y"),
        _column(["a", b"a"]),
        _column(datetime.date(2020, 1, 1), datetime.datetime(2020, 1, 1, 5)),
        _column(pd.Timestamp("2020-01-01 00:00:00.000000001"), None),
        _column([pd.Timestamp("2020-01-01 00:00:00.000000001")]),
        _column({"x": BIG}, {"y": 2}),
        _column([1, None], [BIG]),
        _column(np.ma.array([1, 2], mask=[False, True])),
        _column({"x": np.ma.array([1.5], mask=[True])}),
        _column([np.ma.array([1, 2], mask=[False, True])]),
        pd.DataFrame([[1, 2]], columns=[1, "1"]),
        pd.DataFrame([[1, 2]], columns=pd.MultiIndex.from_tuples([("a", 1), ("a", "1")])),
        pd.DataFrame([[1, 2]], columns=[True, False]),
        pd.DataFrame([[1, 2]], columns=pd.period_range("2020", periods=2, freq="M")),
        pd.DataFrame([[1, 2]], columns=pd.MultiIndex.from_tuples([("a", False), ("b", True)])),
        pd.DataFrame({"a": [1, 2]}, index=pd.array([BIG, None], dtype="Int64")),
        pd.DataFrame(
            {"a": [1, 2]},
            index=pd.MultiIndex.from_arrays([pd.array([BIG, None], dtype="Int64"), [1, 2]]),
        ),
        pd.DataFrame({"a": [1, 2]}, index=["x", b"y"]),
    ],
)
def test_what_would_change_keeps_the_earlier_file(tmp_path, ending, table):
    # Arrange
    path = save(pd.DataFrame({"earlier": [1]}), tmp_path / f"t.{ending}", verbose=False)
    told = ""
    # Act
    try:
        save(table, path, verbose=False)
    except ValueError as error:
        told = str(error)
    # Assert
    assert (bool(told), list(load(path))) == (True, ["earlier"])


@pytest.mark.parametrize(
    "table",
    [
        pd.DataFrame({"a": ["x", None, "y"]}),
        _column(True, None),
        _column((1, 2), (3, 4)),
        _column(["a"], ["b", None]),
        _column(np.arange(2), np.arange(3.0)),
        _column(np.ma.array([1, 2])),
        _column({"d": pd.Timestamp("2020-01-01")}, {"d": None}),
        _column(datetime.date(2020, 1, 1), None),
        pd.DataFrame([[1, 2]], columns=[1, 2]),
        pd.DataFrame([[1, 2]], columns=["a", None]),
        pd.DataFrame([[1, 2]], columns=pd.MultiIndex.from_tuples([("a", 1), ("b", 2)])),
        pd.DataFrame({"a": [1, 2]}, index=pd.Index([2.0**60, None])),
        pd.DataFrame({"a": [1, 2]}, index=["x", "y"]),
        pd.DataFrame(index=["x", "y"]),
        pd.DataFrame(),
    ],
)
def test_ordinary_tables_come_back_the_same(tmp_path, ending, table):
    # Arrange
    path = save(table, tmp_path / f"t.{ending}", verbose=False)
    # Act
    result = load(path)
    # Assert
    assert pd.testing.assert_frame_equal(result, table) is None


@pytest.mark.parametrize("names", [["a", 1], pd.CategoricalIndex(["a", "1"])])
def test_other_column_names_come_back_as_text(tmp_path, ending, names):
    # Arrange
    table = pd.DataFrame([[1, 2]], columns=names)
    path = save(table, tmp_path / f"t.{ending}", verbose=False)
    # Act
    result = list(load(path))
    # Assert
    assert result == ["a", "1"]


@pytest.mark.parametrize("options", [{}, {"index": True}])
def test_rows_without_columns_are_kept_or_refused(tmp_path, ending, options):
    # Arrange
    options = options if ending == "parquet" else {}
    path = tmp_path / f"t.{ending}"
    # Act
    try:
        rows = len(load(save(pd.DataFrame(index=range(3)), path, verbose=False, **options)))
    except ValueError as error:
        rows = "no columns" in str(error)
    # Assert
    assert rows == (3 if options or ending == "feather" else True)


def test_a_large_integer_that_float_holds_is_no_error(tmp_path, ending):
    # Arrange
    index = pd.array([2**53 + 2, None], dtype="Int64")
    path = save(pd.DataFrame({"a": [1, 2]}, index=index), tmp_path / f"t.{ending}", verbose=False)
    # Act
    result = load(path).index[0]
    # Assert
    assert int(result) == 2**53 + 2


def test_columns_left_out_by_a_schema_are_not_checked(tmp_path, ending):
    # Arrange
    import pyarrow

    options = {"schema": pyarrow.schema([("b", "int64")])} if ending == "parquet" else {}
    table = pd.DataFrame({"a": ["x", b"y" if options else "y"], "b": [1, 2]})
    path = save(table, tmp_path / f"t.{ending}", verbose=False, **options)
    # Act
    result = load(path)["b"].tolist()
    # Assert
    assert result == [1, 2]


def test_times_with_a_zone_are_no_error(tmp_path, ending):
    # Arrange
    time = pd.Timestamp("2020-01-01 09:00", tz="Asia/Tokyo")
    path = save(_column([time], None), tmp_path / f"t.{ending}", verbose=False)
    # Act
    result = load(path)["a"][0][0]
    # Assert
    assert pd.Timestamp(result) == pd.Timestamp("2020-01-01 00:00")


@pytest.mark.parametrize(
    ("numbers", "kept"),
    [
        ([1, 2, 2**53 + 1], True),
        ([0.5, float("nan"), 2.0**60], True),
        ([True, False], True),
        ([0.5, 2**53 + 1], False),
    ],
)
def test_lists_of_numbers_are_exact_or_refused(tmp_path, ending, numbers, kept):
    # Arrange
    table, path = pd.DataFrame({"a": [numbers, numbers[:1]]}), tmp_path / f"t.{ending}"
    # Act
    try:
        result = load(save(table, path, verbose=False))["a"][0].tolist()
    except ValueError:
        result = None
    # Assert
    assert repr(result) == (repr(numbers) if kept else "None")
