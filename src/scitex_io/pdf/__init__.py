#!/usr/bin/env python3
"""Helpers for reading PDF files and recognizing caption labels."""

import re

__all__ = ["match_caption"]

# A caption starts with its label and number and then a separator; "Table 3
# lists ..." is a sentence that begins with a cross-reference, not a caption.
# So is "Figure 2.5 shows ...": no separator stands before a digit.
_CAPTION = re.compile(
    r"^\s*(?P<kind>Figure|Fig\.?|Table|図|表)\s*S?\d+(?:\.\d+)*[a-z]?\s*(?:[.:|–—-](?!\d)|\s*$)",
    re.IGNORECASE,
)


def match_caption(line: str):
    """Match the label at the start of a caption, such as ``Figure 2.``.

    Parameters
    ----------
    line : str
        One line of text.

    Returns
    -------
    re.Match or None
        ``match["kind"]`` is the word, such as ``Figure``, ``Fig.`` or ``Table``.
    """
    return _CAPTION.match(line)


# EOF
