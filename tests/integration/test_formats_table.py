"""The table of formats in the documentation says what save() and load() can do."""

import re
from pathlib import Path

import pytest

from scitex_io import list_formats

PAGE = Path(__file__).resolve().parents[2] / "docs/sphinx/formats.rst"
# Not in the registry: save() and load() see to these themselves, or a provider does.
ELSEWHERE = {".pkl.gz", ".db", ".sqlite"}


def _endings(text):
    return set(re.findall(r"``(\.[a-z0-9.]+)``", text))


def _documented(column):
    """Endings with a "Yes" in ``column`` (2: save, 3: load), and all endings."""
    table = PAGE.read_text(encoding="utf-8").split("\n   * - ")[2:]
    yes, every = set(), set()
    for row in table:
        cells = row.split("\n\n")[0].split("\n     - ")
        endings, answer = _endings(cells[1]), cells[column]
        every |= endings
        if answer.endswith(" only"):
            yes |= _endings(answer)
        elif answer.startswith("Yes"):
            yes |= endings - (_endings(answer) if "not" in answer else set())
    return yes - ELSEWHERE, every - ELSEWHERE


@pytest.mark.parametrize(("column", "kind"), [(2, "save"), (3, "load")])
def test_the_table_names_what_the_program_can_do(column, kind):
    # Arrange
    formats = list_formats()[kind]
    known = set(formats["builtin"])
    # Act
    yes, every = _documented(column)
    # Assert
    assert yes == known & every
