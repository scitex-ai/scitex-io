"""Exercise relative output paths returned by the MCP save tool."""

import json
import os
import subprocess
import sys

import pytest


def test_mcp_save_returns_routed_path(tmp_path):
    # Arrange
    pytest.importorskip("scitex_io._mcp.server")
    script = tmp_path / "save_report.py"
    script.write_text(
        """
import json

from scitex_io._mcp.server import io_save

result = io_save('{"sample": 3}', "report.json")
print(json.dumps(result))
""",
        encoding="utf-8",
    )
    env = {
        **os.environ,
        "SCITEX_DIR": str(tmp_path / "state"),
        "SCITEX_CLEW_CAPTURE": "0",
    }
    expected = tmp_path / "save_report_out" / "report.json"

    # Act
    result = subprocess.run(
        [sys.executable, str(script)],
        cwd=tmp_path,
        env=env,
        capture_output=True,
        text=True,
        timeout=30,
        check=True,
    )
    response = json.loads(result.stdout)

    # Assert
    assert response == {"success": True, "path": str(expected)}
