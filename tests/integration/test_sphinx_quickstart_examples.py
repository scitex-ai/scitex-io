"""Check that the shipped Quick Start runs as written."""

import os
import re
import subprocess
import sys
from html import unescape
from pathlib import Path
from textwrap import dedent

import pytest

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture(
    params=[
        ("Save and Load", "save-and-load"),
        ("Custom Format Registration", "custom-format-registration"),
    ],
    ids=["save-and-load", "custom-format-registration"],
)
def quickstart_snippets(request):
    heading, anchor = request.param
    rst = (ROOT / "docs/sphinx/quickstart.rst").read_text(encoding="utf-8")
    html = (ROOT / "src/scitex_io/_sphinx_html/quickstart.html").read_text(
        encoding="utf-8"
    )
    source = rst.split(f"\n{heading}\n", 1)[1]
    code = re.search(r"\.\. code-block:: python\n\n((?:   [^\n]*\n|\n)+)", source)[1]
    section = html.split(f'<section id="{anchor}">', 1)[1].split("</section>", 1)[0]
    rendered = unescape(
        re.sub(r"<[^>]+>", "", re.search(r"<pre>(.*?)</pre>", section, re.S)[1])
    )
    return dedent(code).strip(), rendered.strip()


def test_bundled_quickstart_matches_source(quickstart_snippets):
    # Arrange
    source, rendered = quickstart_snippets
    # Act
    matches = rendered == source
    # Assert
    assert matches


def test_bundled_quickstart_runs_from_another_directory(tmp_path, quickstart_snippets):
    # Arrange
    _, rendered = quickstart_snippets
    scripts = tmp_path / "scripts"
    scripts.mkdir()
    script = scripts / "quickstart.py"
    script.write_text(rendered, encoding="utf-8")
    env = {
        **os.environ,
        "SCITEX_CLEW_CAPTURE": "0",
        "SCITEX_DIR": str(tmp_path / "state"),
    }
    # Act
    result = subprocess.run(
        [sys.executable, str(script)],
        cwd=tmp_path,
        env=env,
        capture_output=True,
        text=True,
        timeout=15,
    )
    # Assert
    assert result.returncode == 0, result.stdout + result.stderr
