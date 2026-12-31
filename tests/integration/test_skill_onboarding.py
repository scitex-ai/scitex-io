"""Check onboarding content exposed by the skills CLI."""

import os
import re
import subprocess
import sys
from pathlib import Path

import tomllib
from click.testing import CliRunner

from scitex_io._cli._main import main

ROOT = Path(__file__).resolve().parents[2]


def test_cli_skill_quickstart_round_trips_from_a_script(tmp_path):
    # Arrange
    page = CliRunner().invoke(main, ["skills", "get", "02_quick-start"])
    block = re.search(r"```python\n(.*?)```", page.stdout, re.S).group(1)
    script = tmp_path / "quickstart.py"
    script.write_text(block, encoding="utf-8")
    env = {
        **os.environ,
        "SCITEX_DIR": str(tmp_path / "state"),
        "SCITEX_CLEW_CAPTURE": "0",
    }
    # Act
    result = subprocess.run(
        [sys.executable, str(script)],
        cwd=tmp_path,
        env=env,
        capture_output=True,
        text=True,
        timeout=20,
    )
    # Assert
    assert result.returncode == 0, result.stdout + result.stderr


def test_cli_installation_skill_names_the_declared_minimum_python():
    # Arrange
    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    minimum = project["project"]["requires-python"].removeprefix(">=")
    # Act
    page = CliRunner().invoke(main, ["skills", "get", "01_installation"])
    # Assert
    assert f"Requires Python {minimum} or later." in page.stdout
