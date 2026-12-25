"""Tests for scitex_io._loading._reading_changes: what 0.12.0 reads differently.

The expected old values were read with the real code of 0.11.1.
"""

import json

import numpy as np
import pandas as pd
import pytest

from scitex_io import list_reading_changes, load
from scitex_io._loading._reading_changes import (
    OLD_MISSING_WORDS,
    STILL_MISSING,
    TEXT_EXTS,
    _is_shortened,
)


def write(path, content):
    """Write text or bytes to ``path`` and return it."""
    if isinstance(content, str):
        content = content.encode("utf-8")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(content)
    return path


def changes_of(path):
    """(line, place, message) of every change in ``path``."""
    changes = list_reading_changes(path)["changes"]
    return [(c["line"], c["place"], c["message"]) for c in changes]


# ---------- YAML ----------


@pytest.mark.parametrize(
    "scalar, old, new",
    [
        ("no", "false", "text 'no'"),
        ("On", "true", "text 'On'"),
        ("1e-05", "text '1e-05'", "number 1e-05"),
        ("1e5", "text '1e5'", "number 100000.0"),
        ("12:30", "number 750", "text '12:30'"),
        ("010", "number 8", "number 10"),
        ("09", "text '09'", "number 9"),
        ("0o10", "text '0o10'", "number 8"),
    ],
)
def test_yaml_value_is_listed_with_old_and_new_reading(tmp_path, scalar, old, new):
    # Arrange
    path = write(tmp_path / "a.yaml", f"x: 1\nm:\n  k: {scalar}\n")
    # Act
    changes = changes_of(path)
    # Assert
    assert changes == [(3, "key m.k", f"was {old}, is {new}")]


def test_yaml_key_that_was_a_boolean_is_listed(tmp_path):
    # Arrange
    path = write(tmp_path / "a.yml", "on: 1\n")
    # Act
    changes = changes_of(path)
    # Assert
    assert changes == [(1, "key on", "the key itself was true, is text 'on'")]


def test_yaml_list_item_is_listed_with_its_position(tmp_path):
    # Arrange
    path = write(tmp_path / "a.yaml", "g:\n  - a\n  - no\n")
    # Act
    changes = changes_of(path)
    # Assert
    assert changes == [(3, "key g[1]", "was false, is text 'no'")]


@pytest.mark.parametrize(
    "text, message",
    [
        ("a: 1\na: 2\n", "the last one was taken, now load stops with an error"),
        ("yes: 1\non: 2\n", "the last one was taken, now both are read"),
        ("010: 1\n10: 2\n", "both were read, now load stops with an error"),
    ],
)
def test_yaml_repeated_key_is_listed_with_both_lines(tmp_path, text, message):
    # Arrange
    path = write(tmp_path / "a.yaml", text)
    # Act
    changes = [c for c in changes_of(path) if "same key" in c[2]]
    # Assert
    assert [(c[0], c[2]) for c in changes] == [
        (2, f"is the same key as on line 1; {message}")
    ]


@pytest.mark.parametrize(
    "text",
    [
        "a: 'no'\nb: \"12:30\"\nc: true\nd: 1.0e-05\ne: 2020-01-01\nf: ~\ng: y\n",
        "a: |\n  no\n  12:30\n",
        "%YAML 1.1\n---\na: no\n",
        "a: &x [1, *x]\n",
        "",
        "# nothing\n",
    ],
)
def test_yaml_that_is_read_the_same_is_not_listed(tmp_path, text):
    # Arrange
    path = write(tmp_path / "a.yaml", text)
    # Act
    changes = changes_of(path)
    # Assert
    assert changes == []


def test_yaml_that_nobody_can_read_is_named_as_not_checked(tmp_path):
    # Arrange
    path = write(tmp_path / "a.yaml", "a: !include b.yaml\n")
    # Act
    not_checked = list_reading_changes(path)["not_checked"]
    # Assert
    assert [n["file"] for n in not_checked] == [str(path)]


# ---------- CSV, TSV, Excel ----------


def test_old_missing_words_are_those_of_pandas():
    # Arrange
    parsers = pytest.importorskip("pandas._libs.parsers")
    # Act
    words = set(OLD_MISSING_WORDS) | set(STILL_MISSING)
    # Assert
    assert words == parsers.STR_NA_VALUES


@pytest.mark.parametrize("name, sep", [("a.csv", ","), ("a.tsv", "\t")])
def test_word_in_table_is_listed_with_first_line_and_count(tmp_path, name, sep):
    # Arrange
    rows = [["id", "group"], ["1", "drug"], ["2", "None"], ["3", "None"]]
    path = write(tmp_path / name, "\n".join(sep.join(r) for r in rows))
    # Act
    changes = changes_of(path)
    # Assert
    assert changes == [
        (3, "column 'group'", "was a missing value, is text 'None' (2 cells)")
    ]


def test_word_after_cell_with_line_break_has_the_line_of_the_file(tmp_path):
    # Arrange
    path = write(tmp_path / "a.csv", 'a,b\n"x\ny",1\n\nNA,2\n')
    # Act
    lines = [line for line, _, _ in changes_of(path)]
    # Assert
    assert lines == [5]


def test_word_in_column_of_numbers_says_that_the_numbers_are_gone(tmp_path):
    # Arrange
    path = write(tmp_path / "a.csv", "a,b\n1.5,x\nNA,y\n")
    # Act
    message = changes_of(path)[0][2]
    # Assert
    assert message.endswith("; it is no longer a column of numbers")


def test_word_beyond_the_first_chunk_is_found(tmp_path):
    # Arrange
    cells = ["x"] * 100_010
    cells[100_005] = "null"
    path = write(tmp_path / "a.csv", "a,b\n" + "".join(f"{c},1\n" for c in cells))
    # Act
    lines = [line for line, _, _ in changes_of(path)]
    # Assert
    assert lines == [100_007]


def test_word_in_row_names_is_listed(tmp_path):
    # Arrange
    path = write(tmp_path / "a.csv", "a,b\nNA,1,2\nx,3,4\n")
    # Act
    places = [place for _, place, _ in changes_of(path)]
    # Assert
    assert places == ["row names"]


def test_word_after_row_names_that_count_the_rows_has_its_line(tmp_path):
    # Arrange
    path = write(tmp_path / "a.csv", "a,b\n0,x,1\n1,NA,2\n")
    # Act
    changes = [(line, place) for line, place, _ in changes_of(path)]
    # Assert
    assert changes == [(3, "column 'a'")]


def test_columns_that_were_left_out_are_listed(tmp_path):
    # Arrange
    path = write(tmp_path / "a.csv", "a,,Unnamed x\n1,2,\n")
    # Act
    changes = changes_of(path)
    # Assert
    assert changes == [
        (1, "column 'Unnamed: 1'", "was left out, is read (column 2 of the file)"),
        (
            1,
            "column 'Unnamed x'",
            "was left out, is read (column 3 of the file, it is empty)",
        ),
    ]


@pytest.mark.parametrize(
    "name, text",
    [
        ("a.csv", ",a\n0,x\n1,y\n"),  # the index that to_csv writes
        ("a.csv", "a,b\n,NaN\nnan, NA\n"),
        ("a.tsv", "a\t\n1\t2\n"),  # only .csv lost columns
        ("a.csv", "a\n[1 ... 10]\n"),
        ("a.csv", ",a\n"),
        ("a.csv", ""),
    ],
)
def test_table_that_is_read_the_same_is_not_listed(tmp_path, name, text):
    # Arrange
    path = write(tmp_path / name, text)
    # Act
    changes = changes_of(path)
    # Assert
    assert changes == []


def test_first_column_that_does_not_count_the_rows_is_listed(tmp_path):
    # Arrange
    path = write(tmp_path / "a.csv", ",a\n0,x\n2,y\n")
    # Act
    places = [place for _, place, _ in changes_of(path)]
    # Assert
    assert places == ["column 'Unnamed: 0'"]


def test_word_in_excel_is_listed(tmp_path):
    # Arrange
    pytest.importorskip("openpyxl")
    path = tmp_path / "a.xlsx"
    pd.DataFrame({"id": [1, 2], "g": ["x", "N/A"]}).to_excel(path, index=False)
    # Act
    changes = changes_of(path)
    # Assert
    assert changes == [
        (3, "column 'g'", "was a missing value, is text 'N/A' (1 cell)")
    ]


def test_table_in_another_encoding_is_named_as_not_checked(tmp_path):
    # Arrange
    path = write(tmp_path / "a.csv", "名,値\n日本,1\n".encode("cp932"))
    # Act
    not_checked = list_reading_changes(path)["not_checked"]
    # Assert
    assert len(not_checked) == 1


# ---------- arrays that were written with "..." ----------


def test_shortened_array_is_listed_as_lost(tmp_path):
    # Arrange
    path = tmp_path / "a.csv"
    pd.DataFrame({"v": [np.arange(2000.0)]}).to_csv(path, index=False)
    # Act
    changes = list_reading_changes(path)["changes"]
    # Assert
    assert [(c["kind"], c["line"], c["place"]) for c in changes] == [
        ("shortened array", 2, "column 'v'")
    ]


@pytest.mark.parametrize(
    "value",
    [
        np.arange(3000),
        np.zeros((200, 50)),
        np.arange(2000) * 1j,
        np.arange(2000) > 5,
        np.array(["a b"] * 2000),
        [np.arange(2000.0)],
        pd.Series(np.arange(2000.0), name="q"),
    ],
)
def test_text_of_long_array_is_recognized(value):
    # Arrange
    text = str(value)
    # Act
    found = _is_shortened(text)
    # Assert
    assert found


@pytest.mark.parametrize(
    "text",
    [
        str(np.arange(1000)),
        str(pd.Series(range(10))),
        "[...]",
        "[1 ... 10]",
        "[1, 2, 3, ..., 8, 9, 10]",
        "[he said a b c ... and then d e f]",
        "wait ... [1]",
    ],
)
def test_other_text_with_dots_is_not_taken_for_an_array(text):
    # Arrange
    # Act
    found = _is_shortened(text)
    # Assert
    assert not found


# ---------- text files ----------


@pytest.mark.parametrize(
    "encoding, name", [("cp932", "Shift-JIS"), ("euc_jp", "EUC-JP")]
)
def test_japanese_text_file_is_listed_with_its_encoding(tmp_path, encoding, name):
    # Arrange
    path = write(tmp_path / "a.txt", "plain\n平均値\n".encode(encoding))
    # Act
    new = [(c["line"], c["new"]) for c in list_reading_changes(path)["changes"]]
    # Assert
    assert new == [(2, f"{name} '平均値'")]


@pytest.mark.parametrize(
    "content", ["平均値".encode("utf-8"), "Müller über café".encode("latin1")]
)
def test_text_file_that_is_read_the_same_is_not_listed(tmp_path, content):
    # Arrange
    path = write(tmp_path / "a.txt", content)
    # Act
    changes = changes_of(path)
    # Assert
    assert changes == []


def test_text_extensions_are_those_that_load_reads_as_text():
    # Arrange
    from scitex_io import get_loader

    # Act
    others = [e for e in TEXT_EXTS if get_loader(e).__name__ != "_load_txt"]
    # Assert
    assert others == []


# ---------- walking a folder ----------


def files_listed(result):
    return [c["file"] for c in result["changes"]]


def test_folder_is_walked_without_environments_and_repositories(tmp_path):
    # Arrange
    kept = write(tmp_path / "sub" / "a.yaml", "a: no\n")
    write(tmp_path / ".git" / "a.yaml", "a: no\n")
    write(tmp_path / "myenv" / "pyvenv.cfg", "")
    write(tmp_path / "myenv" / "a.yaml", "a: no\n")
    # Act
    result = list_reading_changes(tmp_path)
    # Assert
    assert files_listed(result) == [str(kept)]


def test_skipped_folders_are_named(tmp_path):
    # Arrange
    write(tmp_path / "node_modules" / "a.yaml", "a: no\n")
    # Act
    result = list_reading_changes(tmp_path)
    # Assert
    assert result["skipped_folders"] == [str(tmp_path / "node_modules")]


def test_link_out_of_the_folder_is_not_followed_but_named(tmp_path):
    # Arrange
    write(tmp_path / "outside" / "a.yaml", "a: no\n")
    (tmp_path / "inside").mkdir()
    link = tmp_path / "inside" / "link"
    link.symlink_to(tmp_path / "outside")
    # Act
    result = list_reading_changes(tmp_path / "inside")
    # Assert
    assert (result["n_checked"], result["not_checked"]) == (
        0,
        [
            {
                "file": str(link),
                "kind": "link out of the folder",
                "reason": "is a link that leads out of the folder",
            }
        ],
    )


def test_file_with_a_link_to_it_is_listed_once(tmp_path):
    # Arrange
    path = write(tmp_path / "z.yaml", "a: no\n")
    (tmp_path / "a.yaml").symlink_to(path)
    # Act
    result = list_reading_changes([tmp_path, path])
    # Assert
    assert files_listed(result) == [str(path)]


def test_large_file_is_named_as_not_checked(tmp_path):
    # Arrange
    path = write(tmp_path / "a.yaml", "a: no\n" + "#" * 2000)
    # Act
    result = list_reading_changes(path, max_mb=0.001)
    # Assert
    assert result["not_checked"][0]["reason"].endswith("more than the limit of 0.001 MB")


def test_hdf5_file_is_named_and_not_counted_as_checked(tmp_path):
    # Arrange
    path = write(tmp_path / "a.h5", b"not opened")
    # Act
    result = list_reading_changes(tmp_path)
    # Assert
    assert (result["n_checked"], result["hdf5_files"]) == (0, [str(path)])


def test_missing_folder_raises(tmp_path):
    # Arrange
    path = tmp_path / "nothing"
    # Act
    # Assert
    with pytest.raises(FileNotFoundError):
        list_reading_changes(path)


def test_result_can_be_written_as_json(tmp_path):
    # Arrange
    write(tmp_path / "a.yaml", "a: 2020-01-01\nb: no\n")
    write(tmp_path / "b.csv", "a,\nNA,1\n")
    # Act
    result = list_reading_changes(tmp_path)
    # Assert
    assert json.loads(json.dumps(result)) == result


def test_new_reading_is_what_load_gives(tmp_path):
    # Arrange
    path = write(tmp_path / "a.yaml", "a: 010\n")
    # Act
    new = list_reading_changes(path)["changes"][0]["new"]
    # Assert
    assert new == f"number {load(str(path))['a']}"


def test_count_only_gives_numbers(tmp_path):
    # Arrange
    write(tmp_path / "a.yaml", "a: no\nb: 12:30\n")
    write(tmp_path / "b.csv", "a\nx\n")
    write(tmp_path / "c.h5", "")
    write(tmp_path / ".venv" / "d.yaml", "a: no\n")
    # Act
    counts = list_reading_changes(tmp_path, count_only=True)
    # Assert
    assert counts == {
        "n_checked": 2,
        "n_changed": 1,
        "n_changes": 2,
        "changes_by_kind": {"yaml value": 2},
        "not_checked_by_kind": {},
        "n_skipped_folders": 1,
        "n_hdf5_files": 1,
        "not_visible": list_reading_changes(tmp_path)["not_visible"],
    }


def test_count_only_error_names_nothing_and_keeps_no_other_error(tmp_path):
    # Arrange
    path = tmp_path / "Zebrafish"
    # Act
    try:
        list_reading_changes(path, count_only=True)
    except FileNotFoundError as error:
        seen = (str(error), error.__context__)
    # Assert
    assert seen == (
        "One of the given files or folders does not exist",
        None,
    )
