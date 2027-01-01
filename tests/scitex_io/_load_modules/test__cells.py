"""Cells keep their place and the form in which the file prints them."""

import pytest

from scitex_io import Cell, read_cells
from scitex_io._load_modules._cells import cell_ref, column_letter

RED = "#,##0.00_);[Red]\\(#,##0.00\\)"


@pytest.mark.parametrize(
    ("index", "letters"),
    [(0, "A"), (25, "Z"), (26, "AA"), (27, "AB"), (51, "AZ"), (52, "BA"), (702, "AAA")],
)
def test_a_column_has_its_letters(index, letters):
    # Arrange
    # Act
    found = column_letter(index)
    # Assert
    assert found == letters


def test_a_cell_has_its_reference():
    # Arrange
    # Act
    ref = cell_ref(8, 3)
    # Assert
    assert ref == "D9"


@pytest.mark.parametrize(
    ("value", "number_format", "text"),
    [
        (1.1, RED, "1.10"), (1517761, "#,##0", "1,517,761"), (1278.0, "0", "1278"),
        (0.0123, "0.0%", "1.2%"), (-0.3, '0.0;"▲"0.0', "▲0.3"),
        (-0.010000000000000009, '0.00;"△ "0.00', "△ 0.01"), (-1278, "#,##0", "-1,278"),
        (0.125, "0.00", "0.13"), (1.5, "0.0##", "1.5"), (1278, '#,##0"戸"', "1,278戸"),
        (17, "General", "17"), (17.0, "General", "17"), (5, "0;;", "5"),
    ],
)  # fmt: skip
def test_a_number_is_printed_as_the_file_shows_it(value, number_format, text):
    # Arrange
    cell = Cell(0, 0, value, number_format)
    # Act
    printed = cell.printed
    # Assert
    assert printed == text


@pytest.mark.parametrize(
    ("value", "number_format"),
    [
        (1.1, "General"), (1.1, ""), (-0.001, "0.00"), (46000, "yyyy/m/d"), (0.5, "# ?/?"),
        (1278, "#,##0,"), (5, "[>=100]0;0.0"), (-0.3, "0.0;[Red]0.0"), (-5, "0;;"),
        ("倍", "General"), (True, "0"), (None, "0"), (float("nan"), "0.0"), (float("inf"), "0"),
    ],
)  # fmt: skip
def test_a_form_that_cannot_be_known_is_empty_not_guessed(value, number_format):
    # Arrange
    cell = Cell(0, 0, value, number_format)
    # Act
    printed = cell.printed
    # Assert
    assert printed == ""


@pytest.mark.parametrize(
    ("value", "number_format", "number"),
    [
        (1.1, RED, "1.10"), (0.0123, "0.0%", "1.2"), (-0.2763, '0.0%;"△"0.0%', "-27.6"),
        (0.0123, "[>=1]0%;0.0%", "1.23"), (1.2, '0.0"%"', "1.2"), (1.005, "0.00", "1.01"),
        (2.5, "0", "3"), (-0.25, '0;"▲"0.0', "-0.3"), (0.5, "# ?/?", 0.5), ("倍", "0", "倍"),
    ],
)  # fmt: skip
def test_the_number_shown_is_there_to_calculate_with(value, number_format, number):
    # Arrange
    cell = Cell(0, 0, value, number_format)
    # Act
    shown = cell.shown
    # Assert
    assert shown == number


@pytest.mark.parametrize(
    ("value", "number_format", "number"),
    [(1.4000000000000057, "0", "1.4"), (0.01234, "0.0%", "1.234"), (-0.0, "0", "0")],
)
def test_the_full_number_is_kept_beside_it(value, number_format, number):
    # Arrange
    cell = Cell(0, 0, value, number_format)
    # Act
    unrounded = cell.unrounded
    # Assert
    assert unrounded == number


@pytest.fixture(params=["xlsx", "xls"])
def book(request, tmp_path):
    path = tmp_path / f"t.{request.param}"
    if request.param == "xlsx":
        openpyxl = pytest.importorskip("openpyxl")
        made = openpyxl.Workbook()
        sheet = made.active
        sheet.title = "主要指標"
        sheet["B2"], sheet["D9"] = "有効求人倍率", 1.1
        sheet["D9"].number_format = "0.00"
        made.save(path)
    else:
        pytest.importorskip("xlrd")
        xlwt = pytest.importorskip("xlwt")
        made = xlwt.Workbook()
        sheet = made.add_sheet("主要指標")
        sheet.write(1, 1, "有効求人倍率")
        sheet.write(8, 3, 1.1, xlwt.easyxf(num_format_str="0.00"))
        made.save(str(path))
    return path


def test_a_cell_is_found_at_its_place_with_its_form(book):
    # Arrange
    # Act
    cell = read_cells(book)["主要指標"]["D9"]
    # Assert
    assert (cell.value, cell.printed, cell.ref) == (1.1, "1.10", "D9")


def test_every_cell_knows_where_it_stands(book):
    # Arrange
    sheet = read_cells(book)["主要指標"]
    # Act
    filled = {cell.ref: cell.value for cell in sheet if cell.value is not None}
    # Assert
    assert filled == {"B2": "有効求人倍率", "D9": 1.1}


def test_a_cell_outside_the_used_area_is_empty(book):
    # Arrange
    sheet = read_cells(book)["主要指標"]
    # Act
    cell = sheet["ZZ500"]
    # Assert
    assert (cell.ref, cell.value) == ("ZZ500", None)


def test_another_file_is_refused(tmp_path):
    # Arrange
    path = tmp_path / "a.pdf"
    # Act
    # Assert
    with pytest.raises(ValueError, match="not a spreadsheet"):
        read_cells(path)


@pytest.fixture
def formatted_workbook(tmp_path):
    openpyxl = pytest.importorskip("openpyxl")
    path = tmp_path / "formats.xlsx"
    workbook = openpyxl.Workbook()
    for ref, value, style in [
        ("A1", 1e30, "0.00"),
        ("A2", 0.125, "0.0;-0.0%"),
        ("A3", -0.125, "0.0%;-0.0"),
        ("A4", 0.125, ";-0.0%"),
        ("A5", -0.125, ";-0.0%"),
        ("A6", 0.125, '0.0";kg";-0.0%'),
        ("A7", 0.125, r"0.0\;;-0.0%"),
        ("A8", 0, "0.0;-0.0%;"),
        ("A9", 0.125, '0.0"[Red]";-0.0%'),
        ("A10", 0.125, "0.0_;;-0.0%"),
        ("A11", -0.125, "0.0%;@"),
        ("A12", -0.125, "[>=0]0.0%;-0.0%;@"),
        ("A13", -0.125, r"0.0%;-0.0\@"),
    ]:
        workbook.active[ref] = value
        workbook.active[ref].number_format = style
    workbook.save(path)
    workbook.close()
    return read_cells(path)["Sheet"]


def test_large_fixed_point_excel_cell_keeps_visible_decimals(formatted_workbook):
    # Arrange
    cell = formatted_workbook["A1"]
    whole = "1" + "0" * 30
    # Act
    result = (cell.printed, cell.shown, cell.unrounded)
    # Assert
    assert result == (whole + ".00", whole + ".00", whole)


@pytest.mark.parametrize(
    ("ref", "printed", "unrounded"), [("A2", "0.1", "0.125"), ("A3", "-0.1", "-0.125")]
)
def test_mixed_percent_format_uses_the_selected_section(
    formatted_workbook, ref, printed, unrounded
):
    # Arrange
    cell = formatted_workbook[ref]
    # Act
    result = (cell.is_percent, cell.printed, cell.shown, cell.unrounded)
    # Assert
    assert result == (False, printed, printed, unrounded)


@pytest.mark.parametrize(
    ("ref", "expected"),
    [
        ("A4", (False, "", 0.125, "0.125")),
        ("A5", (True, "-12.5%", "-12.5", "-12.5")),
        ("A6", (False, "0.1;kg", "0.1", "0.125")),
        ("A7", (False, "0.1;", "0.1", "0.125")),
        ("A8", (False, "", 0, "0")),
        ("A9", (False, "0.1[Red]", "0.1", "0.125")),
        ("A10", (False, "0.1", "0.1", "0.125")),
        ("A11", (True, "-12.5%", "-12.5", "-12.5")),
        ("A12", (True, "-12.5%", "-12.5", "-12.5")),
        ("A13", (False, "-0.1@", "-0.1", "-0.125")),
    ],
)
def test_excel_format_sections_preserve_empty_and_escaped_parts(
    formatted_workbook, ref, expected
):
    # Arrange
    cell = formatted_workbook[ref]
    # Act
    result = (cell.is_percent, cell.printed, cell.shown, cell.unrounded)
    # Assert
    assert result == expected
