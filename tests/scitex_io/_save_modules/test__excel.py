from __future__ import annotations

import numpy as np
import openpyxl
import pandas as pd
import pytest

import scitex_io as sio


def _groups():
    index = pd.MultiIndex.from_tuples([("a", 1), ("a", 2)], names=["g", "h"])
    return pd.DataFrame({"m": [1.0, 2.0], "pvalue": [0.0001, 0.5]}, index=index)


def test_row_names_come_back_from_excel(tmp_path):
    # Arrange
    path = str(tmp_path / "i.xlsx")
    # Act
    sio.save(_groups(), path, verbose=False)
    # Assert
    assert sio.load(path)[["g", "h"]].values.tolist() == [["a", 1], ["a", 2]]


@pytest.mark.parametrize("text", ["=10+2", "=group", "#DIV/0!", "=", "+1", "-a", "@b"])
@pytest.mark.parametrize("p_value", [0.0001, 0.5])
def test_text_comes_back_from_excel_as_it_is(tmp_path, text, p_value):
    # Arrange
    path = tmp_path / "text.xlsx"
    table = pd.DataFrame({text: [text, "b"], "pvalue": [p_value, 1.0]})
    # Act
    sio.save(table, path, verbose=False)
    # Assert
    assert sio.load(path).equals(table)


def test_text_in_the_index_comes_back_from_excel(tmp_path):
    # Arrange
    path = tmp_path / "index.xlsx"
    table = pd.DataFrame({"n": [1, 2]}, index=pd.Index(["=a", "b"], name="=name"))
    # Act
    sio.save(table, path, verbose=False, sheet_name="Mine", startrow=2)
    # Assert
    assert pd.read_excel(path, sheet_name="Mine", header=2, index_col=0).equals(table)


@pytest.mark.parametrize(("options", "kind"), [({}, "s"), ({"allow_formulas": True}, "f")])
def test_a_formula_is_written_only_when_asked_for(tmp_path, options, kind):
    # Arrange
    path = tmp_path / "formula.xlsx"
    # Act
    sio.save(pd.DataFrame({"a": ["=10+2"]}), path, verbose=False, **options)
    # Assert
    assert openpyxl.load_workbook(path).active["A2"].data_type == kind


def test_a_table_too_wide_for_excel_says_so(tmp_path):
    # Arrange
    table = pd.DataFrame([range(16_385)])
    # Act
    saving = pytest.raises(ValueError, match="too large")
    # Assert
    with saving:
        sio.save(table, tmp_path / "wide.xlsx", verbose=False)


def test_color_of_p_values_stays_on_their_column(tmp_path):
    # Arrange
    path = str(tmp_path / "i.xlsx")
    # Act
    sio.save(_groups(), path, verbose=False)
    # Assert
    row = openpyxl.load_workbook(path).active[2]
    assert [c.fill.fill_type for c in row] == [None, None, None, "solid"]


def test_plain_row_numbers_are_not_written_to_excel(tmp_path):
    # Arrange
    path = str(tmp_path / "i.xlsx")
    # Act
    sio.save(pd.DataFrame({"m": [5, 6]}), path, verbose=False)
    # Assert
    assert list(pd.read_excel(path).columns) == ["m"]


def test_a_long_array_in_a_cell_raises(tmp_path):
    # Arrange
    table = pd.DataFrame({"trace": [np.arange(2000.0)]})
    # Act
    # Assert
    with pytest.raises(ValueError, match="trace"):
        sio.save(table, str(tmp_path / "l.xlsx"), verbose=False)


if __name__ == "__main__":
    import os

    import pytest

    pytest.main([os.path.abspath(__file__)])

# --------------------------------------------------------------------------------
# Start of Source Code from: ~/proj/scitex-code/src/scitex/io/_save_modules/_excel.py
# --------------------------------------------------------------------------------
# #!/usr/bin/env python3
# # -*- coding: utf-8 -*-
# # Timestamp: "2025-10-01 20:31:51 (ywatanabe)"
# # ----------------------------------------
# from __future__ import annotations
# import os
#
# __FILE__ = __file__
# __DIR__ = os.path.dirname(__FILE__)
# # ----------------------------------------
#
# """
# Excel saving functionality for scitex.io.save
# """
#
# import numpy as np
#
#
# def _generate_pval_variants():
#     connectors = ["", "_", "-"]
#     pval_bases = ["pvalue", "p"]
#     adjusted_variants = ["", "adjusted", "adj"]
#
#     pval_variants = []
#     for base in pval_bases:
#         for conn in connectors:
#             for adj in adjusted_variants:
#                 if adj:
#                     variant = f"{base}{conn}{adj}"
#                 else:
#                     if base == "p":
#                         variant = f"{base}{conn}value" if conn else base
#                     else:
#                         variant = base
#                 if variant not in pval_variants:
#                     pval_variants.append(variant)
#
#     pval_variants.extend(["padj", "p-val"])
#     pval_variants = sorted(set(pval_variants))
#     return pval_variants
#
#
# def _is_statistical_results(df):
#     """
#     Check if DataFrame contains statistical test results.
#
#     Parameters
#     ----------
#     df : pd.DataFrame
#         DataFrame to check
#
#     Returns
#     -------
#     bool
#         True if DataFrame appears to contain statistical test results
#     """
#     import pandas as pd
#
#     if not isinstance(df, pd.DataFrame):
#         return False
#
#     # Check for characteristic statistical test fields
#     PVAL_VARIANTS = _generate_pval_variants()
#     return any(col in df.columns for col in PVAL_VARIANTS)
#
#
# def _apply_stats_styling(df, spath):
#     """Apply conditional formatting to statistical results in Excel.
#
#     Parameters
#     ----------
#     df : pd.DataFrame
#         Statistical results DataFrame
#     spath : str
#         Path to Excel file
#
#     Notes
#     -----
#     Color coding for p-values:
#     - Red background: p < 0.001 (***)
#     - Orange background: p < 0.01 (**)
#     - Yellow background: p < 0.05 (*)
#     - Light gray: p >= 0.05 (ns)
#     """
#     import pandas as pd
#
#     try:
#         from openpyxl import load_workbook
#         from openpyxl.styles import Font, PatternFill
#     except ImportError:
#         return
#
#     wb = load_workbook(spath)
#     ws = wb.active
#
#     fill_red = PatternFill(start_color="FF6B6B", end_color="FF6B6B", fill_type="solid")
#     fill_orange = PatternFill(
#         start_color="FFA500", end_color="FFA500", fill_type="solid"
#     )
#     fill_yellow = PatternFill(
#         start_color="FFE66D", end_color="FFE66D", fill_type="solid"
#     )
#     fill_gray = PatternFill(start_color="E8E8E8", end_color="E8E8E8", fill_type="solid")
#     font_bold = Font(bold=True)
#
#     PVAL_VARIANTS = _generate_pval_variants()
#     pval_cols = [col for col in df.columns if col in PVAL_VARIANTS]
#
#     for pval_col in pval_cols:
#         pvalue_col_idx = df.columns.get_loc(pval_col) + 1
#
#         for row_idx, pvalue in enumerate(df[pval_col], start=2):
#             cell = ws.cell(row=row_idx, column=pvalue_col_idx)
#             if pd.notna(pvalue):
#                 if pvalue < 0.001:
#                     cell.fill = fill_red
#                     cell.font = font_bold
#                 elif pvalue < 0.01:
#                     cell.fill = fill_orange
#                     cell.font = font_bold
#                 elif pvalue < 0.05:
#                     cell.fill = fill_yellow
#                     cell.font = font_bold
#                 else:
#                     cell.fill = fill_gray
#
#             if pd.notna(pvalue) and pvalue < 0.05:
#                 for col_idx in range(1, len(df.columns) + 1):
#                     ws.cell(row=row_idx, column=col_idx).font = font_bold
#
#     for column in ws.columns:
#         max_length = 0
#         column_letter = column[0].column_letter
#         for cell in column:
#             try:
#                 if len(str(cell.value)) > max_length:
#                     max_length = len(str(cell.value))
#             except:
#                 pass
#         adjusted_width = min(max_length + 2, 50)
#         ws.column_dimensions[column_letter].width = adjusted_width
#
#     ws.freeze_panes = "A2"
#     wb.save(spath)
#
#
# def save_excel(obj, spath, style=True, **kwargs):
#     """Handle Excel file saving with optional statistical formatting.
#
#     Parameters
#     ----------
#     obj : pd.DataFrame, dict, list of dict, or np.ndarray
#         Object to save as Excel file
#     spath : str
#         Path where Excel file will be saved
#     style : bool, default True
#         If True, automatically apply conditional formatting to statistical results
#         (p-values colored by significance level). Set to False to disable styling.
#     **kwargs
#         Additional keyword arguments passed to pandas.DataFrame.to_excel()
#
#     Raises
#     ------
#     ValueError
#         If object type cannot be saved as Excel file
#
#     Notes
#     -----
#     When saving statistical test results (DataFrames with 'pvalue' column),
#     automatic conditional formatting is applied unless style=False:
#
#     - Red background: p < 0.001 (***)
#     - Orange background: p < 0.01 (**)
#     - Yellow background: p < 0.05 (*)
#     - Light gray: p >= 0.05 (ns)
#     - Bold font for significant results (p < 0.05)
#
#     Examples
#     --------
#     >>> import scitex as stx
#     >>> results = stx.stats.test_ttest_ind(x, y)
#     >>> stx.io.save(results, 'results.xlsx')  # Auto-styled
#     >>> stx.io.save(results, 'results.xlsx', style=False)  # No styling
#     """
#     # Lazy import to avoid circular import issues
#     import pandas as pd
#
#     # Convert to DataFrame
#     if isinstance(obj, pd.DataFrame):
#         df = obj
#     elif isinstance(obj, dict):
#         df = pd.DataFrame(obj)
#     elif isinstance(obj, list):
#         # Handle list of dicts (common for multiple test results)
#         df = pd.DataFrame(obj)
#     elif isinstance(obj, np.ndarray):
#         df = pd.DataFrame(obj)
#     else:
#         raise ValueError(f"Cannot save object of type {type(obj)} as Excel file")
#
#     # Save to Excel
#     df.to_excel(spath, index=False, **kwargs)
#
#     # Apply styling if enabled and data contains statistical results
#     if style and _is_statistical_results(df):
#         _apply_stats_styling(df, spath)
#
#
# # EOF

# --------------------------------------------------------------------------------
# End of Source Code from: ~/proj/scitex-code/src/scitex/io/_save_modules/_excel.py
# --------------------------------------------------------------------------------
