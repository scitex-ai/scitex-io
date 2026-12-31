"""Exercise the actual bundled documentation via its Click command."""

import json

import pytest
from click.testing import CliRunner

from scitex_io._cli._main import main


def test_get_api_resolves_the_bundled_reference():
    # Arrange
    args = ["docs", "get", "api"]
    # Act
    result = CliRunner().invoke(main, args)
    # Assert
    assert (result.exit_code, "scitex_io" in result.output) == (0, True)


@pytest.mark.parametrize("flags", [["--json"], ["--format", "json"]])
def test_get_docs_returns_page_content_as_json(flags):
    # Arrange
    args = ["docs", "get", "quickstart", *flags]
    # Act
    result = CliRunner().invoke(main, args)
    # Assert
    assert "Quickstart" in json.loads(result.output)["content"]


def test_docs_get_without_page_lists_the_same_pages_as_docs_list():
    # Arrange
    runner = CliRunner()
    # Act
    listing = runner.invoke(main, ["docs", "list", "--json"])
    overview = runner.invoke(main, ["docs", "get", "--json"])
    # Assert
    assert json.loads(listing.output) == json.loads(overview.output)
