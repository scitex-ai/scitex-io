"""Check that the bundled HTML pages have the files they name."""

import re
from pathlib import Path

import pytest

HTML = Path(__file__).resolve().parents[2] / "src/scitex_io/_sphinx_html"
PAGES = sorted(HTML.rglob("*.html"))


@pytest.mark.parametrize("page", PAGES, ids=lambda p: p.relative_to(HTML).as_posix())
def test_page_has_its_pictures_styles_and_scripts(page):
    # Arrange
    text = page.read_text(encoding="utf-8")
    named = re.findall(r'<(?:img|script|link)\b[^>]*?\b(?:src|href)="([^"?#]+)', text)
    # Act
    missing = {
        name
        for name in named
        if not re.match(r"[a-z]+:|//", name) and not (page.parent / name).exists()
    }
    # Assert
    assert missing == set()


def test_there_are_pages_to_check():
    # Arrange
    # Act
    names = {page.name for page in PAGES}
    # Assert
    assert {"index.html", "quickstart.html", "examples.html"} <= names
