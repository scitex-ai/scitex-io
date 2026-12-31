#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""List what ``load`` reads differently since scitex-io 0.12.0.

The new reading is asked from the loaders of this package. The old reading, that
of 0.11.1 and earlier, follows from a few rules. It was compared with the real 0.9.1
and 0.11.1, which read all these files in the same way:

- YAML was read by ``yaml.safe_load``, which is YAML 1.1.
- In CSV, TSV and Excel the words in ``OLD_MISSING_WORDS`` were missing values.
- In CSV every column whose title begins with "Unnamed" was left out; pandas gives
  such a title to a column that has none.
- A text file that is not UTF-8 was read as Latin-1.

Files are only read: nothing is written, run or unpickled.
"""

import codecs
import csv
import io
import os
import re
import stat
import warnings
from collections import Counter
from pathlib import Path

DEFAULT_MAX_MB = 10
ROWS_PER_CHUNK = 100_000

# What pandas takes for missing by default, without the three that still are:
# the empty cell, NaN and nan.
OLD_MISSING_WORDS = (
    "#N/A,#N/A N/A,#NA,-1.#IND,-1.#QNAN,-NaN,-nan,1.#IND,1.#QNAN,<NA>,N/A,NA,NULL,"
    "None,n/a,null"
).split(",")
STILL_MISSING = ["", "NaN", "nan"]

YAML_EXTS = {"yaml", "yml"}
EXCEL_EXTS = {"xls", "xlsx", "xlsm", "xlsb"}
TABLE_EXTS = {"csv", "tsv"} | EXCEL_EXTS
HDF5_EXTS = {"h5", "hdf5"}
OLD_EXCEL_START = bytes.fromhex("d0cf11e0a1b11ae1")  # .xls, also under another name
# The files that 0.11.1 read as text; "" is a name without extension.
TEXT_EXTS = set(
    " txt tex log mmd dot gv def cfg ini toml sh bash zsh rst py css js event".split(
        " "
    )
)

SKIPPED_FOLDERS = {
    ".git", ".github", ".gitlab", ".hg", ".svn", ".venv", "venv", ".tox", ".nox",
    ".eggs", "node_modules", "site-packages", "__pycache__", ".ipynb_checkpoints",
    ".mypy_cache", ".pytest_cache", ".ruff_cache",
}  # fmt: skip

NOT_VISIBLE = [
    "text or dates missing in HDF5 files",
    "HDF5 files that kept an older result",
    "row names missing in a saved table",
    "columns lost because two had the same name",
    'the order in which load("f*.csv") gave its files',
    "debug runs of load_configs",
    "files read with options such as sep=",
    "data changed in memory and loaded again in one run, before 0.11.1",
]

ENCODING_NAMES = {"cp932": "Shift-JIS", "euc_jp": "EUC-JP"}


def list_reading_changes(paths, max_mb=DEFAULT_MAX_MB, count_only=False):
    """List the places that ``load`` reads differently since scitex-io 0.12.0.

    Compares ``load(file)`` without options as it is now with 0.11.1 and earlier,
    for YAML, CSV, TSV, Excel and text files. Also lists table cells that hold only
    a few values of a long array, such as ``[0. 1. 2. ... 1998. 1999.]``. Only reads.

    Parameters
    ----------
    paths : str, Path or list of them
        Folders or files. Links that lead out of a folder are not followed.
    max_mb : float
        YAML, Excel and non-UTF-8 text files above this size (in MB) are left out
        and listed in ``not_checked``. CSV and TSV files of any size are read.
    count_only : bool
        Return numbers only. No file, folder, key, column or value is named in the
        result, in a warning or in an error, so that they can be shown to somebody
        who may not see the files.

    Returns
    -------
    dict
        ``changes``: list of dicts with ``file``, ``kind``, ``line``, ``place``,
        ``old``, ``new``, ``count`` and ``message``;
        ``n_checked``: number of files compared;
        ``not_checked``: list of dicts with ``file``, ``kind`` and ``reason``;
        ``skipped_folders``: folders that were not entered;
        ``hdf5_files``: files that may lack data, which cannot be seen in them;
        ``not_visible``: what this function cannot find.
        With ``count_only``: ``n_checked``, ``n_changed`` (files with a change),
        ``n_changes`` (places), ``changes_by_kind``, ``not_checked_by_kind``,
        ``n_skipped_folders``, ``n_hdf5_files`` and ``not_visible``.

    Examples
    --------
    >>> result = list_reading_changes("./data")          # doctest: +SKIP
    >>> [c["message"] for c in result["changes"]]        # doctest: +SKIP
    ["was false, is text 'NO'"]
    """
    if isinstance(paths, (str, os.PathLike)):
        paths = [paths]
    if not count_only:
        return _list_changes(paths, max_mb)
    # Raised outside of `except`, so that the first error, which may name a file, is
    # not kept in the new one.
    result, error = _try(lambda: _list_changes(paths, max_mb))
    if isinstance(error, FileNotFoundError):
        raise FileNotFoundError("One of the given files or folders does not exist")
    if error:
        raise RuntimeError(f"Counting stopped with an error: {type(error).__name__}")
    return _count_changes(result)


def _count_changes(result):
    """The numbers in ``result``, without any name or value from the files."""
    changes = result["changes"]
    return {
        "n_checked": result["n_checked"],
        "n_changed": len({change["file"] for change in changes}),
        "n_changes": len(changes),
        "changes_by_kind": dict(Counter(change["kind"] for change in changes)),
        "not_checked_by_kind": dict(Counter(x["kind"] for x in result["not_checked"])),
        "n_skipped_folders": len(result["skipped_folders"]),
        "n_hdf5_files": len(result["hdf5_files"]),
        "not_visible": result["not_visible"],
    }


def _list_changes(paths, max_mb):
    result = {
        "changes": [],
        "n_checked": 0,
        "not_checked": [],
        "skipped_folders": [],
        "hdf5_files": [],
        "not_visible": list(NOT_VISIBLE),
    }
    for path in _find_files(paths, result):
        ext = path.name.rsplit(".", 1)[1] if "." in path.name else ""
        if ext.lower() in HDF5_EXTS:
            result["hdf5_files"].append(str(path))
            continue
        find_changes = _get_finder(ext.lower())
        if find_changes is None:
            continue
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                if ext != ext.lower() and ext.lower() in TABLE_EXTS:
                    raise _NotChecked(
                        "extension in capital letters",
                        f"load takes only .{ext.lower()}, not .{ext}",
                    )
                changes = find_changes(path, max_mb) if path.stat().st_size else []
        except Exception as error:
            reason = str(error).strip() or type(error).__name__
            if not isinstance(error, _NotChecked):
                reason = f"cannot be read: {reason}"
            _add_not_checked(result, path, _get_error_kind(error), reason)
            continue
        result["n_checked"] += 1
        result["changes"] += [{"file": str(path), **change} for change in changes]
    return result


class _NotChecked(Exception):
    """A file is left out; the message says why, the kind says it without names."""

    def __init__(self, kind, message):
        super().__init__(message)
        self.kind = kind


def _get_error_kind(error):
    if isinstance(error, _NotChecked):
        return error.kind
    if isinstance(error, UnicodeDecodeError):
        return "not UTF-8"
    if isinstance(error, PermissionError):
        return "no permission"
    if isinstance(error, ImportError):
        return "library missing"
    return "load cannot read it"


def _add_not_checked(result, path, kind, reason):
    result["not_checked"].append({"file": str(path), "kind": kind, "reason": reason})


def _find_files(paths, result):
    """Yield every file once, in order, without following links out of a folder."""
    paths = [Path(path) for path in paths]
    for top in paths:
        if not os.path.exists(top):
            raise FileNotFoundError(f"No such file or folder: {top}")
    seen = set()
    for top in paths:
        for path in _walk(top, result) if os.path.isdir(top) else [top]:
            real = os.path.realpath(path)
            if real not in seen:
                seen.add(real)
                yield path


def _walk(top, result):
    # os.path, not Path: in a folder that may not be read, Path raises an error.
    root = Path(os.path.realpath(top))

    def note_error(error):
        kind = _get_error_kind(error)
        reason = f"cannot be read: {error.strerror}"
        _add_not_checked(result, error.filename, kind, reason)

    def is_own(path):
        """A link inside the folder leads to a file that is found anyway."""
        if not os.path.islink(path):
            return True
        if not os.path.exists(path):
            _add_not_checked(result, path, "link to nothing", "is a link to nothing")
        elif not Path(os.path.realpath(path)).is_relative_to(root):
            reason = "is a link that leads out of the folder"
            _add_not_checked(result, path, "link out of the folder", reason)
        return False

    def is_file(path):
        try:
            return stat.S_ISREG(os.stat(path).st_mode)
        except OSError as error:
            note_error(error)
            return False

    for folder, subfolders, names in os.walk(top, onerror=note_error):
        folder = Path(folder)
        skipped = {
            name
            for name in subfolders
            if name in SKIPPED_FOLDERS
            or os.path.exists(folder / name / "pyvenv.cfg")
        }
        result["skipped_folders"] += [str(folder / name) for name in sorted(skipped)]
        subfolders[:] = [
            name
            for name in sorted(subfolders)
            if name not in skipped and is_own(folder / name)
        ]
        for name in sorted(names):
            if is_own(folder / name) and is_file(folder / name):
                yield folder / name


def _get_finder(ext):
    if ext in YAML_EXTS:
        return _find_in_yaml
    if ext in EXCEL_EXTS:
        return _find_in_excel
    if ext in TABLE_EXTS:
        return _find_in_csv
    if ext in TEXT_EXTS:
        return _find_in_text
    return None


def _refuse_large(path, max_mb):
    size = path.stat().st_size / 1e6
    if size > max_mb:
        reason = f"has {size:.1f} MB, more than the limit of {max_mb:g} MB"
        raise _NotChecked("too large", reason)


def _change(kind, line, place, old, new, message, count=1):
    return {
        "kind": kind,
        "line": line,
        "place": place,
        "old": old,
        "new": new,
        "count": count,
        "message": message,
    }


def _shorten(text, length=40):
    text = " ".join(str(text).split())
    return text if len(text) <= length else text[: length - 3] + "..."


# ----------------------------------------------------------------------------
# YAML
# ----------------------------------------------------------------------------
def _find_in_yaml(path, max_mb):
    import yaml

    from .._load_modules._yaml import _load_yaml

    _refuse_large(path, max_mb)
    text = path.read_text(encoding="utf-8")
    old, old_error = _try(lambda: yaml.safe_load(text))
    new, new_error = _try(lambda: _load_yaml(str(path)))
    if old_error and new_error:
        raise _NotChecked(
            "load cannot read it",
            f"load cannot read it, before or now: {_describe(old_error)}",
        )
    if old_error:
        old, new = "an error", "read"
        why = _describe(old_error)
        message = f"load stopped with an error before ({why}), reads it now"
        return [_change("error", None, None, old, new, message)]
    if new_error is None and _is_same(old, new):
        return []

    changes, _ = _try(lambda: _compare_yaml_nodes(text))
    changes = changes or []
    if new_error and not any(change["new"] == "an error" for change in changes):
        message = f"load stops with an error now ({_describe(new_error)})"
        mark = getattr(new_error.__cause__, "problem_mark", None)
        line = mark.line + 1 if mark else None
        changes.insert(0, _change("error", line, None, "read", "an error", message))
    if not changes:
        message = "is read differently; the place was not found"
        changes = [_change("yaml value", None, None, None, None, message)]
    return changes


def _try(function):
    """Return (result, None) or (None, error)."""
    try:
        return function(), None
    except Exception as error:
        return None, error


def _describe(value):
    """What a value is, in words."""
    if isinstance(value, Exception):
        cause = value.__cause__ or value
        return _shorten(getattr(cause, "problem", None) or cause, 80)
    if value is None:
        return "nothing (null)"
    if isinstance(value, bool):
        return str(value).lower()
    if isinstance(value, str):
        return f"text {_shorten(value)!r}"
    if isinstance(value, (int, float)):
        return f"number {value!r}"
    return f"{type(value).__name__} {_shorten(value)}"


def _is_same(old, new, seen=None):
    """Whether two loaded values are equal, also in type; NaN equals NaN."""
    seen = set() if seen is None else seen
    if (id(old), id(new)) in seen:
        return True
    if type(old) is not type(new):
        return False
    if isinstance(old, dict):
        seen.add((id(old), id(new)))
        return len(old) == len(new) and all(
            _is_same(k1, k2, seen) and _is_same(v1, v2, seen)
            for (k1, v1), (k2, v2) in zip(old.items(), new.items())
        )
    if isinstance(old, (list, tuple)):
        seen.add((id(old), id(new)))
        return len(old) == len(new) and all(
            _is_same(a, b, seen) for a, b in zip(old, new)
        )
    if isinstance(old, (set, frozenset)):
        return {(type(x), x) for x in old} == {(type(x), x) for x in new}
    return old == new or (old != old and new != new)


def _compare_yaml_nodes(text):
    """Walk both readings of one YAML text side by side and list the differences."""
    import yaml
    from ruamel.yaml import YAML

    old_loader = yaml.SafeLoader(text)
    old_root = old_loader.get_single_node()
    new_loader = YAML(typ="safe", pure=True)
    new_loader.allow_duplicate_keys = True
    new_root = new_loader.compose(text)
    changes = []
    seen = set()

    def read(old_node, new_node):
        return (
            old_loader.construct_object(old_node, deep=True),
            new_loader.constructor.construct_object(new_node, deep=True),
        )

    def add_repeated(old_map, new_map, name):
        """List keys that are the same as one before, in the old or new reading."""
        old_lines, new_lines = {}, {}
        for (key_node, _), (new_key_node, _) in zip(old_map.value, new_map.value):
            if not isinstance(key_node, yaml.ScalarNode):
                continue
            line = key_node.start_mark.line + 1
            if key_node.value == "<<" and not key_node.style:
                old_key = new_key = "<<"
            else:
                old_key, new_key = read(key_node, new_key_node)
            was, now = old_lines.get(old_key), new_lines.get(new_key)
            old_lines.setdefault(old_key, line)
            new_lines.setdefault(new_key, line)
            if was is None and now is None:
                continue
            old = "the last one" if was else "both"
            new = "an error" if now else "both"
            message = f"is the same key as on line {was or now}; " + (
                "the last one was taken" if was else "both were read"
            )
            message += ", now load stops with an error" if now else ", now both are read"
            place = f"key {_join(name, key_node.value)}"
            changes.append(_change("repeated key", line, place, old, new, message))

    # A stack, not recursion: files may be nested deeper than Python allows.
    stack = [(old_root, new_root, "", False)]
    while stack:
        old_node, new_node, name, is_key = stack.pop()
        if old_node is None or new_node is None or id(old_node) in seen:
            continue
        seen.add(id(old_node))
        if isinstance(old_node, yaml.MappingNode):
            add_repeated(old_node, new_node, name)
            for (k1, v1), (k2, v2) in zip(old_node.value, new_node.value):
                key = _join(name, k1.value if isinstance(k1.value, str) else "?")
                if k1.value != "<<" or k1.style:
                    stack.append((k1, k2, key, True))
                stack.append((v1, v2, key, False))
        elif isinstance(old_node, yaml.SequenceNode):
            for i, (item1, item2) in enumerate(zip(old_node.value, new_node.value)):
                stack.append((item1, item2, f"{name}[{i}]", False))
        else:
            old, new = read(old_node, new_node)
            if not _is_same(old, new):
                line = old_node.start_mark.line + 1
                old, new = _describe(old), _describe(new)
                message = f"was {old}, is {new}"
                if is_key:
                    message = f"the key itself {message}"
                place = f"key {name}" if name else None
                changes.append(
                    _change("yaml value", line, place, old, new, message)
                )
    return sorted(changes, key=lambda change: change["line"])


def _join(name, key):
    return f"{name}.{key}" if name else key


# ----------------------------------------------------------------------------
# CSV, TSV and Excel
# ----------------------------------------------------------------------------
def _find_in_csv(path, max_mb):
    import pandas as pd

    from .._save_modules._csv import is_plain_index

    is_csv = path.suffix.lower() == ".csv"
    options = {"sep": "," if is_csv else "\t", "keep_default_na": False}
    titles = list(pd.read_csv(path, nrows=0, **options).columns)
    # Cells are compared as they are written. Only a first column without title is
    # read as `load` reads it, to see whether it counts the rows.
    first = "Unnamed: 0" if is_csv and titles[:1] == ["Unnamed: 0"] else None
    types = {title: str for title in titles if title != first}

    n_names = _count_row_names(path, options["sep"], len(titles))
    columns = {}
    counts_rows = first is not None
    n_rows = 0
    for chunk in _read_chunks(path, dtype=types, **options):
        # Without row names pandas counts the rows; names that count them are no words.
        if not isinstance(chunk.index, pd.RangeIndex):
            for i in range(chunk.index.nlevels):
                names = pd.Series(chunk.index.get_level_values(i))
                columns.setdefault((i, "row names"), _Column()).add(names, n_rows)
        for i, title in enumerate(chunk.columns):
            column = columns.setdefault((i + n_names, title), _Column())
            column.add(chunk[title], n_rows)
        if counts_rows and len(chunk):
            values = chunk[first]
            counts_rows = pd.api.types.is_integer_dtype(values) and is_plain_index(
                pd.Index(values.array - n_rows)
            )
        n_rows += len(chunk)
    if n_rows == 0:
        columns = {(i, title): _Column() for i, title in enumerate(titles)}

    lost = set()
    if is_csv:
        lost = {key for key in columns if key[1].startswith("Unnamed")}
        if counts_rows:
            lost = {key for key in lost if key[1] != first}
            columns = {key: c for key, c in columns.items() if key[1] != first}
    lines = _find_lines(path, options["sep"], columns, lost)
    return _describe_columns(columns, lost, lines)


class _Column:
    """What was seen in one column of a table."""

    def __init__(self):
        self.words = {}  # word -> number of cells
        self.rows = {}  # word -> row of the first one, counted from 0
        self.n_shortened = 0
        self.shortened = None  # text of the first such cell
        self.is_empty = True
        self.kind = None  # "numbers", "true and false" or "text", without the words

    def add(self, cells, n_before):
        import pandas as pd

        is_word = cells.isin(OLD_MISSING_WORDS).to_numpy()
        for row in is_word.nonzero()[0]:
            word = cells.iloc[row]
            self.words[word] = self.words.get(word, 0) + 1
            self.rows.setdefault(word, n_before + int(row))

        rest = cells[~is_word & ~cells.isin(STILL_MISSING).to_numpy()]
        rest = rest[rest.notna()]
        self.is_empty = self.is_empty and not len(rest) and not self.words
        if not len(rest):
            return
        if rest.isin(["True", "False", "TRUE", "FALSE", "true", "false"]).all():
            kind = "true and false"
        elif pd.to_numeric(rest, errors="coerce").notna().all():
            kind = "numbers"
        else:
            kind = "text"
            for cell in rest:
                if isinstance(cell, str) and _is_shortened(cell):
                    self.shortened = self.shortened or cell
                    self.n_shortened += 1
        self.kind = kind if self.kind in (None, kind) else "text"


def _describe_columns(columns, lost, lines):
    changes = []
    for (i, title), column in columns.items():
        place = "row names" if title == "row names" else f"column {title!r}"
        if (i, title) in lost:
            empty = ", it is empty" if column.is_empty else ""
            message = f"was left out, is read (column {i + 1} of the file{empty})"
            old, new = "left out", "read"
            changes.append(_change("lost column", 1, place, old, new, message))
        else:
            for word, count in column.words.items():
                old, new = "missing value", f"text {word!r}"
                message = f"was a {old}, is {new} ({_count(count, 'cell')})"
                if column.kind in ("numbers", "true and false"):
                    message += f"; it is no longer a column of {column.kind}"
                line = lines.get((i, word))
                changes.append(
                    _change("missing value", line, place, old, new, message, count)
                )
        if column.n_shortened:
            count = column.n_shortened
            old = new = _shorten(column.shortened)
            message = (
                f"{old!r} holds only a few values of an array; the others are not in "
                f"the file ({_count(count, 'cell')})"
            )
            line = lines.get((i, None))
            changes.append(
                _change("shortened array", line, place, old, new, message, count)
            )
    return changes


def _count(n, noun):
    return f"{n} {noun}" if n == 1 else f"{n} {noun}s"


def _read_chunks(path, **options):
    import pandas as pd

    # `with` closes the file also after an error; Python would warn with its name.
    with pd.read_csv(path, chunksize=ROWS_PER_CHUNK, **options) as chunks:
        yield from chunks


def _count_row_names(path, sep, n_titles):
    """How many cells the first row has more than the title line.

    pandas takes these first cells of every row as its names.
    """
    with open(path, encoding="utf-8-sig", newline="") as f:
        try:
            records = (record for record in csv.reader(f, delimiter=sep) if record)
            next(records, None)
            return max(0, len(next(records, [])) - n_titles)
        except csv.Error:
            return 0


def _find_lines(path, sep, columns, lost):
    """Map (column, word) to the line of the first such cell; None is an array."""
    wanted = {
        (i, word)
        for (i, title), column in columns.items()
        if (i, title) not in lost
        for word in column.words
    }
    wanted |= {(i, None) for (i, _), column in columns.items() if column.n_shortened}
    lines = {}
    start = 1
    with open(path, encoding="utf-8-sig", newline="") as f:
        reader = csv.reader(f, delimiter=sep)
        is_title = True
        try:
            for record in reader if wanted else ():
                line, start = start, reader.line_num + 1
                if not record or is_title:
                    is_title = is_title and not record
                    continue
                for i, word in list(wanted):
                    if i >= len(record):
                        continue
                    if record[i] == word if word else _is_shortened(record[i]):
                        lines[i, word] = line
                        wanted.discard((i, word))
                if not wanted:
                    break
        except csv.Error:
            pass  # such as a very long cell: the change is listed without its line
    return lines


def _find_in_excel(path, max_mb):
    import pandas as pd

    _refuse_large(path, max_mb)
    options = {}
    with open(path, "rb") as f:
        if f.read(8) == OLD_EXCEL_START:
            # xlrd prints its warnings to stdout, which may be JSON.
            options = {"engine": "xlrd", "engine_kwargs": {"logfile": io.StringIO()}}
    table = pd.read_excel(
        path, dtype=object, na_values=STILL_MISSING, keep_default_na=False, **options
    )
    columns = {}
    for i, title in enumerate(table.columns):
        columns[i, str(title)] = _Column()
        columns[i, str(title)].add(table.iloc[:, i], 0)
    lines = {}
    if len(columns) > 1:  # pandas leaves out empty rows of a single column
        for (i, _), column in columns.items():
            lines |= {(i, word): row + 2 for word, row in column.rows.items()}
    return _describe_columns(columns, set(), lines)


_ARRAY_IN_LIST = re.compile(r"(?:array|tensor)\((\[.*?\])[,)]", re.DOTALL)
_LONG_SERIES = re.compile(
    r"\n\s*\.\.\.?\s.*\n(?:Name: .*, )?Length: \d+, dtype: ", re.DOTALL
)
_ARRAY_ITEM = re.compile(r"""'[^'\n]*'|"[^"\n]*"|[^\s\[\]]+""")
_ARRAY_VALUE = re.compile(
    r"""['"].*|True|False|None|nan|NaT|[-+]?inf"""
    r"""|[-+]?(\d+\.?\d*|\.\d+)(e[-+]?\d+)?([-+](\d+\.?\d*|nan|inf)(e[-+]?\d+)?j)?"""
)


def _is_shortened(cell):
    """Whether a cell is the text of a long array, written with "..." in it.

    numpy, torch and pandas write the first and the last values; numpy and torch
    three of each. Other text with "..." in it is not meant.
    """
    if ".." not in cell:
        return False
    if _LONG_SERIES.search(cell):
        return True
    if "array([" in cell or "tensor([" in cell:
        arrays = [a.replace(",", " ") for a in _ARRAY_IN_LIST.findall(cell)]
        return any(_is_shortened_array(a) for a in arrays)
    return _is_shortened_array(cell.strip())


def _is_shortened_array(text):
    if not (text.startswith("[") and text.endswith("]")):
        return False
    items = _ARRAY_ITEM.findall(text)
    if "..." not in items:
        return False
    first = items.index("...")
    last = len(items) - 1 - items[::-1].index("...")
    if first < 3 or len(items) - 1 - last < 3:
        return False
    return all(item == "..." or _ARRAY_VALUE.fullmatch(item) for item in items)


# ----------------------------------------------------------------------------
# Text
# ----------------------------------------------------------------------------
def _find_in_text(path, max_mb):
    from .._load_modules._txt import _check_encoding

    if _is_utf8(path):
        return []
    _refuse_large(path, max_mb)
    encoding = _check_encoding(str(path))
    if encoding == "latin1":
        return []
    lines = path.read_bytes().splitlines()
    is_foreign = [not line.isascii() for line in lines]
    first = is_foreign.index(True)
    old = f"Latin-1 {_shorten(lines[first].decode('latin1'))!r}"
    name = ENCODING_NAMES.get(encoding, encoding)
    new = f"{name} {_shorten(lines[first].decode(encoding))!r}"
    count = sum(is_foreign)
    message = f"was read as {old}, is read as {new} ({_count(count, 'line')})"
    return [_change("encoding", first + 1, None, old, new, message, count)]


def _is_utf8(path):
    decoder = codecs.getincrementaldecoder("utf-8")()
    with open(path, "rb") as f:
        try:
            while block := f.read(1 << 20):
                decoder.decode(block)
            decoder.decode(b"", final=True)
        except UnicodeDecodeError:
            return False
    return True


# EOF
