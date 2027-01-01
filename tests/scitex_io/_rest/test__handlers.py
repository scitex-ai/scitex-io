"""``io.tables.read`` as a host runs it: real PDF files in a real project."""

import subprocess
import sys

import pytest

pytest.importorskip("scitex_sdk.app.api_exec")
fitz = pytest.importorskip("fitz")
pytest.importorskip("pdfplumber")

from scitex_sdk.app.api_exec import ApiCaller, execute  # noqa: E402
from scitex_sdk.host import ProjectAccess  # noqa: E402

from scitex_io._rest import OPERATIONS  # noqa: E402

READ = OPERATIONS[0]


def _draw(page, rows):
    xs, ys = [20, 100, 180], [20 + 30 * k for k in range(len(rows) + 1)]
    for x in xs:
        page.draw_line((x, ys[0]), (x, ys[-1]))
    for y in ys:
        page.draw_line((xs[0], y), (xs[-1], y))
    for r, row in enumerate(rows):
        for c, text in enumerate(row):
            page.insert_text((xs[c] + 5, ys[r] + 20), text, fontsize=10)


@pytest.fixture
def ask(tmp_path):
    root = tmp_path / "project"
    (root / "data").mkdir(parents=True)
    with fitz.open() as pdf:
        _draw(pdf.new_page(width=300, height=200), [["Region", "R7"], ["All", "1.20"], ["X", ""]])
        _draw(pdf.new_page(width=300, height=200), [["Region", "Region"], ["All", "3"]])
        pdf.save(root / "data" / "report.pdf")
        pdf.save(tmp_path / "secret.pdf")
    (root / "data" / "notes.pdf").write_text("only text")
    (root / "data" / "broken.pdf").write_bytes(b"%PDF-1.7\nbroken")
    (root / "data" / "way-out.pdf").symlink_to(tmp_path / "secret.pdf")
    project = ProjectAccess("owner/project", "project", root)
    caller = ApiCaller(user=None, scopes=(READ.scope,))

    def run(**params):
        params = {"project": "owner/project", "path": "data/report.pdf", **params}
        return execute(READ, caller, params, resolve_project=lambda *_: project)

    yield run


def test_all_tables_come_as_rows(ask):
    # Arrange
    expected = [
        (1, ["Region", "R7"], [["All", "1.20"], ["X", None]]),
        (2, ["Region", "Region"], [["All", "3"]]),
    ]
    # Act
    tables = ask().body["data"]["tables"]
    # Assert
    assert [(t["page"], t["columns"], t["rows"]) for t in tables] == expected


def test_one_page_can_be_chosen(ask):
    # Arrange
    wanted = 2
    # Act
    tables = ask(page=wanted).body["data"]["tables"]
    # Assert
    assert [t["page"] for t in tables] == [wanted]


def test_numbers_are_given_as_numbers_on_request(ask):
    # Arrange
    pytest.importorskip("scitex_cv", minversion="0.5.0")
    # Act
    tables = ask(page=1, numeric=True).body["data"]["tables"]
    # Assert
    assert tables[0]["rows"] == [["All", 1.2], ["X", None]]


def test_a_scanned_page_can_be_asked_for(ask):
    # Arrange: this page has text, which is read as it is
    pytest.importorskip("scitex_cv", minversion="0.5.0")
    # Act
    tables = ask(page=1, ocr=True).body["data"]["tables"]
    # Assert
    assert [t["method"] for t in tables] == ["pdfplumber"]


@pytest.mark.parametrize(
    ("params", "status", "code"),
    [
        ({"path": "data/absent.pdf"}, 404, "io.file_not_found"),
        ({"path": "data"}, 404, "io.file_not_found"),
        ({"path": "../secret.pdf"}, 422, "io.path_outside_project"),
        ({"path": "data/way-out.pdf"}, 422, "io.path_outside_project"),
        ({"path": "data/a\0.pdf"}, 422, "io.path_outside_project"),
        ({"path": "data/notes.pdf"}, 422, "io.not_readable"),
        ({"path": "data/broken.pdf"}, 422, "io.not_readable"),
        ({"path": "x" * 300}, 422, "io.not_readable"),
        ({"page": 0}, 400, "io.invalid_request"),
        ({"page": 3}, 400, "io.invalid_request"),
        ({"ocr": True}, 400, "io.invalid_request"),
    ],
)
def test_a_request_that_does_not_fit_is_refused(ask, tmp_path, params, status, code):
    # Arrange
    folder = str(tmp_path)
    # Act
    answer = ask(**params)
    # Assert: and the folder on the host is not told
    assert (answer.status, answer.body["code"], folder in str(answer.body)) == (status, code, False)


def test_a_missing_package_is_told_without_a_folder_of_the_host(ask, tmp_path):
    # Arrange: a program without pdfplumber, by Python's own way to say so
    script = (
        "import sys; sys.modules['pdfplumber'] = None\n"
        "from types import SimpleNamespace as N\n"
        "from pathlib import Path\n"
        "from scitex_sdk.app.api_exec import ApiProblem\n"
        "from scitex_sdk.host import ProjectAccess\n"
        "from scitex_io._rest._handlers import read_tables\n"
        "project = ProjectAccess('o/p', 'p', Path(sys.argv[1]))\n"
        "try: read_tables(N(params={'path': 'data/report.pdf'}, project=project))\n"
        "except ApiProblem as problem: print(problem.status, problem.code, problem.detail)\n"
    )
    command = [sys.executable, "-c", script, str(tmp_path / "project")]
    # Act
    told = subprocess.run(command, capture_output=True, text=True).stdout
    # Assert
    assert (told[:21], str(tmp_path) in told) == ("503 io.reader_missing", False)
