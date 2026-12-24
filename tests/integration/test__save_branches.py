#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Tests for the less-exercised branches of `scitex_io._save.save`.

from __future__ import annotations
These cover code paths that the round-trip / dispatcher tests don't
naturally hit: Path-object inputs, f-string path expansion, the
jupyter / script / interactive env detection, dry-run output, symlink
side effects, the error envelope, and `_save_modules/__init__.py`
dispatcher edge cases.
"""


import os
import subprocess
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

import scitex_io as sio

# ---------------------------------------------------------------------------
# Path-like input handling (line 165 in _save.py)
# ---------------------------------------------------------------------------


class TestPathlibInput:
    def test_pathlib_path_input_out_is_file(self, tmp_path):
        # Arrange
        # Arrange
        import scitex_io as sio
        out = tmp_path / "data.json"
        # Pass an actual Path object — the save() entry point coerces it.
        # Act
        sio.save({"a": 1}, out, verbose=False)
        # Act
        # Assert
        # Assert
        assert out.is_file()

    def test_pathlib_path_input_sio_load_str_out_a_1(self, tmp_path):
        # Arrange
        # Arrange
        import scitex_io as sio
        out = tmp_path / "data.json"
        # Pass an actual Path object — the save() entry point coerces it.
        # Act
        sio.save({"a": 1}, out, verbose=False)
        # Act
        # Assert
        # Assert
        assert sio.load(str(out)) == {"a": 1}


    def test_pathlib_path_via_load(self, tmp_path):
        # Arrange
        # Act
        # Assert
        # Arrange
        import scitex_io as sio

        out = tmp_path / "data.npy"
        arr = np.arange(5)
        sio.save(arr, str(out), verbose=False)
        # Loader also accepts Path.
        # Act
        back = sio.load(Path(out))
        # Assert
        assert np.array_equal(back, arr)


# ---------------------------------------------------------------------------
# f-string path expansion (lines 174-191)
# ---------------------------------------------------------------------------


class TestFStringPath:
    def test_f_string_rejects_invalid_variable_name(self, tmp_path):
        # An f-expression with a non-identifier placeholder; the
        # function raises ValueError internally and the outer
        # try/except re-raises it (fail-loud-fail-early policy,
        # 2026-06-01) instead of swallowing the failure with a `False`
        # sentinel.
        import pytest
        import scitex_io as sio
        # Arrange
        path = f'f"{tmp_path}/run_{{1invalid}}.json"'
        # Act
        ctx = pytest.raises(Exception)
        # Assert
        with ctx:
            sio.save({"x": 1}, path, verbose=False)


# ---------------------------------------------------------------------------
# Absolute path bypasses routing (line 193)
# ---------------------------------------------------------------------------


class TestAbsolutePathBypass:
    def test_absolute_path_used_verbatim(self, tmp_path):
        # Arrange
        # Arrange
        import scitex_io as sio

        out = str(tmp_path / "abs.json")
        # Act
        # Act
        sio.save({"v": 1}, out, verbose=False)
        # Assert
        # Assert
        assert os.path.isfile(out)


# ---------------------------------------------------------------------------
# IPython / REPL routing into ~/.scitex/io/runtime/cache (lines 241-260)
# ---------------------------------------------------------------------------


class TestInteractiveRouting:
    def test_repl_env_routes_to_scitex_cache(
        self, tmp_path, env_save_restore, attr_restore
    ):
        """When detect_environment() returns 'ipython', save() routes to
        $SCITEX_DIR/io/runtime/cache. The helper is imported lazily
        inside the save() body — patch on the _utils module."""
        # Arrange
        import scitex_io as sio
        from scitex_io import _utils

        env_save_restore.set("SCITEX_DIR", str(tmp_path))
        attr_restore.set(_utils, "detect_environment", lambda: "ipython")
        # Act
        sio.save({"x": 1}, "result.json", verbose=False)
        out = tmp_path / "io" / "runtime" / "cache" / "result.json"
        # Assert
        assert out.is_file(), f"expected {out} to exist"


# ---------------------------------------------------------------------------
# dry_run path (line 280-290)
# ---------------------------------------------------------------------------


class TestDryRun:
    def test_dry_run_skips_write(self, tmp_path):
        # Arrange
        # Arrange
        import scitex_io as sio

        out = str(tmp_path / "dry.json")
        # Act
        # Act
        sio.save({"x": 1}, out, dry_run=True, verbose=False)
        # File NOT created.
        # Assert
        # Assert
        assert not os.path.isfile(out)


# ---------------------------------------------------------------------------
# Symlink-to path (lines 331-341)
# ---------------------------------------------------------------------------


class TestSymlinkTo:
    def test_symlink_to_creates_link_os_path_isfile_out(self, tmp_path):
        # Arrange
        # Arrange
        import scitex_io as sio
        out = str(tmp_path / "real.json")
        link = str(tmp_path / "links" / "alias.json")
        # Act
        sio.save({"x": 1}, out, symlink_to=link, verbose=False)
        # Act
        # Assert
        # Assert
        assert os.path.isfile(out)

    def test_symlink_to_creates_link_os_path_islink_link_or_os_path_isfile_link(self, tmp_path):
        # Arrange
        # Arrange
        import scitex_io as sio
        out = str(tmp_path / "real.json")
        link = str(tmp_path / "links" / "alias.json")
        # Act
        sio.save({"x": 1}, out, symlink_to=link, verbose=False)
        # Act
        # Assert
        # Assert
        assert os.path.islink(link) or os.path.isfile(link)


    def test_symlink_to_accepts_pathlib(self, tmp_path):
        # Arrange
        # Arrange
        import scitex_io as sio

        out = str(tmp_path / "real.json")
        link = tmp_path / "alias.json"
        # Act
        # Act
        sio.save({"x": 1}, out, symlink_to=link, verbose=False)
        # Assert
        # Assert
        assert os.path.exists(link)


# ---------------------------------------------------------------------------
# Unknown extension → handler-missing error path
# ---------------------------------------------------------------------------


class TestUnknownExtension:
    def test_no_handler_raises(self, tmp_path):
        # `.totally-fake` has no registered handler. save() must raise
        # (fail-loud-fail-early policy, 2026-06-01) so the caller sees
        # the failure at the call site rather than receiving a falsy
        # sentinel and continuing as if the file had been written. The
        # actual exception type is whatever the unknown-handler code
        # path emits today (ValueError); ``Exception`` keeps the test
        # robust across future refactors.
        import pytest
        import scitex_io as sio
        # Arrange
        out = str(tmp_path / "data.totally-fake")
        # Act
        ctx = pytest.raises(Exception)
        # Assert
        with ctx:
            sio.save({"x": 1}, out, verbose=False)


# ---------------------------------------------------------------------------
# Verbose success print (lines 386-394)
# ---------------------------------------------------------------------------


class TestVerboseLogging:
    def test_verbose_save_writes_file(self, tmp_path):
        # Arrange
        # Arrange
        import scitex_io as sio

        # verbose=True exercises the logger.success / readable_bytes
        # branch at the end of _save() regardless of where the log lands.
        out = str(tmp_path / "v.json")
        # Act
        # Act
        sio.save({"x": 1}, out, verbose=True)
        # Assert
        # Assert
        assert os.path.isfile(out)


# ---------------------------------------------------------------------------
# Compound .pkl.gz extension dispatch (line 361)
# ---------------------------------------------------------------------------


class TestCompoundExt:
    def test_pkl_gz_compressed_round_trip(self, tmp_path):
        # Arrange
        # Arrange
        import scitex_io as sio

        out = str(tmp_path / "obj.pkl.gz")
        df = pd.DataFrame({"x": [1, 2, 3]})
        # Act
        # Act
        sio.save(df, out, verbose=False)
        # Assert
        # Assert
        assert os.path.isfile(out)
        back = sio.load(out)
        pd.testing.assert_frame_equal(back, df)


# ---------------------------------------------------------------------------
# Public ``scitex_io.save`` is wrapped by scitex-dev's ``return_as`` decorator;
# the caller must still be the user's file, not that wrapper.
# ---------------------------------------------------------------------------


def _run_script(tmp_path, body):
    script = tmp_path / "analysis.py"
    script.write_text(f"import scitex_io as sio\nepoch = 10\n{body}\n")
    subprocess.run([sys.executable, str(script)], cwd=tmp_path, check=True)


def test_f_string_path_uses_the_callers_variables(tmp_path):
    # Arrange
    body = """sio.save({"a": 1}, 'f"run_{epoch}.json"', track=False)"""
    # Act
    _run_script(tmp_path, body)
    # Assert
    assert (tmp_path / "analysis_out" / "run_10.json").is_file()


def test_use_caller_path_false_anchors_to_the_immediate_caller(tmp_path):
    # Arrange
    body = """sio.save({"a": 1}, "x.json", use_caller_path=False, track=False)"""
    # Act
    _run_script(tmp_path, body)
    # Assert
    assert (tmp_path / "analysis_out" / "x.json").is_file()


def test_jpeg_saved_by_scitex_io_loads_back(tmp_path):
    # Arrange
    image = pytest.importorskip("PIL.Image").new("RGB", (4, 3))
    sio.save(image, str(tmp_path / "x.jpeg"), verbose=False)
    # Act
    loaded = sio.load(str(tmp_path / "x.jpeg"))
    # Assert
    assert loaded.size == (4, 3)
