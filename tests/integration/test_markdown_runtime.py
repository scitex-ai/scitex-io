"""Check the base install requirements and Markdown with and without html2text."""

import subprocess
import sys
from pathlib import Path

import pytest
import tomllib
from packaging.requirements import Requirement
from packaging.utils import canonicalize_name

from scitex_io import load

ROOT = Path(__file__).resolve().parents[2]
TEXT = "# Heading\n\nA **bold** [phrase](https://example.com).\n"
CONVERTED = "# Heading\n\nA **bold** phrase.\n\n"
EXTRA = "pip install 'scitex-io[markdown]'"


@pytest.fixture
def project():
    return tomllib.loads((ROOT / "pyproject.toml").read_text())["project"]


@pytest.fixture
def document(tmp_path):
    path = tmp_path / "document.md"
    path.write_text(TEXT, encoding="utf-8")
    return path


def names(requirements):
    return {canonicalize_name(Requirement(text).name) for text in requirements}


def load_without_html2text(path, options=""):
    """Load in a new process in which html2text cannot be imported."""
    code = (
        "import sys; sys.modules['html2text'] = None\n"
        "from scitex_io import load\n"
        f"sys.stdout.write('RESULT' + load({str(path)!r}, {options}))\n"
    )
    return subprocess.run(
        [sys.executable, "-c", code],
        capture_output=True,
        text=True,
        env={"PYTHONPATH": str(ROOT / "src"), "HOME": str(path.parent)},
        cwd=path.parent,
        timeout=120,
    )


def test_core_dependencies_declare_markdown_and_git_helpers(project):
    # Arrange
    required = {"markdown", "gitpython"}
    # Act
    declared = names(project["dependencies"])
    # Assert
    assert required - declared == set()


def test_html2text_is_not_installed_for_everybody(project):
    # Arrange
    # Act
    declared = names(project["dependencies"])
    # Assert
    assert "html2text" not in declared


def test_markdown_extra_installs_html2text(project):
    # Arrange
    extras = project["optional-dependencies"]
    # Act
    declared = names(extras["markdown"])
    # Assert
    assert declared == {"html2text"}


@pytest.mark.parametrize("options", [{}, {"style": "html2text"}])
def test_markdown_is_converted_with_html2text(document, options):
    # Arrange
    pytest.importorskip("html2text")
    # Act
    output = load(document, **options)
    # Assert
    assert output == CONVERTED


def test_markdown_loads_as_written_without_html2text(document):
    # Arrange
    # Act
    result = load_without_html2text(document)
    # Assert
    assert (result.returncode, result.stdout.partition("RESULT")[2]) == (0, TEXT)


def test_markdown_as_written_warns_and_names_the_extra(document):
    # Arrange
    # Act
    result = load_without_html2text(document)
    # Assert
    assert EXTRA in result.stderr


def test_markdown_as_html_works_without_html2text(document):
    # Arrange
    # Act
    result = load_without_html2text(document, "style='html'")
    # Assert
    assert "<strong>bold</strong>" in result.stdout


def test_required_conversion_stops_and_names_the_extra(document):
    # Arrange
    # Act
    result = load_without_html2text(document, "style='html2text'")
    # Assert
    assert (result.returncode, result.stderr.strip().splitlines()[-1]) == (
        1,
        f"ImportError: Markdown style 'html2text' requires html2text: {EXTRA}",
    )
