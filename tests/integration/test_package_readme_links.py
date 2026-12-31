"""Check rendered package README references outside a Git checkout page."""

from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit

import markdown

README = Path(__file__).resolve().parents[2] / "README.md"


class _References(HTMLParser):
    def __init__(self):
        super().__init__()
        self.urls = []

    def handle_starttag(self, tag, attrs):
        self.urls.extend(
            value for key, value in attrs if key in {"href", "src"} and value
        )


def test_readme_links_and_images_do_not_require_a_checkout_base():
    # Arrange
    parser = _References()
    source = README.read_text(encoding="utf-8")
    # Include Markdown links inside the collapsible examples in the check.
    source = source.replace("<details>", '<details markdown="1">')
    # Act
    parser.feed(markdown.markdown(source, extensions=["fenced_code", "md_in_html"]))
    relative = [
        url
        for url in parser.urls
        if not urlsplit(url).scheme and not url.startswith("#")
    ]
    # Assert
    assert relative == []
