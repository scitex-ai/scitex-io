#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Tests for scitex_io._optional_providers.{_import,_register}_scitex_db.

Two behaviours are contracted, matching the figrecipe / scitex_stats
provider pattern:

- **scitex-db present** → ``.db`` and ``.sqlite`` dispatch through the registry to
  ``scitex_db.SQLite3(path, **kwargs)``. ``stx.io.load("foo.db")``
  returns the full wrapper (not a raw ``sqlite3.Connection``) so
  callers reach ``get_rows`` / ``load_array`` / ``save_array`` without
  importing scitex_db directly.

- **scitex-db absent** → both extensions stay unregistered, ``_register_scitex_db``
  reports ``False`` rather than raising, and ``stx.io.load("foo.db")``
  fails loud through the standard "no handler registered" error path
  (the silent-fallback antipattern removed in the scitex-db
  standardization).
"""

import os
import sqlite3

import pytest

import scitex_io
from scitex_io import _optional_providers, _registry
from scitex_io._registry import get_loader, register_loader


@pytest.fixture
def scitex_db():
    provider = pytest.importorskip("scitex_db", reason="scitex-db optional extra")
    scitex_io.list_formats()
    return provider


@pytest.fixture(params=[".db", ".sqlite"])
def isolated_suffix(request):
    suffix = request.param
    registries = (_registry._builtin_loaders, _registry._user_loaders)
    saved = [dict(registry) for registry in registries]
    for registry in registries:
        registry.pop(suffix, None)
    yield suffix
    for registry, original in zip(registries, saved):
        registry.clear()
        registry.update(original)


@pytest.fixture(params=[".db", ".sqlite"])
def empty_db_path(tmp_path, request):
    # Arrange: an on-disk SQLite file with a trivial table so SQLite3
    # has something to open. The connection is opened-and-closed inside
    # the fixture so we only `yield` the path string — `yield` (not
    # `return`) satisfies STX-TQ005 because the fixture body touches a
    # resource-acquiring call (`sqlite3.connect(...)`).
    path = os.path.join(str(tmp_path), f"test{request.param}")
    conn = sqlite3.connect(path)
    conn.execute("CREATE TABLE t (id INTEGER PRIMARY KEY, v REAL)")
    conn.commit()
    conn.close()
    yield path


@pytest.mark.usefixtures("scitex_db")
class TestScitexDbPresent:
    @pytest.mark.parametrize("suffix", [".db", ".sqlite"])
    def test_loader_registered_for_suffix(self, suffix):
        # Arrange
        # Act
        loader = get_loader(suffix)
        # Assert
        assert callable(loader)

    def test_register_scitex_db_returns_true_when_present(self):
        # Arrange
        # Act
        registered = _optional_providers._register_scitex_db()
        # Assert
        assert registered is True

    def test_load_returns_scitex_db_sqlite3_wrapper(self, empty_db_path, scitex_db):
        # Arrange
        # Act
        with scitex_io.load(empty_db_path) as result:
            # Assert
            assert isinstance(result, scitex_db.SQLite3)


class TestGracefulAbsent:
    """scitex-db absent is simulated with a real importer that returns None."""

    def test_register_scitex_db_returns_false_when_importer_yields_none(self):
        # Arrange: a real importer standing in for "package not installed".
        def absent_importer():
            return None

        # Act
        registered = _optional_providers._register_scitex_db(importer=absent_importer)
        # Assert
        assert registered is False

    def test_absent_provider_does_not_register_a_loader(self, isolated_suffix):
        # Arrange
        def absent_importer():
            return None

        # Act
        _optional_providers._register_scitex_db(importer=absent_importer)

        # Assert
        assert get_loader(isolated_suffix) is None


@pytest.mark.usefixtures("scitex_db")
def test_sqlite_provider_preserves_user_loader_priority(isolated_suffix):
    # Arrange
    def load_name(path, **kwargs):
        return os.path.basename(path)

    register_loader(isolated_suffix, load_name)

    # Act
    _optional_providers._register_scitex_db()

    # Assert
    assert get_loader(isolated_suffix) is load_name
