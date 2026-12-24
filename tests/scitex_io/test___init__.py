#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Tests for explicit observer activation (the ``scitex_io.observers`` scan).

Per SOC.md R6: scitex-io discovers observer registrars via the
``scitex_io.observers`` entry-point group and activates before first IO access/event, so a
subscriber (e.g. scitex-clew) self-activates from ordinary scitex_io save/load calls
without scitex-io ever importing it by name. ``_activate_observers`` takes the
registrars as a parameter (real dependency injection — no fixture patches
production internals); these tests pass hand-rolled ``(name, registrar)``
pairs to verify the scan invokes each and isolates a raising one.
"""

from __future__ import annotations

import pytest

import scitex_io


def test_activate_observers_invokes_each_registered_registrar():
    # Arrange
    called = []
    observers = [("clew", lambda: called.append("clew") or True)]
    # Act
    scitex_io._activate_observers(observers)
    # Assert
    assert called == ["clew"]


def test_activate_observers_isolates_a_raising_registrar():
    # Arrange
    survived = []

    def _boom():
        raise RuntimeError("observer registration failed")

    observers = [("boom", _boom), ("ok", lambda: survived.append("ok"))]
    # Act
    scitex_io._activate_observers(observers)
    # Assert
    assert survived == ["ok"]


@pytest.mark.parametrize(
    "name", ["mv_to_tmp", "migrate_h5_to_zarr", "migrate_h5_to_zarr_batch"]
)
def test_optional_function_resolves_to_a_callable(name):
    # Arrange
    module = scitex_io
    # Act
    attr = getattr(module, name)
    # Assert
    assert callable(attr)


def test_path_is_the_path_utilities_module():
    # Arrange
    from scitex_io import path

    # Act
    parts = path.split_fpath("data/file.txt")
    # Assert
    assert parts == ("data/", "file", ".txt")


# ---------------------------------------------------------------------------
# A public function whose optional library is not installed
# ---------------------------------------------------------------------------


@pytest.fixture
def without_library(attr_restore):
    """One optional name whose module cannot be imported; removed again afterwards."""
    import scitex_io

    name = "needs_an_absent_library"
    attr_restore.set(
        scitex_io,
        "_OPTIONAL_ATTRS",
        {**scitex_io._OPTIONAL_ATTRS, name: ("._no_such_module_here", name)},
    )
    yield scitex_io._load_optional_attr(name)
    vars(scitex_io).pop(name, None)


def test_a_function_without_its_library_names_it_when_called(without_library):
    # Arrange
    ctx = pytest.raises(ImportError, match="needs_an_absent_library.*_no_such_module_here")
    # Act
    # Assert
    with ctx:
        without_library("data.h5")


def test_a_wrong_name_in_the_table_of_functions_is_an_error(attr_restore):
    # Arrange
    import scitex_io

    attr_restore.set(
        scitex_io, "_OPTIONAL_ATTRS", {"misspelt": ("._json2md", "no_such_function")}
    )
    ctx = pytest.raises(AttributeError, match="no_such_function")
    # Act
    # Assert
    with ctx:
        scitex_io._load_optional_attr("misspelt")
