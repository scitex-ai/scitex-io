#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# Time-stamp: "2024-11-14 07:41:37 (ywatanabe)"
# File: ./scitex_repo/src/scitex/io/_load_modules/_yaml.py

import re
import warnings
from collections.abc import Mapping

import yaml
from ruamel.yaml import YAML
from ruamel.yaml.error import YAMLError
from ruamel.yaml.nodes import MappingNode, ScalarNode, SequenceNode

# YAML 1.1 reads these words as true / false when they stand without quotes;
# YAML 1.2 reads them as text.
OLD_BOOLEANS = {"yes", "no", "on", "off"}
_OLD_BOOLEAN_WORD = re.compile(r"\b(yes|no|on|off)\b", re.IGNORECASE)


def _load_yaml(lpath, lower=False):
    """Load YAML, optionally lowercasing top-level string keys.

    Read as YAML 1.2, by the library that writes it. An unquoted ``yes``,
    ``no``, ``on`` or ``off`` is text; one warning per file names each of them.

    Extension validation is handled by load() function, not here.
    This allows loading files without extensions when ext='yaml' is specified.
    """
    with open(lpath, encoding="utf-8") as f:
        text = f.read()
    try:
        obj = YAML(typ="safe").load(text)
    except YAMLError as e:
        # Callers catch the error class of PyYAML, which read these files before.
        raise yaml.YAMLError(f"{lpath}: {e}") from e

    if _OLD_BOOLEAN_WORD.search(text):
        places = _find_old_booleans(YAML(typ="safe", pure=True).compose(text))
        if places:
            warnings.warn(
                f"{lpath}: {'; '.join(places)}. Read as text now; write true or false.",
                stacklevel=2,
            )

    if lower and isinstance(obj, Mapping):
        lowered = {}
        original_keys = {}
        for key, value in obj.items():
            name = key.lower() if isinstance(key, str) else key
            if name in original_keys:
                raise yaml.YAMLError(
                    f"{lpath}: keys {original_keys[name]!r} and {key!r} "
                    f"both become {name!r} when lowercased"
                )
            original_keys[name] = key
            lowered[name] = value
        return lowered
    return obj


def find_words_for_flags(lpath):
    """List "line N, key K: word" where an unquoted yes / no / on / off is the value of a key.

    ``FLAG: no`` is text, and ``if FLAG:`` takes any text for true. A word in a
    list, or as a key, is not listed.
    """
    with open(lpath, encoding="utf-8") as f:
        text = f.read()
    if not _OLD_BOOLEAN_WORD.search(text):
        return []
    root = YAML(typ="safe", pure=True).compose(text)
    return _find_old_booleans(root, only_values=True)


def _find_old_booleans(root, only_values=False):
    """List "line N, key K: word" for unquoted yes / no / on / off."""
    places = []
    seen = set()

    def visit(node, key, is_value=False):
        if node is None or id(node) in seen:
            return
        seen.add(id(node))
        if isinstance(node, MappingNode):
            for key_node, value_node in node.value:
                name = str(key_node.value)
                name = f"{key}.{name}" if key else name
                visit(key_node, name)
                visit(value_node, name, is_value=True)
        elif isinstance(node, SequenceNode):
            for i, item in enumerate(node.value):
                visit(item, f"{key}[{i}]")
        elif isinstance(node, ScalarNode):
            if only_values and not is_value:
                return
            if not node.style and node.value.lower() in OLD_BOOLEANS:
                line = node.start_mark.line + 1
                places.append(f"line {line}, key {key!r}: {node.value}")

    visit(root, "")
    return places


# EOF
