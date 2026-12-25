"""Tests for scitex_io._cli._reading_changes: list-reading-changes."""

import json
import os
import subprocess
import sys

import pytest
from click.testing import CliRunner

from scitex_io._cli._main import main


@pytest.fixture
def run():
    def run_command(*args):
        return CliRunner().invoke(main, ["list-reading-changes", *map(str, args)])

    return run_command


@pytest.fixture
def changed(tmp_path):
    (tmp_path / "a.yaml").write_text("x: 1\ngroup: no\n")
    return tmp_path


@pytest.fixture
def unchanged(tmp_path):
    (tmp_path / "a.yaml").write_text("x: 1\n")
    return tmp_path


def test_exit_code_is_1_when_something_differs(run, changed):
    # Arrange
    # Act
    result = run(changed)
    # Assert
    assert result.exit_code == 1


def test_exit_code_is_0_when_nothing_differs(run, unchanged):
    # Arrange
    # Act
    result = run(unchanged)
    # Assert
    assert result.exit_code == 0


@pytest.mark.parametrize("args", [[], ["/no/such/folder"], [".", "--no-such-option"]])
def test_exit_code_is_2_for_a_wrong_call(run, args):
    # Arrange
    # Act
    result = run(*args)
    # Assert
    assert result.exit_code == 2


def test_output_has_one_line_per_place(run, changed):
    # Arrange
    # Act
    result = run(changed)
    # Assert
    assert result.output.splitlines()[:4] == [
        str(changed / "a.yaml"),
        "  line 2, key group: was false, is text 'no'",
        "",
        "Places found: 1, in 1 of 1 files compared.",
    ]


def test_output_says_what_cannot_be_seen_when_nothing_differs(run, unchanged):
    # Arrange
    # Act
    result = run(unchanged)
    # Assert
    assert "This command cannot see:" in result.output


def test_output_shortens_a_long_list_and_says_so(run, tmp_path):
    # Arrange
    (tmp_path / "a.yaml").write_text("- no\n" * 25)
    # Act
    result = run(tmp_path)
    # Assert
    assert "  and 5 more; --json lists all" in result.output.splitlines()


def test_json_output_has_the_change(run, changed):
    # Arrange
    # Act
    result = run(changed, "--json")
    # Assert
    assert json.loads(result.output)["changes"][0]["place"] == "key group"


def test_json_option_of_the_group_is_followed(changed):
    # Arrange
    args = ["--json", "list-reading-changes", str(changed)]
    # Act
    result = CliRunner().invoke(main, args)
    # Assert
    assert json.loads(result.output)["n_checked"] == 1


def test_folder_that_may_not_be_written_is_read(changed):
    # Arrange
    before = {p: p.stat().st_mtime_ns for p in [changed, *changed.rglob("*")]}
    os.chmod(changed, 0o500)
    command = [sys.executable, "-m", "scitex_io", "list-reading-changes", str(changed)]
    # Act
    subprocess.run(command, cwd=changed, capture_output=True)
    after = {p: p.stat().st_mtime_ns for p in [changed, *changed.rglob("*")]}
    os.chmod(changed, 0o700)
    # Assert
    assert after == before
