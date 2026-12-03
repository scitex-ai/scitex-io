#!/usr/bin/env python3
"""scitex-io's lint rules fire without the ``scitex`` umbrella.

The rules used to carry ``requires="scitex"``, so the scitex-dev engine
dropped every IO/PA finding unless ``import scitex`` succeeded. A standalone
``pip install scitex-io`` therefore got no IO lint. These tests pin the fix:
no rule consults the umbrella, and a real file linted in a fresh interpreter
where ``import scitex`` is impossible still gets the IO findings.
"""

import json
import subprocess
import sys
import textwrap
from pathlib import Path

import pytest

import scitex_io
from scitex_io._linter.plugin import get_plugin

# The source tree under test (the worktree's src/, via PYTHONPATH), so the
# child interpreter lints with THIS code, not an installed copy.
_SRC_ROOT = str(Path(scitex_io.__file__).resolve().parent.parent)

_SAMPLE = textwrap.dedent(
    """\
    import json
    import numpy as np

    arr = np.zeros(3)
    np.save("./out.npy", arr)
    with open("./out.json", "w") as f:
        json.dump({"a": 1}, f)
    """
)

# Runs under `python -I` (ignores PYTHONPATH / user site). A meta-path finder
# placed first makes `import scitex` (and any `scitex.*`) raise, exactly as
# in an environment where the umbrella is not installed.
_CHILD = textwrap.dedent(
    """\
    import json
    import sys


    class _NoUmbrella:
        def find_spec(self, name, path=None, target=None):
            if name == "scitex" or name.startswith("scitex."):
                raise ModuleNotFoundError(f"No module named {name!r}", name=name)
            return None


    def main():
        src_root, target = sys.argv[1], sys.argv[2]
        sys.path.insert(0, src_root)
        sys.meta_path.insert(0, _NoUmbrella())
        try:
            import scitex  # noqa: F401
            umbrella_importable = True
        except ImportError:
            umbrella_importable = False
        import scitex_io
        from scitex_dev.linter import _packages
        from scitex_dev.linter._dispatch import lint_file

        _packages.reset()
        print(json.dumps({
            "umbrella_importable": umbrella_importable,
            "engine_sees_umbrella": _packages.detect()["scitex"],
            "scitex_io_file": scitex_io.__file__,
            "ids": sorted({i.rule.id for i in lint_file(target)}),
        }))


    if __name__ == "__main__":
        main()
    """
)


def test_no_plugin_rule_requires_the_umbrella():
    # Arrange
    rules = get_plugin()["rules"]
    # Act
    gated = {r.id: r.requires for r in rules if r.requires}
    # Assert
    assert gated == {}


@pytest.fixture(scope="module")
def no_umbrella_run(tmp_path_factory):
    """Lint a real file in a child interpreter where `import scitex` fails."""
    tmp = tmp_path_factory.mktemp("no_umbrella")
    target = tmp / "analysis.py"
    target.write_text(_SAMPLE)
    child = tmp / "child.py"
    child.write_text(_CHILD)
    proc = subprocess.run(
        [sys.executable, "-I", str(child), _SRC_ROOT, str(target)],
        capture_output=True,
        text=True,
        timeout=120,
        cwd=tmp,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"child interpreter failed:\n{proc.stderr}")
    return json.loads(proc.stdout.strip().splitlines()[-1])


def test_child_cannot_import_the_umbrella(no_umbrella_run):
    # Arrange
    # Act
    importable = no_umbrella_run["umbrella_importable"]
    # Assert
    assert importable is False


def test_engine_reports_the_umbrella_unavailable(no_umbrella_run):
    # Arrange
    # Act
    seen = no_umbrella_run["engine_sees_umbrella"]
    # Assert
    assert seen is False


def test_child_lints_with_the_source_under_test(no_umbrella_run):
    # Arrange
    # Act
    loaded_from = no_umbrella_run["scitex_io_file"]
    # Assert
    assert loaded_from.startswith(_SRC_ROOT)


def test_io_rules_fire_without_the_umbrella(no_umbrella_run):
    # Arrange
    expected = {"STX-IO001", "STX-IO006"}
    # Act
    ids = set(no_umbrella_run["ids"])
    # Assert
    assert expected <= ids


# EOF
