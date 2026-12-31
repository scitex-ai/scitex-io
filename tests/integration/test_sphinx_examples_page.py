"""Run the Python examples of the Sphinx examples page as printed."""

import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from textwrap import dedent

import pytest

ROOT = Path(__file__).resolve().parents[2]
PAGE = ROOT / "docs/sphinx/examples.rst"
BLOCKS = re.findall(
    r"\.\. code-block:: python\n\n((?:   [^\n]*\n|\n)+)", PAGE.read_text("utf-8")
)
# The last block shows a session around the reader's own process().
EXAMPLES = [dedent(block) for block in BLOCKS if "process(data)" not in block]


def test_page_has_five_examples_to_run():
    # Arrange
    # Act
    number = len(EXAMPLES)
    # Assert
    assert number == 5


@pytest.mark.parametrize("code", EXAMPLES, ids=range(1, len(EXAMPLES) + 1))
def test_example_runs_as_printed(tmp_path, code):
    # Arrange
    pytest.importorskip("matplotlib")
    shutil.copytree(ROOT / "examples/config-examples", tmp_path / "config")
    script = tmp_path / "analysis.py"
    script.write_text(code, encoding="utf-8")
    # Act
    result = subprocess.run(
        [sys.executable, str(script)],
        cwd=tmp_path,
        env={
            **os.environ,
            "MPLBACKEND": "Agg",
            "PYTHONPATH": str(ROOT / "src"),
            "SCITEX_CLEW_CAPTURE": "0",
            "SCITEX_DIR": str(tmp_path / "state"),
        },
        capture_output=True,
        text=True,
        timeout=60,
    )
    # Assert
    assert result.returncode == 0, result.stderr
