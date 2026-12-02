#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# Timestamp: "2025-01-19 14:20:00 (ywatanabe)"
# File: ./src/scitex/io/_load_modules/_bibtex.py
# ----------------------------------------
import os

__FILE__ = __file__
__DIR__ = os.path.dirname(__FILE__)
# ----------------------------------------

"""
BibTeX file loading module for SciTeX IO.

This module provides functionality to load and parse .bib files,
returning structured data that can be used by other SciTeX modules.
"""

import re
from typing import Any, Dict, List

import scitex_logging as slogging

logger = slogging.getLogger(__name__)


def _load_bibtex(lpath: str, **kwargs) -> List[Dict[str, Any]]:
    """
    Load BibTeX file and parse entries.

    Args:
        lpath: Path to the .bib file
        **kwargs: Additional arguments
            - parse_mode: 'full' (default) or 'basic'
            - encoding: File encoding (default: utf-8)

    Returns:
        List of dictionaries, each representing a BibTeX entry
    """
    parse_mode = kwargs.get("parse_mode", "full")
    encoding = kwargs.get("encoding", "utf-8")

    try:
        # Read file content
        with open(lpath, "r", encoding=encoding) as f:
            content = f.read()

        # Parse BibTeX entries
        entries = _parse_bibtex_content(content, parse_mode)

        logger.info(f"Loaded {len(entries)} BibTeX entries from {lpath}")
        return entries

    except Exception as e:
        raise ValueError(f"Error loading BibTeX file {lpath}: {str(e)}")


def _parse_bibtex_content(
    content: str, parse_mode: str = "full"
) -> List[Dict[str, Any]]:
    """
    Parse BibTeX content into structured entries.

    Args:
        content: BibTeX file content
        parse_mode: 'full' for complete parsing, 'basic' for minimal parsing

    Returns:
        List of parsed entries
    """
    entries = []

    for entry_type, entry_key, entry_body in _iter_bibtex_entries(content):
        # Parse entry fields
        entry = {"entry_type": entry_type, "key": entry_key, "fields": {}}

        if parse_mode == "full":
            entry["fields"] = _parse_bibtex_fields(entry_body)
        else:
            # Basic parsing - just extract key-value pairs
            entry["fields"] = _parse_bibtex_fields_basic(entry_body)

        entries.append(entry)

    return entries


_ENTRY_START = re.compile(r"@(\w+)\s*\{")
_NON_ENTRY_TYPES = {"comment", "string", "preamble"}


def _iter_bibtex_entries(content: str):
    """Yield (entry_type, key, body) for each entry by matching braces.

    Matching braces, not a closing-brace-on-its-own-line regex, is what lets
    a single-line entry parse the same as a multi-line one.
    """
    pos = 0
    while True:
        match = _ENTRY_START.search(content, pos)
        if match is None:
            return
        start = match.end()
        depth = 1
        i = start
        while i < len(content) and depth:
            char = content[i]
            if char == "\\":
                i += 2
                continue
            if char == "{":
                depth += 1
            elif char == "}":
                depth -= 1
            i += 1
        if depth:
            return
        pos = i
        entry_type = match.group(1).lower()
        inner = content[start : i - 1]
        if entry_type in _NON_ENTRY_TYPES or "," not in inner:
            continue
        entry_key, entry_body = inner.split(",", 1)
        yield entry_type, entry_key.strip(), entry_body


def _parse_bibtex_fields(body: str) -> Dict[str, str]:
    """
    Parse BibTeX entry fields with proper handling of nested braces.

    Args:
        body: The body of a BibTeX entry

    Returns:
        Dictionary of field names to values
    """
    fields = {}
    pos = 0
    while True:
        match = _FIELD_START.search(body, pos)
        if match is None:
            return fields
        start = match.end()
        opener = body[start] if start < len(body) else ""
        if opener == "{":
            end = _match_closing_brace(body, start + 1)
            if end is None:
                # Unbalanced value: stop rather than guess where it ends.
                return fields
            field_value = body[start + 1 : end]
            pos = end + 1
        elif opener == '"':
            end = _match_closing_quote(body, start + 1)
            if end is None:
                return fields
            field_value = body[start + 1 : end]
            pos = end + 1
        else:
            bare = _BARE_VALUE.match(body, start)
            if bare is None:
                pos = start
                continue
            field_value = bare.group()
            pos = bare.end()

        # Clean up the value and handle special characters
        fields[match.group(1).lower()] = _unescape_bibtex(field_value.strip())


_FIELD_START = re.compile(r"(\w+)\s*=\s*")
_BARE_VALUE = re.compile(r"[\w.:/-]+")


def _match_closing_brace(text: str, i: int):
    """Return the index of the brace closing the group opened before ``i``.

    Counts nesting to any depth; a backslash escapes the next character, so
    ``\\{`` and ``\\}`` are literal braces that do not change the depth.
    """
    depth = 1
    while i < len(text):
        char = text[i]
        if char == "\\":
            i += 2
            continue
        if char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
            if depth == 0:
                return i
        i += 1
    return None


def _match_closing_quote(text: str, i: int):
    """Return the index of the ``"`` closing a quoted value (braces may hide one)."""
    depth = 0
    while i < len(text):
        char = text[i]
        if char == "\\":
            i += 2
            continue
        if char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
        elif char == '"' and depth == 0:
            return i
        i += 1
    return None


def _parse_bibtex_fields_basic(body: str) -> Dict[str, str]:
    """
    Basic parsing of BibTeX fields without special character handling.

    Args:
        body: The body of a BibTeX entry

    Returns:
        Dictionary of field names to values
    """
    fields = {}

    # Simple pattern for basic parsing
    lines = body.strip().split(",")

    for line in lines:
        if "=" in line:
            parts = line.split("=", 1)
            if len(parts) == 2:
                field_name = parts[0].strip().lower()
                field_value = parts[1].strip()

                # Remove surrounding braces or quotes
                if field_value.startswith("{") and field_value.endswith("}"):
                    field_value = field_value[1:-1]
                elif field_value.startswith('"') and field_value.endswith('"'):
                    field_value = field_value[1:-1]

                fields[field_name] = field_value.strip()

    return fields


def _unescape_bibtex(text: str) -> str:
    """
    Unescape BibTeX special characters.

    Args:
        text: BibTeX text with escaped characters

    Returns:
        Unescaped text
    """
    # Common BibTeX escapes. \{ and \} are deliberately NOT unescaped: a bare
    # brace is a BibTeX grouping brace, so turning a literal \{ into { would
    # change its meaning. Braces stay as BibTeX source, like {DNA} does.
    replacements = {
        r"\&": "&",
        r"\%": "%",
        r"\$": "$",
        r"\#": "#",
        r"\_": "_",
        r"~": " ",  # Non-breaking space
        r"--": "–",  # En dash
        r"---": "—",  # Em dash
    }

    for escaped, unescaped in replacements.items():
        text = text.replace(escaped, unescaped)

    return text


# Convenience function for loading BibTeX
def load_bibtex(filepath: str, **kwargs) -> List[Dict[str, Any]]:
    """
    Load and parse a BibTeX file.

    Args:
        filepath: Path to the .bib file
        **kwargs: Additional arguments passed to _load_bibtex

    Returns:
        List of parsed BibTeX entries
    """
    return _load_bibtex(filepath, **kwargs)


# EOF
