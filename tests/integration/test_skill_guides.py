"""Run the complete Python examples of the bundled guides as printed."""

import os
import re
import subprocess
import sys
from importlib.util import find_spec
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
GUIDES = ROOT / "src/scitex_io/_skills/scitex-io"
NAMES = (
    "10_save-and-load",
    "11_centralized-config",
    "16_path-resolution",
    "17_provenance-hooks",
    "18_custom-formats",
)


def examples():
    """Blocks that import what they use; the others are fragments."""
    for name in NAMES:
        text = (GUIDES / f"{name}.md").read_text(encoding="utf-8")
        blocks = re.findall(r"^```python\n(.*?)^```", text, re.MULTILINE | re.DOTALL)
        for number, block in enumerate(blocks):
            if re.search(r"^(import|from) scitex_io", block, re.MULTILINE):
                needed = "figrecipe" if "import figrecipe" in block else "scitex_io"
                missing = pytest.mark.skipif(
                    find_spec(needed) is None, reason=f"needs {needed}"
                )
                yield pytest.param(block, id=f"{name}-{number}", marks=missing)


@pytest.fixture
def folder(tmp_path):
    """The files that the guides ask for."""
    (tmp_path / "config").mkdir()
    (tmp_path / "config/MODEL.yaml").write_text(
        "HIDDEN_DIM: 256\nDEBUG_HIDDEN_DIM: 32\n"
    )
    (tmp_path / "used.csv").write_text("value\n1\n2\n")
    (tmp_path / "unused.csv").write_text("value\n3\n")
    return tmp_path


@pytest.mark.parametrize("code", examples())
def test_guide_example_runs_as_printed(folder, code):
    # Arrange
    script = folder / "analysis.py"
    script.write_text(code, encoding="utf-8")
    # Act
    result = subprocess.run(
        [sys.executable, str(script)],
        cwd=folder,
        env={
            "HOME": str(folder),
            "PATH": os.environ["PATH"],
            "PYTHONPATH": str(ROOT / "src"),
            "MPLBACKEND": "Agg",
        },
        capture_output=True,
        text=True,
        timeout=60,
    )
    # Assert
    assert result.returncode == 0, result.stderr


@pytest.mark.parametrize("name", NAMES)
def test_every_guide_has_examples_that_can_run(name):
    # Arrange
    # Act
    ids = [example.id for example in examples()]
    # Assert
    assert any(i.startswith(name) for i in ids)
