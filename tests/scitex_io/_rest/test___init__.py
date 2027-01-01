"""The declaration that a SciTeX host finds and serves."""

from importlib.metadata import EntryPoint

import pytest

pytest.importorskip("scitex_sdk.app.api_ops")

from scitex_io._rest import OPERATIONS, PLUGIN  # noqa: E402


def test_reading_tables_is_a_read_inside_one_project():
    # Arrange
    operation = OPERATIONS[0]
    # Act
    seen = (operation.access, operation.scope, operation.project_scoped, operation.exposure)
    # Assert
    assert seen == ("read", "io:tables:read", True, "member")


def test_the_declared_entry_point_leads_to_the_plugin():
    # Arrange
    entry = EntryPoint("io", "scitex_io._rest:PLUGIN", "scitex.apis")
    # Act
    loaded = entry.load()
    # Assert
    assert loaded is PLUGIN


def test_an_agent_gets_one_tool():
    # Arrange
    tools = pytest.importorskip("scitex_sdk.app.api_mcp")
    # Act
    names = [spec.name for spec in tools.tool_specs(PLUGIN)]
    # Assert
    assert names == ["io_tables_read"]
