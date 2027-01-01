#!/usr/bin/env python3
# File: scitex-io/src/scitex_io/_load_modules/_cells.py

"""Spreadsheet cells with their place and the form in which they are printed.

A table read into a DataFrame loses two things that evidence needs: where a
number stood, and what a reader of the file sees. ``1.1`` may be printed
``1.10``, ``-0.3`` as ``▲0.3`` and ``0.0123`` as ``1.2%``.

    >>> from scitex_io import read_cells
    >>> cell = read_cells("release.xlsx")["Table 1"]["D9"]
    >>> cell.value, cell.printed, cell.ref
    (1.1, '1.10', 'D9')

Reads ``.xlsx`` (openpyxl) and the older ``.xls`` (xlrd) into the same shape.
"""

from __future__ import annotations

import re
import sys
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import timedelta
from decimal import ROUND_HALF_UP, Decimal, localcontext
from pathlib import Path
from typing import Any

__all__ = ["Cell", "Sheet", "cell_ref", "column_letter", "read_cells"]


def column_letter(index: int) -> str:
    """0-based column index to A1 letters (0 -> A, 26 -> AA)."""
    if index < 0:
        raise ValueError("a column index starts at 0")
    letters = ""
    index += 1
    while index:
        index, rest = divmod(index - 1, 26)
        letters = chr(65 + rest) + letters
    return letters


def cell_ref(row: int, column: int) -> str:
    """0-based row and column to an A1 reference."""
    if row < 0:
        raise ValueError("a row index starts at 0")
    return f"{column_letter(column)}{row + 1}"


@dataclass(frozen=True)
class Cell:
    """One cell: its place, its stored value and its number format."""

    row: int
    column: int
    value: Any = None
    number_format: str = ""

    @property
    def ref(self) -> str:
        """The A1 reference, for example ``D9``."""
        return cell_ref(self.row, self.column)

    @property
    def is_percent(self) -> bool:
        """The cell shows its number times 100 with a percent sign.

        For a sectioned format, the numeric cell's own section decides.
        Conditional formats use the percent unit only when their numeric
        sections agree.

        True for ``0.0%``, not for the plain text of ``0.0"%"``.
        """
        if not self._is_number:
            return _has_percent(self.number_format or "")
        sections = _numeric_format_sections(self.number_format)
        if not sections:
            return False
        if any(section.lstrip().startswith(("[<", "[>", "[=")) for section in sections):
            return all(_has_percent(section) for section in sections)
        return _has_percent(sections[_section_index(self.value, len(sections))])

    @property
    def printed(self) -> str:
        """A number as the spreadsheet displays it: ``1,517,761``, ``1.20``, ``▲0.3``, ``1.2%``.

        ``""`` when that text cannot be known: no format, a decimal in
        ``General`` (the column's width decides its digits), or a format not read
        here (dates, fractions, conditions, scaling). Never a guess.
        """
        if not self._is_number:
            return ""
        if self.number_format == "General":
            whole = self.value == int(self.value) and abs(self.value) < 10**11
            return str(int(self.value)) if whole else ""
        found = _displayed(self.value, self.number_format)
        return found[1] if found is not None else ""

    @property
    def shown(self) -> Any:
        """The displayed number, to calculate with: 1.1 in ``0.00`` is ``"1.10"``, 0.0123 in ``0.0%`` ``"1.2"``.

        Other values, and numbers in a format not read here, are returned as
        stored (times 100 in a percent format).
        """
        if not self._is_number:
            return self.value
        found = _displayed(self.value, self.number_format)
        if found is not None:
            return f"{found[0]:f}"
        return (
            f"{(_kept(self.value) * 100).normalize():f}"
            if self.is_percent
            else self.value
        )

    @property
    def unrounded(self) -> Any:
        """The full number in the unit the cell displays (times 100 in a percent format).

        Only the noise of binary arithmetic is taken off
        (1.4000000000000057 -> 1.4), at the tenth decimal.
        """
        if not self._is_number:
            return self.value
        number = _rounded(_kept(self.value), 10, 2 if self.is_percent else 0)
        return f"{number:f}".rstrip("0").rstrip(".") if number else "0"

    @property
    def _is_number(self) -> bool:
        if isinstance(self.value, bool) or not isinstance(self.value, (int, float)):
            return False
        return self.value == self.value and abs(self.value) != float("inf")


@dataclass(frozen=True)
class Sheet:
    """A sheet: ``sheet["D9"]``, ``sheet.rows[8][3]``, or every cell by iteration."""

    name: str
    rows: list[list[Cell]]

    def __getitem__(self, ref: str) -> Cell:
        match = re.fullmatch(r"([A-Za-z]{1,3})([1-9][0-9]*)", str(ref))
        if match is None:
            raise KeyError(f"not an A1 reference: {ref!r}")
        column = 0
        for letter in match[1].upper():
            column = column * 26 + ord(letter) - 64
        row, column = int(match[2]) - 1, column - 1
        if row < len(self.rows) and column < len(self.rows[row]):
            return self.rows[row][column]
        return Cell(row, column)  # outside the used area: empty, as in a spreadsheet

    def __iter__(self) -> Iterator[Cell]:
        return (cell for row in self.rows for cell in row)


def read_cells(path: str | Path) -> dict[str, Sheet]:
    """Every sheet of an ``.xlsx`` or ``.xls`` file, in the file's order."""
    path = Path(path)
    suffix = path.suffix.lower()
    if suffix in (".xlsx", ".xlsm"):
        return _read_xlsx(path)
    if suffix == ".xls":
        return _read_xls(path)
    raise ValueError(f"not a spreadsheet: {path.name}")


def _read_xlsx(path: Path) -> dict[str, Sheet]:
    try:
        from openpyxl import load_workbook
    except ImportError as error:
        raise ImportError("reading .xlsx cells needs: pip install openpyxl") from error

    book = load_workbook(path, read_only=True, data_only=True)
    try:
        return {sheet.title: _read_xlsx_sheet(sheet) for sheet in book.worksheets}
    finally:
        book.close()


def _read_xlsx_sheet(sheet) -> Sheet:
    # The declared dimension may be stale. Use streamed cells to size the grid.
    declared_width = sheet.max_column
    sheet.reset_dimensions()
    rows = [
        [Cell(r, c, cell.value, cell.number_format or "") for c, cell in enumerate(row)]
        for r, row in enumerate(sheet.iter_rows())
    ]
    width = max(map(len, rows), default=0)
    if rows and width != declared_width:
        width = max(width, _xlsx_merged_width(sheet))
    for r, row in enumerate(rows):
        row.extend(Cell(r, c) for c in range(len(row), width))
    return Sheet(sheet.title, rows)


def _xlsx_merged_width(sheet) -> int:
    try:
        from openpyxl.utils.cell import range_boundaries
        from openpyxl.xml.constants import SHEET_MAIN_NS
        from openpyxl.xml.functions import iterparse
    except ImportError as error:
        raise ImportError("reading .xlsx cells needs: pip install openpyxl") from error

    # Read-only worksheets do not expose merge ranges through their cell stream.
    merge_tag = f"{{{SHEET_MAIN_NS}}}mergeCell"
    merges_tag = f"{{{SHEET_MAIN_NS}}}mergeCells"
    width = 0
    with sheet._get_source() as source:
        for _, element in iterparse(source):
            if element.tag == merge_tag:
                _, _, last_column, _ = range_boundaries(element.attrib["ref"])
                width = max(width, last_column)
            elif element.tag == merges_tag:
                break
            element.clear()
    return width


def _read_xls(path: Path) -> dict[str, Sheet]:
    try:
        import xlrd
    except ImportError as error:
        raise ImportError("reading .xls cells needs: pip install xlrd") from error

    book = xlrd.open_workbook(path, formatting_info=True, logfile=sys.stderr)

    def read(sheet, r: int, c: int) -> Cell:
        cell = sheet.cell(r, c)
        style = book.xf_list[sheet.cell_xf_index(r, c)]
        shape = getattr(book.format_map.get(style.format_key), "format_str", "") or ""
        value = cell.value
        if cell.ctype in (xlrd.XL_CELL_EMPTY, xlrd.XL_CELL_BLANK):
            value = None
        elif cell.ctype == xlrd.XL_CELL_BOOLEAN:
            value = bool(value)
        elif cell.ctype == xlrd.XL_CELL_ERROR:
            value = xlrd.error_text_from_code.get(value, f"#ERROR! ({value})")
        elif cell.ctype == xlrd.XL_CELL_DATE:
            try:
                milliseconds = round(value * 86_400_000)
                date_shape = re.sub(r'"[^"]*"|\\.|[_*].', "", shape).split(";", 1)[0]
                if re.search(r"\[(?:hh?|mm?|ss?)\]", date_shape, re.IGNORECASE):
                    value = timedelta(milliseconds=milliseconds)
                else:
                    date = xlrd.xldate_as_datetime(value, book.datemode)
                    value = (
                        date.time()
                        if 0 <= value and milliseconds < 86_400_000
                        else date
                    )
            except (OverflowError, ValueError):
                # Keep date-formatted serials that Python cannot represent.
                pass
        return Cell(r, c, value, shape)

    return {
        sheet.name: Sheet(
            sheet.name,
            [
                [read(sheet, r, c) for c in range(sheet.ncols)]
                for r in range(sheet.nrows)
            ],
        )
        for sheet in book.sheets()
    }


def _kept(value: float) -> Decimal:
    """The digits a spreadsheet keeps."""
    return Decimal(f"{value:.15g}")


def _rounded(number: Decimal, places: int, scale: int, rounding=None) -> Decimal:
    """Round after scaling by a power of ten without losing large integer parts."""
    with localcontext() as context:
        context.prec = max(context.prec, number.adjusted() + scale + places + 2)
        return number.scaleb(scale).quantize(
            Decimal((0, (1,), -places)), rounding=rounding
        )


#: A piece of a number format: quoted or escaped text, a space or fill, the digits, a percent sign, other text.
_FORMAT_PIECE = re.compile(
    r'"([^"]*)"|\\(.)|(_.|\*.)|([#0,.]+)|(%)|([^A-Za-z0-9#?@\[\]"\\_*%;]+)'
)
_COLOUR = re.compile(
    r"\[(?:Black|Blue|Cyan|Green|Magenta|Red|White|Yellow|Color ?\d+|黒|青|水|緑|紫|赤|白|黄|色\d+|\$-[^\]]*)\]",
    re.IGNORECASE,
)
_MINUS = re.compile("[-−－△▲(（]")
_SECTION_TOKEN = re.compile(
    r'"[^"]*"|\\.|[_*].|(;)|(' + _COLOUR.pattern + ")",
    re.IGNORECASE | re.DOTALL,
)


def _numeric_format_sections(number_format: str) -> list[str]:
    if not number_format:
        return []
    sections: list[list[str]] = [[]]
    start = 0
    for token in _SECTION_TOKEN.finditer(number_format):
        sections[-1].append(number_format[start : token.start()])
        if token.group(1):
            sections.append([])
        elif not token.group(2):
            sections[-1].append(token[0])
        start = token.end()
    sections[-1].append(number_format[start:])
    joined = ["".join(section) for section in sections]
    if len(joined) > 1 and "@" in _format_symbols(joined[-1]):
        joined.pop()
    return joined[:3]


def _section_index(number, count: int) -> int:
    if number < 0 and count > 1:
        return 1
    if number == 0 and count > 2:
        return 2
    return 0


def _has_percent(section: str) -> bool:
    return "%" in _format_symbols(section)


def _format_symbols(section: str) -> str:
    return re.sub(r'"[^"]*"|\\.|[_*].', "", section)


def _displayed(value, number_format: str) -> tuple[Decimal, str] | None:
    """A number as its cell format displays it: the rounded number and its text; ``None`` for a format not read here.

    The one reading of a number format, so :attr:`Cell.shown` and
    :attr:`Cell.printed` cannot disagree. A percent format multiplies by 100 and
    halves round away from zero, as spreadsheets do. The text is ``""`` when it
    cannot be known (an automatic minus sign on zero) or would hide that the number is
    negative (a format that shows it only in red).
    """
    number = _kept(value)
    sections = _numeric_format_sections(number_format)
    if not sections:
        return None
    index = _section_index(number, len(sections))
    before, digits, after, percents, position = "", "", "", 0, 0
    while position < len(sections[index]):
        piece = _FORMAT_PIECE.match(sections[index], position)
        if piece is None or (piece.group(4) and digits):
            return None
        position = piece.end()
        digits = digits or piece.group(4) or ""
        percents += bool(piece.group(5))
        literal = (
            piece.group(1) or piece.group(2) or piece.group(5) or piece.group(6) or ""
        )
        before, after = (
            (before, after + literal) if digits else (before + literal, after)
        )
    shape = re.fullmatch(r"([#0]+(?:,[#0]+)*)(?:\.(0*)(#*))?", digits)
    if shape is None:
        return None
    whole, fixed, optional = (
        shape.group(1),
        len(shape.group(2) or ""),
        len(shape.group(3) or ""),
    )
    size = _rounded(number.copy_abs(), fixed + optional, 2 * percents, ROUND_HALF_UP)
    rounded = size.copy_negate() if number < 0 else size
    if number < 0 and index == 0:
        before = "-" + before
    zeros = whole.count("0")
    if (
        number < 0 and not (size or index) or number < 0 and not _MINUS.search(before)
    ) or (zeros > 1 and "," in whole):
        return rounded, ""
    units, _, decimals = f"{size:f}".partition(".")
    decimals = decimals[:fixed] + decimals[fixed:].rstrip("0")
    units = f"{int(units):,}" if "," in whole else str(int(units)).zfill(zeros)
    if not zeros and units == "0":
        units = ""
    return rounded, (
        before + units + ("." + decimals if "." in digits else "") + after
    ).strip()
