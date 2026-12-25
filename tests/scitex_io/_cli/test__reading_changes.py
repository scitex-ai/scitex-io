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


# ---------- --count-only names nothing ----------

MARKER = "Zebrafish"
CHANGES = {
    "yaml value": 2,
    "repeated key": 1,
    "missing value": 4,
    "lost column": 1,
    "shortened array": 1,
    "encoding": 1,
}
NOT_CHECKED = {
    "extension in capital letters": 1,
    "link out of the folder": 1,
    "link to nothing": 1,
    "load cannot read it": 7,
    "no permission": 2,
    "not UTF-8": 2,
    "too large": 1,
}


@pytest.fixture
def secret(tmp_path):
    """A folder with the marker in every name, key, column and value."""
    openpyxl = pytest.importorskip("openpyxl")
    xlwt = pytest.importorskip("xlwt")
    pytest.importorskip("xlrd")
    m = MARKER
    top = tmp_path / f"{m}-top"
    sub = top / f"{m}-sub"
    sub.mkdir(parents=True)

    def write(name, content):
        if isinstance(content, str):
            content = content.encode("utf-8")
        (sub / f"{m}-{name}").write_bytes(content)

    # What is read differently
    write("a.yaml", f"{m}:\n  {m}-k: no\n  {m}-n: 1e-05\n")
    write("same.yaml", f"{m}: {m}\n")
    write("twice.yml", f"{m}: 1\n{m}: 2\n")
    write("a.csv", f"{m},{m}2,\n{m},NA,1\n")
    write("a.tsv", f"{m}\t{m}2\n{m}\tNone\n")
    write("array.csv", f"{m}\n[1 2 3 ... 4 5 6]\n{m}\n")
    write("a.txt", f"{m}\n\u5e73\u5747\u5024{m}\n".encode("cp932"))
    book = openpyxl.Workbook()
    book.active.append([m, f"{m}2"])
    book.active.append([m, "N/A"])
    book.save(sub / f"{m}-a.xlsx")
    book = xlwt.Workbook()
    sheet = book.add_sheet(m)
    for i, row in enumerate([[m, f"{m}2"], [m, "null"]]):
        for j, cell in enumerate(row):
            sheet.write(i, j, cell)
    book.save(str(sub / f"{m}-a.xls"))
    old_excel = (sub / f"{m}-a.xls").read_bytes()

    # What cannot be read
    write("tag.yaml", f"{m}: !{m} {m}\n")
    write("damaged.yaml", f"{m}: [{m}\n{m}: @{m}\n")
    write("damaged.csv", f"{m}\n{m},{m}\n{m},{m},{m},{m}\n")
    write("damaged.xlsx", f"PK\x03\x04{m}")
    write("damaged2.xlsx", m)
    write("damaged.xls", old_excel[:1500] + m.encode())
    write("damaged2.xls", old_excel[:8] + m.encode() * 200)
    write("japanese.csv", f"\u5e73\u5747{m}\n{m}\n".encode("cp932"))
    write("japanese.yaml", f"{m}: \u5e73\u5747{m}\n".encode("cp932"))
    write("capital.CSV", f"{m}\nNA\n")
    write("large.yaml", f"{m}: no\n" + f"# {m}\n" * 5000)
    write("data.h5", m)
    (sub / f"{m}-out").symlink_to(tmp_path)
    (sub / f"{m}-nothing").symlink_to(tmp_path / f"{m}-nothing")
    (sub / f"{m}-env").mkdir()
    (sub / f"{m}-env" / "pyvenv.cfg").write_text(m)
    write("closed.yaml", f"{m}: no\n")
    closed = [sub / f"{m}-closed.yaml", sub / f"{m}-closed"]
    closed[1].mkdir()
    for path in closed:
        path.chmod(0)
    if os.access(closed[0], os.R_OK):
        pytest.skip("this user may read everything")
    yield top
    for path in closed:
        path.chmod(0o700)


@pytest.fixture
def run_process():
    """Run the real command with all warnings on, also those of other libraries."""

    def run_command(*args):
        command = [sys.executable, "-X", "dev", "-W", "always", "-m", "scitex_io"]
        command += ["list-reading-changes", "--max-mb", "0.05", *map(str, args)]
        return subprocess.run(command, capture_output=True, text=True, cwd="/")

    return run_command


def test_the_folder_of_the_next_tests_has_every_kind(run_process, secret):
    # Arrange
    # Act
    counts = json.loads(run_process(secret, "--count-only", "--json").stdout)
    # Assert
    assert (counts["changes_by_kind"], counts["not_checked_by_kind"]) == (
        CHANGES,
        NOT_CHECKED,
    )


def test_without_count_only_the_marker_is_printed(run_process, secret):
    # Arrange
    # Act
    result = run_process(secret)
    # Assert
    assert MARKER in result.stdout


@pytest.mark.parametrize(
    "args, exit_code",
    [
        (["{top}"], 1),
        (["{top}", "--json"], 1),
        (["{top}/{m}-sub/{m}-closed.yaml"], 0),
        (["{top}/{m}-sub/{m}-closed"], 0),
        (["{top}/{m}-sub/{m}-damaged.csv", "--json"], 0),
        (["{top}/{m}-no-such-folder"], 2),
        (["{top}", "--{m}"], 2),
        (["{top}", "--max-mb", "{m}"], 2),
        (["-{m}"], 2),
    ],
)
def test_count_only_prints_no_name_and_no_value(run_process, secret, args, exit_code):
    # Arrange
    args = [arg.format(top=secret, m=MARKER) for arg in args]
    # Act
    result = run_process("--count-only", *args)
    printed = (result.stdout + result.stderr).lower()
    # Assert
    assert (result.returncode, MARKER.lower() in printed) == (exit_code, False)


def test_count_only_prints_numbers_by_kind(run, changed):
    # Arrange
    (changed / "b.yaml").write_text("a: [\n")
    # Act
    result = run(changed, "--count-only")
    # Assert
    assert result.output.splitlines()[:-1] == [
        "Files compared: 1",
        "Files with a difference: 1",
        "Places found: 1",
        "  yaml value: 1",
        "Not compared: 1",
        "  load cannot read it: 1",
        "Folders skipped: 0",
        "HDF5 files: 0",
    ]


def test_json_of_an_old_excel_file_is_only_json(run_process, secret):
    # Arrange
    path = secret / f"{MARKER}-sub" / f"{MARKER}-damaged.xls"
    # Act
    result = run_process(path, "--json")
    # Assert
    assert json.loads(result.stdout)["n_checked"] == 0


def test_file_whose_name_is_not_utf8_is_listed(run_process, tmp_path):
    # Arrange
    name = os.fsdecode(b"caf\xe9.yaml")
    (tmp_path / name).write_text("a: no\n")
    # Act
    result = run_process(tmp_path, "--json")
    # Assert
    assert json.loads(result.stdout)["changes"][0]["file"] == str(tmp_path / name)
