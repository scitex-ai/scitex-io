"""Check the base install requirements and public Markdown dispatch."""

from pathlib import Path

import pytest
import tomllib
from packaging.requirements import Requirement
from packaging.utils import canonicalize_name

from scitex_io import load


def test_core_dependencies_declare_markdown_and_git_helpers():
    # Arrange
    project_file = Path(__file__).resolve().parents[2] / "pyproject.toml"
    required = {"markdown", "html2text", "gitpython"}

    # Act
    with project_file.open("rb") as stream:
        dependencies = tomllib.load(stream)["project"]["dependencies"]
    requirements = map(Requirement, dependencies)
    declared = {
        canonicalize_name(requirement.name)
        for requirement in requirements
        if requirement.marker is None
    }

    # Assert
    assert required - declared == set()


@pytest.mark.parametrize(
    ("options", "expected"),
    [
        ({}, "A **bold** phrase."),
        ({"style": "html"}, "<strong>bold</strong>"),
    ],
)
def test_public_markdown_load_styles(tmp_path, options, expected):
    # Arrange
    source = tmp_path / "document.md"
    source.write_text("# Heading\n\nA **bold** phrase.\n", encoding="utf-8")

    # Act
    output = load(source, **options)

    # Assert
    assert expected in output
