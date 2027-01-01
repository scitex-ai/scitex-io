"""Check public text loading and saving with synthetic files."""

import os
import subprocess
import sys

import pytest

from scitex_io import load, save


@pytest.mark.parametrize("suffix", ["txt", "py", "sh", "tex"])
def test_raw_text_keeps_mixed_line_endings(tmp_path, suffix):
    # Arrange
    source = "  première\r\n\r\n  deuxième\r  dernière\n"
    target = tmp_path / f"example.{suffix}"

    # Act
    path = save(source, target, verbose=False)
    restored = load(path, strip=False, as_lines=False)

    # Assert
    assert restored == source


@pytest.mark.parametrize("suffix", ["txt", "tex"])
def test_text_save_uses_utf8_in_ascii_locale(tmp_path, suffix):
    # Arrange
    target = tmp_path / f"example.{suffix}"
    code = (
        "import sys\n"
        "from scitex_io import save\n"
        "save('caf' + chr(233), sys.argv[1], verbose=False)\n"
    )
    env = {**os.environ, "LC_ALL": "C", "PYTHONUTF8": "0", "PYTHONCOERCECLOCALE": "0"}

    # Act
    subprocess.run(
        [sys.executable, "-c", code, str(target)],
        env=env,
        check=True,
        timeout=30,
    )
    output = target.read_bytes()

    # Assert
    assert output == "café".encode("utf-8")
