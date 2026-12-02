"""Shared setup for the scitex-io linter-plugin tests.

Every IO/PA rule this plugin declares carries ``requires="scitex"``: the
scitex-dev engine only emits it where the ``scitex`` umbrella (the
``stx.io`` the suggestion names) is importable. That gate belongs to the
engine and is tested there. These tests check what scitex-io owns, the
call-to-rule DETECTION, so they must not depend on whether the umbrella
happens to be installed in the test environment (CI's ``.[all,dev]`` no
longer pulls it in transitively, which silently turned every detection
test into an assertion about the environment).

The engine's own testing seam is used: its package-availability cache
(``scitex_dev.linter._packages``, documented "reset() for testing") is
filled with the umbrella marked available, and reset afterwards.
"""

from __future__ import annotations

import pytest


@pytest.fixture(autouse=True)
def scitex_umbrella_available():
    """Satisfy the ``requires="scitex"`` gate for detection tests."""
    from scitex_dev.linter import _packages

    _packages.reset()
    detected = dict(_packages.detect())
    _packages._cache = {**detected, "scitex": True}
    yield
    _packages.reset()


# EOF
