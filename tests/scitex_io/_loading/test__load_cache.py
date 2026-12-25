"""The former load cache: everything still works, one warning per process."""

import os
import subprocess
import sys

import numpy as np
import pytest

import scitex_io as sio

USES = {
    "load": "sio.load(path, cache=True)",
    "configure_cache": "sio.configure_cache(enabled=True, max_size=4)",
    "get_cache_info": "sio.get_cache_info()",
    "clear_load_cache": "sio.clear_load_cache()",
}


def _count_warnings(tmp_path, code):
    """Run ``code`` in a process of its own; count the lines warned about."""
    path = tmp_path / "a.npy"
    np.save(path, np.arange(3))
    script = tmp_path / "script.py"
    script.write_text(f"import scitex_io as sio\npath = {str(path)!r}\n{code}\n")
    done = subprocess.run(
        [sys.executable, "-W", "default", str(script)],
        capture_output=True,
        text=True,
        check=True,
        env={**os.environ, "NO_COLOR": "1"},
    )
    return [
        line
        for line in done.stderr.splitlines()
        if "DeprecationWarning: scitex_io.load reads" in line
    ]


@pytest.mark.parametrize("use", USES.values(), ids=USES.keys())
def test_each_use_warns_at_the_line_of_the_caller(tmp_path, use):
    # Arrange
    where = f"{tmp_path / 'script.py'}:3: "
    # Act
    warned = _count_warnings(tmp_path, use)
    # Assert
    assert [line.startswith(where) for line in warned] == [True]


def test_all_uses_together_warn_once(tmp_path):
    # Arrange
    code = "\n".join([*USES.values(), *USES.values()])
    # Act
    warned = _count_warnings(tmp_path, code)
    # Assert
    assert len(warned) == 1


def test_load_without_cache_argument_does_not_warn(tmp_path):
    # Arrange
    code = "sio.load(path)"
    # Act
    warned = _count_warnings(tmp_path, code)
    # Assert
    assert warned == []


def test_get_cache_info_keeps_its_form():
    # Arrange
    # Act
    info = sio.get_cache_info()
    # Assert
    assert info["stats"] == {"hits": 0, "misses": 0, "evictions": 0}
