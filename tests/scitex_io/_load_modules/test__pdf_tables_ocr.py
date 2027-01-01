#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Real-PDF tests for ``mode="tables", ocr=True`` (image-only pages).

No mocks: the image-only PDF is built with fitz from a real scanned table
(``fixtures/shizuoka-labour-2026-10-p1-ratio-table.png``, a 300-dpi crop of
page 1 of the 静岡労働局 monthly report 002903802.pdf, whose text layer is
empty), and the text-layer PDF is drawn with real ruling lines and text.
The OCR path runs only when scitex_cv.read_tables, its extra and its local
models are available; otherwise those tests skip with the reason.
"""
from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

from scitex_io._load_modules._pdf import _load_pdf
from scitex_io._load_modules._pdf_content_extractors import _extract_tables

fitz = pytest.importorskip("fitz")  # PyMuPDF; builds the fixtures
pytest.importorskip("pdfplumber")

FIXTURE = Path(__file__).parent / "fixtures" / "shizuoka-labour-2026-10-p1-ratio-table.png"


def _ocr_ready() -> str:
    """Empty string when the table OCR path can run, else the skip reason."""
    for mod in ("scitex_cv", "rapid_table", "rapidocr", "img2table"):
        if importlib.util.find_spec(mod) is None:
            return f"{mod} not importable: pip install 'scitex-cv[tables]>=0.5.0'"
    import scitex_cv

    if not hasattr(scitex_cv, "read_tables"):
        return "installed scitex_cv has no read_tables (needs scitex-cv with tables)"
    from scitex_cv._tables import list_models

    if not all(m["present"] for m in list_models()):
        return "scitex-cv table models missing: run `scitex-cv models fetch`"
    import cv2

    if not hasattr(cv2, "ximgproc"):
        return "cv2.ximgproc missing: keep only opencv-contrib-python-headless"
    return ""


_SKIP = _ocr_ready()


def _mk_image_only_pdf(out: Path) -> str:
    """One page whose only content is the scanned table image (no text layer)."""
    pix = fitz.Pixmap(str(FIXTURE))
    doc = fitz.open()
    # 300 dpi image -> points (72 per inch)
    page = doc.new_page(width=pix.width * 72 / 300, height=pix.height * 72 / 300)
    page.insert_image(page.rect, filename=str(FIXTURE))
    doc.save(str(out))
    doc.close()
    return str(out)


@pytest.fixture
def image_only_pdf(tmp_path):
    return _mk_image_only_pdf(tmp_path / "scanned.pdf")


@pytest.fixture
def text_table_pdf(tmp_path):
    return _mk_text_table_pdf(tmp_path / "born_digital.pdf")


def _mk_text_table_pdf(out: Path) -> str:
    """A born-digital page with a ruled 2x3 table in its text layer."""
    doc = fitz.open()
    page = doc.new_page(width=300, height=200)
    xs, ys = [20, 100, 180, 260], [20, 50, 80]
    for x in xs:
        page.draw_line((x, ys[0]), (x, ys[-1]))
    for y in ys:
        page.draw_line((xs[0], y), (xs[-1], y))
    for r, row in enumerate([["地域", "R6", "R7"], ["全国", "1.25", "1.20"]]):
        for c, t in enumerate(row):
            page.insert_text((xs[c] + 5, ys[r] + 20), t, fontsize=10, fontname="japan")
    doc.save(str(out))
    doc.close()
    return str(out)


def test_text_layer_table_carries_provenance(text_table_pdf):
    # Arrange
    path = text_table_pdf
    # Act
    df = _extract_tables(path)[0][0]
    # Assert
    assert (df.attrs["page"], df.attrs["method"], [round(v) for v in df.attrs["bbox"]]) == (
        0, "pdfplumber", [20, 20, 260, 80]
    )


@pytest.mark.parametrize(("pages", "read"), [(None, [0]), ([0], [0]), ([], [])])
def test_only_the_chosen_pages_are_read(text_table_pdf, pages, read):
    # Arrange
    path = text_table_pdf
    # Act
    tables = _load_pdf(path, mode="tables", pages=pages)
    # Assert
    assert list(tables) == read


@pytest.mark.parametrize("page", [-1, 1])
def test_a_page_that_is_not_there_raises(text_table_pdf, page):
    # Arrange
    path = text_table_pdf
    # Act
    # Assert
    with pytest.raises(IndexError, match="has 1 page"):
        _load_pdf(path, mode="tables", pages=[page])


def test_ocr_false_on_image_only_pdf_finds_no_real_table(image_only_pdf):
    # Arrange
    path = image_only_pdf
    # Act
    tables = _extract_tables(path)
    # Assert
    assert not any("1.16" in df.to_string() for dfs in tables.values() for df in dfs)


@pytest.fixture(scope="module")
def ocr_tables(tmp_path_factory):
    if _SKIP:
        pytest.skip(_SKIP)
    path = _mk_image_only_pdf(tmp_path_factory.mktemp("ocr") / "scanned.pdf")
    return _load_pdf(path, mode="tables", ocr=True, ocr_engine="rapid")


def test_ocr_finds_one_table_on_page_zero(ocr_tables):
    # Arrange
    tables = ocr_tables
    # Act
    shape = {page: len(dfs) for page, dfs in tables.items()}
    # Assert
    assert shape == {0: 1}


def test_ocr_table_provenance_attrs(ocr_tables):
    # Arrange
    df = ocr_tables[0][0]
    # Act
    a = df.attrs
    # Assert
    assert (a["page"], a["method"], a["ok"], a["warnings"], a["dpi"], len(a["bbox"]),
            len(a["bbox_px"]), a["html"][:7]) == (0, "rapid", True, [], 300, 4, 4, "<table>")


def test_ocr_reads_the_zenkoku_row(ocr_tables):
    # Arrange
    df = ocr_tables[0][0]
    # Act
    zenkoku = df[df[""] == "全国"].iloc[0].tolist()
    # Assert
    assert zenkoku == ["全国", "1.16", "1.31", "1.29", "1.25", "1.20", "1.19",
                       "1.19", "1.20", "1.18", "1.19", "1.18", "1.18", "1.17",
                       "1.18", "1.18", "1.18", "1.19", "1.19"]


def test_ocr_header_becomes_the_columns(ocr_tables):
    # Arrange
    df = ocr_tables[0][0]
    # Act
    last = df.columns[-1]
    # Assert
    assert last == "10月"


@pytest.mark.skipif(bool(_SKIP), reason=_SKIP or "ready")
def test_ocr_leaves_text_layer_pages_to_pdfplumber(text_table_pdf):
    # Arrange
    path = text_table_pdf
    # Act
    tables = _load_pdf(path, mode="tables", ocr=True)
    # Assert
    assert tables[0][0].attrs["method"] == "pdfplumber"


@pytest.mark.skipif(bool(_SKIP), reason=_SKIP or "ready")
def test_vlm_callable_is_forwarded(image_only_pdf):
    # Arrange
    calls = []

    def vlm(png: bytes) -> str:  # a real callable honouring the contract
        calls.append(len(png))
        return "<table><tr><td></td><td>10月</td></tr><tr><td>全国</td><td>1.19</td></tr></table>"

    # Act
    tables = _load_pdf(image_only_pdf, mode="tables", ocr=True, ocr_engine="vlm", vlm=vlm)
    # Assert
    assert (len(calls) > 0, tables[0][0].attrs["method"], tables[0][0].iloc[0].tolist()) == (
        True, "vlm", ["全国", "1.19"]
    )


@pytest.mark.skipif(bool(_SKIP), reason=_SKIP or "ready")
def test_numeric_option_parses_values_and_keeps_labels(image_only_pdf):
    # Arrange
    path = image_only_pdf
    # Act
    df = _load_pdf(path, mode="tables", ocr=True, ocr_engine="rapid", numeric=True)[0][0]
    # Assert
    assert (df.iloc[0, 0], df.iloc[0, 1], df.attrs["numeric"], df.attrs["page"]) == (
        "全国", 1.16, True, 0
    )
