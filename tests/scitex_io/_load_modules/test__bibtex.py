from scitex_io._load_modules._bibtex import _load_bibtex


def test_single_line_and_multi_line_entries_both_parse(tmp_path):
    # Arrange
    bib = tmp_path / "refs.bib"
    bib.write_text(
        "@article{one, title={X}, author={A and B}, year={2020}}\n"
        "@article{two,\n"
        "  title = {The {DNA} of Y},\n"
        "  year = 2021,\n"
        "}\n"
    )
    # Act
    entries = _load_bibtex(str(bib))
    # Assert
    assert [(e["key"], e["fields"]) for e in entries] == [
        ("one", {"title": "X", "author": "A and B", "year": "2020"}),
        ("two", {"title": "The {DNA} of Y", "year": "2021"}),
    ]


# Shaped like arXiv "Export BibTeX citation" output, with title markup that
# real entries carry: protected acronyms, TeX commands, nested groups,
# accented author names and genuinely literal braces.
ARXIV_BIB = r"""@misc{lu2024aiscientist,
      title={The {AI} {Scientist}: Towards Fully Automated Open-Ended Scientific Discovery},
      author={Chris Lu and Cong Lu and Robert Tjarko Lange and Jakob Foerster and Jeff Clune and David Ha},
      year={2024},
      eprint={2408.06292},
      archivePrefix={arXiv},
      primaryClass={cs.AI},
      url={https://arxiv.org/abs/2408.06292},
}

@misc{doe2025xscientist,
      title={{XScientist}: Agentic {DNA} Design with {\em nested {RNA} groups} and literal \{set\} notation},
      author={Jane Doe and Ren{\'e} M{\"u}ller},
      year={2025},
      eprint={2501.01234},
      archivePrefix={arXiv},
      primaryClass={q-bio.BM},
}
"""


def _fields(tmp_path, key):
    bib = tmp_path / "arxiv.bib"
    bib.write_text(ARXIV_BIB, encoding="utf-8")
    return {e["key"]: e["fields"] for e in _load_bibtex(str(bib))}[key]


def test_title_with_two_levels_of_nesting_is_kept_verbatim(tmp_path):
    # Arrange
    expected = (
        r"{XScientist}: Agentic {DNA} Design with {\em nested {RNA} groups}"
        r" and literal \{set\} notation"
    )
    # Act
    fields = _fields(tmp_path, "doe2025xscientist")
    # Assert
    assert fields["title"] == expected


def test_literal_braces_stay_escaped(tmp_path):
    # Arrange
    literal = r"\{set\}"
    # Act
    fields = _fields(tmp_path, "doe2025xscientist")
    # Assert
    assert literal in fields["title"]


def test_accented_author_groups_are_kept(tmp_path):
    # Arrange
    expected = r"Jane Doe and Ren{\'e} M{\"u}ller"
    # Act
    fields = _fields(tmp_path, "doe2025xscientist")
    # Assert
    assert fields["author"] == expected


def test_fields_after_a_deeply_nested_title_still_parse(tmp_path):
    # Arrange
    expected = "q-bio.BM"
    # Act
    fields = _fields(tmp_path, "doe2025xscientist")
    # Assert
    assert fields["primaryclass"] == expected


def test_protected_acronyms_round_trip(tmp_path):
    # Arrange
    expected = (
        "The {AI} {Scientist}: Towards Fully Automated Open-Ended Scientific Discovery"
    )
    # Act
    fields = _fields(tmp_path, "lu2024aiscientist")
    # Assert
    assert fields["title"] == expected


def test_quoted_value_with_inner_braces_parses(tmp_path):
    # Arrange
    bib = tmp_path / "quoted.bib"
    bib.write_text('@article{q, title = "A {"}quoted{"} {DNA} title", year = 2020}\n')
    # Act
    entries = _load_bibtex(str(bib))
    # Assert
    assert entries[0]["fields"] == {
        "title": 'A {"}quoted{"} {DNA} title',
        "year": "2020",
    }


if __name__ == "__main__":
    import os

    import pytest

    pytest.main([os.path.abspath(__file__)])

# --------------------------------------------------------------------------------
# Start of Source Code from: /home/ywatanabe/proj/scitex-code/src/scitex/io/_load_modules/_bibtex.py
# --------------------------------------------------------------------------------
# #!/usr/bin/env python3
# # -*- coding: utf-8 -*-
# # Timestamp: "2025-01-19 14:20:00 (ywatanabe)"
# # File: ./src/scitex/io/_load_modules/_bibtex.py
# # ----------------------------------------
# import os
#
# __FILE__ = __file__
# __DIR__ = os.path.dirname(__FILE__)
# # ----------------------------------------
#
# """
# BibTeX file loading module for SciTeX IO.
#
# This module provides functionality to load and parse .bib files,
# returning structured data that can be used by other SciTeX modules.
# """
#
# import re
# from scitex import logging
# from typing import List, Dict, Any, Optional
# from pathlib import Path
#
# logger = logging.getLogger(__name__)
#
#
# def _load_bibtex(lpath: str, **kwargs) -> List[Dict[str, Any]]:
#     """
#     Load BibTeX file and parse entries.
#
#     Args:
#         lpath: Path to the .bib file
#         **kwargs: Additional arguments
#             - parse_mode: 'full' (default) or 'basic'
#             - encoding: File encoding (default: utf-8)
#
#     Returns:
#         List of dictionaries, each representing a BibTeX entry
#     """
#     parse_mode = kwargs.get("parse_mode", "full")
#     encoding = kwargs.get("encoding", "utf-8")
#
#     try:
#         # Read file content
#         with open(lpath, "r", encoding=encoding) as f:
#             content = f.read()
#
#         # Parse BibTeX entries
#         entries = _parse_bibtex_content(content, parse_mode)
#
#         logger.info(f"Loaded {len(entries)} BibTeX entries from {lpath}")
#         return entries
#
#     except Exception as e:
#         raise ValueError(f"Error loading BibTeX file {lpath}: {str(e)}")
#
#
# def _parse_bibtex_content(
#     content: str, parse_mode: str = "full"
# ) -> List[Dict[str, Any]]:
#     """
#     Parse BibTeX content into structured entries.
#
#     Args:
#         content: BibTeX file content
#         parse_mode: 'full' for complete parsing, 'basic' for minimal parsing
#
#     Returns:
#         List of parsed entries
#     """
#     entries = []
#
#     # Pattern to match BibTeX entries
#     entry_pattern = r"@(\w+)\s*\{\s*([^,]+)\s*,(.*?)\n\s*\}"
#     matches = re.finditer(entry_pattern, content, re.DOTALL | re.IGNORECASE)
#
#     for match in matches:
#         entry_type = match.group(1).lower()
#         entry_key = match.group(2).strip()
#         entry_body = match.group(3)
#
#         # Parse entry fields
#         entry = {"entry_type": entry_type, "key": entry_key, "fields": {}}
#
#         if parse_mode == "full":
#             entry["fields"] = _parse_bibtex_fields(entry_body)
#         else:
#             # Basic parsing - just extract key-value pairs
#             entry["fields"] = _parse_bibtex_fields_basic(entry_body)
#
#         entries.append(entry)
#
#     return entries
#
#
# def _parse_bibtex_fields(body: str) -> Dict[str, str]:
#     """
#     Parse BibTeX entry fields with proper handling of nested braces.
#
#     Args:
#         body: The body of a BibTeX entry
#
#     Returns:
#         Dictionary of field names to values
#     """
#     fields = {}
#
#     # Pattern to match field = value pairs
#     # Handles both {braced} and "quoted" values
#     field_pattern = r'(\w+)\s*=\s*(?:\{([^{}]*(?:\{[^{}]*\}[^{}]*)*)\}|"([^"]*)")'
#
#     for match in re.finditer(field_pattern, body):
#         field_name = match.group(1).lower()
#         # Get value from either braced or quoted group
#         field_value = match.group(2) if match.group(2) is not None else match.group(3)
#
#         # Clean up the value
#         field_value = field_value.strip()
#
#         # Handle special characters
#         field_value = _unescape_bibtex(field_value)
#
#         fields[field_name] = field_value
#
#     return fields
#
#
# def _parse_bibtex_fields_basic(body: str) -> Dict[str, str]:
#     """
#     Basic parsing of BibTeX fields without special character handling.
#
#     Args:
#         body: The body of a BibTeX entry
#
#     Returns:
#         Dictionary of field names to values
#     """
#     fields = {}
#
#     # Simple pattern for basic parsing
#     lines = body.strip().split(",")
#
#     for line in lines:
#         if "=" in line:
#             parts = line.split("=", 1)
#             if len(parts) == 2:
#                 field_name = parts[0].strip().lower()
#                 field_value = parts[1].strip()
#
#                 # Remove surrounding braces or quotes
#                 if field_value.startswith("{") and field_value.endswith("}"):
#                     field_value = field_value[1:-1]
#                 elif field_value.startswith('"') and field_value.endswith('"'):
#                     field_value = field_value[1:-1]
#
#                 fields[field_name] = field_value.strip()
#
#     return fields
#
#
# def _unescape_bibtex(text: str) -> str:
#     """
#     Unescape BibTeX special characters.
#
#     Args:
#         text: BibTeX text with escaped characters
#
#     Returns:
#         Unescaped text
#     """
#     # Common BibTeX escapes
#     replacements = {
#         r"\&": "&",
#         r"\%": "%",
#         r"\$": "$",
#         r"\#": "#",
#         r"\_": "_",
#         r"\{": "{",
#         r"\}": "}",
#         r"~": " ",  # Non-breaking space
#         r"--": "–",  # En dash
#         r"---": "—",  # Em dash
#     }
#
#     for escaped, unescaped in replacements.items():
#         text = text.replace(escaped, unescaped)
#
#     return text
#
#
# # Convenience function for loading BibTeX
# def load_bibtex(filepath: str, **kwargs) -> List[Dict[str, Any]]:
#     """
#     Load and parse a BibTeX file.
#
#     Args:
#         filepath: Path to the .bib file
#         **kwargs: Additional arguments passed to _load_bibtex
#
#     Returns:
#         List of parsed BibTeX entries
#     """
#     return _load_bibtex(filepath, **kwargs)
#
#
# # EOF

# --------------------------------------------------------------------------------
# End of Source Code from: /home/ywatanabe/proj/scitex-code/src/scitex/io/_load_modules/_bibtex.py
# --------------------------------------------------------------------------------
