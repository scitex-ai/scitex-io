"""Public save and load of BibTeX entries with no fields."""

import pytest

from scitex_io import load, save


def test_save_and_load_fieldless_entry(tmp_path):
    # Arrange
    entry = {"entry_type": "misc", "key": "sample", "fields": {}}

    # Act
    path = save(entry, tmp_path / "references.bib", add_header=False)
    result = load(path)

    # Assert
    assert result == [entry]


def test_save_fieldless_entry_keeps_key_separator(tmp_path):
    # Arrange
    entry = {"entry_type": "misc", "key": "sample", "fields": {}}
    path = tmp_path / "references.bib"

    # Act
    save(entry, path, add_header=False)

    # Assert
    assert path.read_text(encoding="utf-8") == "@misc{sample,\n}\n"


@pytest.mark.parametrize("parse_mode", ["basic", "full"])
def test_load_legacy_fieldless_entry_among_references(tmp_path, parse_mode):
    # Arrange
    path = tmp_path / "legacy.bib"
    path.write_text(
        "@comment{ignored}\n@misc{sample-1\n}\n@misc{sample(3)=v1\n}\n"
        '@misc{bad key}\n@string{journal = "Example"}\n'
        "@misc{bad = field}\n@article{sample-2, title = {Example}}\n",
        encoding="utf-8",
    )

    # Act
    entries = load(path, parse_mode=parse_mode)

    # Assert
    assert entries == [
        {"entry_type": "misc", "key": "sample-1", "fields": {}},
        {"entry_type": "misc", "key": "sample(3)=v1", "fields": {}},
        {"entry_type": "article", "key": "sample-2", "fields": {"title": "Example"}},
    ]
