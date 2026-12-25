#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# Timestamp: "2025-07-15 09:27:36 (ywatanabe)"
# File: /ssh:sp:/home/ywatanabe/proj/scitex_repo/src/scitex/io/_load_modules/_txt.py
# ----------------------------------------
import os
__FILE__ = __file__
__DIR__ = os.path.dirname(__FILE__)
# ----------------------------------------

import warnings

# # UnicodeDecodeError: 'utf-8' codec can't decode byte 0x8a in position 30173: invalid start byte
# def _load_txt(lpath, **kwargs):
#     """Load text file and return non-empty lines."""
#     SUPPORTED_EXTENSIONS = (".txt", ".log", ".event", ".py", ".sh", "")
#     try:
#         if not lpath.endswith(SUPPORTED_EXTENSIONS):
#             warnings.warn(
#                 f"File must have supported extensions: {SUPPORTED_EXTENSIONS}"
#             )

#         # Try UTF-8 first (most common)
#         try:
#             with open(lpath, "r", encoding="utf-8") as f:
#                 return [
#                     line.strip()
#                     for line in f.read().splitlines()
#                     if line.strip()
#                 ]
#         except UnicodeDecodeError:
#             # Fallback to system default encoding
#             with open(lpath, "r") as f:
#                 return [
#                     line.strip()
#                     for line in f.read().splitlines()
#                     if line.strip()
#                 ]


#     except (ValueError, FileNotFoundError) as e:
#         raise ValueError(f"Error loading file {lpath}: {str(e)}")
# Removed duplicate function - see main _load_txt below


# def _load_txt(lpath, strip=False, as_lines=False):
#     """
#     Load text file and return its content.
#     - Warn if extension is unexpected.
#     - Try UTF-8 first, then default encoding.
#     - If strip=True, strip whitespace.
#     - If as_lines=True, return list of lines (backward compatibility).
#     """
#     if not lpath.endswith((".txt", ".log", ".event", ".py", ".sh")):
#         warnings.warn(f"Unexpected extension for file: {lpath}")

#     try:
#         with open(lpath, "r", encoding="utf-8") as file:
#             content = file.read()
#     except UnicodeDecodeError:
#         # Fallback: try to detect correct encoding
#         encoding = _check_encoding(lpath)
#         with open(lpath, "r", encoding=encoding) as file:
#             content = file.read()

#     # For backward compatibility, check if as_lines parameter or legacy behavior needed
#     if as_lines:
#         raw_lines = content.splitlines()
#         if strip:
#             return [line.strip() for line in raw_lines if line.strip()]
#         return [line for line in raw_lines if line.strip()]

#     # Default: return full content (possibly stripped)
#     if strip:
#         return content.strip()

#     return content


def _load_txt(lpath, strip=True, as_lines=True, encoding=None):
    """
    Load text file and return its content.
    - Warn if extension is unexpected.
    - Without ``encoding``, try UTF-8, then Shift-JIS (cp932), EUC-JP and Latin-1;
      a warning names the encoding when it is not UTF-8.
    - If strip=True, strip whitespace from each line.
    - If as_lines=True, return list of lines.
    """
    # Convert Path object to string if needed
    from pathlib import Path
    if isinstance(lpath, Path):
        lpath = str(lpath)

    if not lpath.endswith((".txt", ".log", ".event", ".py", ".sh", ".tex", ".bib")):
        warnings.warn(f"Unexpected extension for file: {lpath}")

    if encoding is None:
        encoding = _check_encoding(lpath)
        if encoding != "utf-8":
            warnings.warn(
                f"{lpath} is not UTF-8; read as {encoding}. "
                "Give encoding= if that is wrong."
            )
    with open(lpath, "r", encoding=encoding) as file:
        content = file.read()

    if as_lines:
        raw_lines = content.splitlines()
        if strip:
            return [line.strip() for line in raw_lines if line.strip()]
        return [line for line in raw_lines if line]

    if strip:
        return content.strip()
    return content


def _check_encoding(file_path):
    """Find the encoding of a text file by trying the common ones."""
    with open(file_path, "rb") as f:
        raw = f.read()

    for encoding in ("utf-8", "cp932", "euc_jp"):
        try:
            text = raw.decode(encoding)
        except UnicodeDecodeError:
            continue
        if encoding == "utf-8" or _looks_japanese(text):
            return encoding
    return "latin1"  # accepts every byte


def _looks_japanese(text):
    """Whether text decoded as Japanese can be meant.

    Western text can be valid Shift-JIS, but then gives single kanji between
    ASCII letters; EUC-JP read as Shift-JIS gives half-width katakana.
    """
    wide = [ord(c) > 127 for c in text]
    half_width = sum("\uff61" <= c <= "\uff9f" for c in text)
    in_a_row = sum(a and b for a, b in zip(wide, wide[1:]))
    return 2 * half_width <= sum(wide) and 2 * in_a_row >= sum(wide)


# def _check_encoding(file_path):
#     """
#     Check the encoding of a given file.

#     This function attempts to read the file with different encodings
#     to determine the correct one.

#     Parameters:
#     -----------
#     file_path : str
#         The path to the file to check.

#     Returns:
#     --------
#     str
#         The detected encoding of the file.

#     Raises:
#     -------
#     IOError
#         If the file cannot be read or the encoding cannot be determined.
#     """
#     import chardet

#     with open(file_path, "rb") as file:
#         raw_data = file.read()

#     result = chardet.detect(raw_data)
#     return result["encoding"]

# EOF
