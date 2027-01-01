"""Exercise the documented five-format command without a download."""

import json
import subprocess
import sys
from pathlib import Path
from zipfile import ZipFile

import pytest


def test_wine_example_reads_five_formats(tmp_path):
    # Arrange
    for dependency in ("h5py", "openpyxl", "PIL", "scipy"):
        pytest.importorskip(dependency)
    script = Path(__file__).resolve().parents[2] / "examples/load_wine_formats.py"
    source = tmp_path / "wine+quality.zip"
    with ZipFile(source, "w") as archive:
        for color, alcohol in (("red", "9.4"), ("white", "8.8")):
            archive.writestr(
                f"winequality-{color}.csv",
                "pH;alcohol;quality\n" + f"3.0;{alcohol};5\n" * 64,
            )
    # Act
    process = subprocess.run(
        [sys.executable, "-B", str(script), str(source), "incoming"],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        check=True,
    )
    result = json.loads(process.stdout)
    # Assert
    assert result["files"] == {
        "alcohol.png": {"type": "PngImageFile", "shape": [8, 8]},
        "measurements.h5": {
            "type": "dict",
            "arrays": {"alcohol": {"type": "ndarray", "shape": [64]}},
        },
        "ph.mat": {
            "type": "dict",
            "arrays": {"ph": {"type": "ndarray", "shape": [1, 64]}},
        },
        "red.csv": {"type": "DataFrame", "shape": [64, 3]},
        "white.xlsx": {"type": "DataFrame", "shape": [64, 3]},
    }
