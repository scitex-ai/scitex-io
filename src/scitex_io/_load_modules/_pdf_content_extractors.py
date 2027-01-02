#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# Timestamp: "2025-10-06 10:27:52 (ywatanabe)"
# File: ~/proj/scitex-io/src/scitex_io/_load_modules/_pdf_content_extractors.py
# ----------------------------------------
from __future__ import annotations

import os

__FILE__ = __file__
__DIR__ = os.path.dirname(__FILE__)
# ----------------------------------------

"""
Content extraction functions for PDF loading:
tables, images, sections, and metadata.
"""

import scitex_logging as slogging
import re
from typing import Any, Dict, List

# Module-level handle so tests can `mock.patch(<module>.fitz)`.
from scitex_dev import try_import_optional

from ._pdf_text_extractors import _OCR_MIN_TEXT_CHARS, _extract_text
from ._pdf_utils import (
    FITZ_AVAILABLE,
    PANDAS_AVAILABLE,
    PDFPLUMBER_AVAILABLE,
    PYPDF2_AVAILABLE,
    _calculate_file_hash,
    _clean_pdf_text,
)

fitz = try_import_optional("fitz")

logger = slogging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Table extraction
# ---------------------------------------------------------------------------
def _extract_tables(
    lpath: str,
    table_settings: Dict = None,
    ocr: bool = False,
    vlm=None,
    ocr_dpi: int = 300,
    ocr_engine: str = "auto",
    numeric: bool = False,
    pages=None,
) -> Dict[int, List["pd.DataFrame"]]:
    """
    Extract tables from PDF as pandas DataFrames.

    Pages with a text layer are read by pdfplumber. With ``ocr=True``, a page
    whose text layer is empty (a scanned / image-only page, fewer than
    ``_OCR_MIN_TEXT_CHARS`` non-whitespace characters) is rendered at
    ``ocr_dpi`` and read by ``scitex_cv.read_tables`` instead: on such a page
    pdfplumber can only return the picture frame.

    Every DataFrame carries its provenance in ``df.attrs``:

    - ``page``: 0-based page index (same as the dict key)
    - ``bbox``: ``[x0, top, x1, bottom]`` in PDF points, top-left origin
      (pdfplumber's convention), for both methods
    - ``method``: ``"pdfplumber"``, or scitex_cv's ``"rapid"`` / ``"vlm"`` /
      ``"rapid+vlm"``
    - OCR tables also carry ``bbox_px``, ``dpi``, ``ok``, ``warnings``,
      ``notes`` and ``html``. ``ok`` is False when a consistency check
      failed or two engines disagreed: read ``warnings`` before trusting a
      value.

    Args:
        lpath: Path to the PDF.
        table_settings: pdfplumber table settings.
        ocr: Read image-only pages with scitex_cv.read_tables.
        vlm: Optional ``png_bytes -> html`` callable, passed to
            ``scitex_cv.read_tables`` as the fallback / cross-check engine.
        ocr_dpi: Render resolution for image-only pages.
        ocr_engine: ``"auto"`` / ``"rapid"`` / ``"vlm"`` (scitex_cv engines).
        numeric: Convert every cell that is exactly one printed number to
            float (``scitex_cv.parse_number``: full-width digits, thousands
            commas, ``-``/``−``/``△``/``▲`` negatives, ``%`` dropped
            unscaled). Other cells stay strings. Default False: values as
            printed.
        pages: 0-based page numbers to read, as in the result; None reads all.

    Returns:
        Dict mapping 0-based page numbers to lists of DataFrames.
    """
    if not PDFPLUMBER_AVAILABLE:
        raise ImportError(
            "pdfplumber required for table extraction. Install with:\n"
            "  pip install pdfplumber pandas"
        )

    if not PANDAS_AVAILABLE:
        raise ImportError("pandas required for table extraction")

    import pandas as pd
    try:
        import pdfplumber
    except ImportError:  # optional: pip install scitex-io[dev]
        pdfplumber = None

    tables_dict = {}
    table_settings = table_settings or {}
    reader = _table_ocr_reader() if ocr else None
    to_number = _number_parser() if numeric else None

    try:
        with pdfplumber.open(lpath) as pdf:
            for page_num in _chosen_pages(pages, len(pdf.pages)):
                page = pdf.pages[page_num]
                if reader is not None:
                    layer = page.extract_text() or ""
                    if len("".join(layer.split())) < _OCR_MIN_TEXT_CHARS:
                        dfs = _ocr_page_tables(
                            lpath, page_num, reader, vlm, ocr_dpi, ocr_engine
                        )
                        if to_number is not None:
                            dfs = [_to_numeric(df, to_number) for df in dfs]
                        if dfs:
                            tables_dict[page_num] = dfs
                        continue

                # pdfplumber's find_tables() takes a single `table_settings`
                # dict — NOT **kwargs. find_tables() + extract() is what
                # extract_tables() does internally; it also gives the bbox.
                found = (
                    page.find_tables(table_settings=table_settings)
                    if table_settings
                    else page.find_tables()
                )

                dfs = []
                for tbl in found:
                    table = tbl.extract()
                    if table and len(table) > 0:
                        if len(table) > 1 and all(
                            isinstance(cell, str) for cell in table[0] if cell
                        ):
                            df = pd.DataFrame(table[1:], columns=table[0])
                        else:
                            df = pd.DataFrame(table)

                        df = (
                            df.replace("", None)
                            .dropna(how="all", axis=1)
                            .dropna(how="all", axis=0)
                        )

                        if not df.empty:
                            df.attrs.update(
                                {
                                    "page": page_num,
                                    "bbox": [float(v) for v in tbl.bbox],
                                    "method": "pdfplumber",
                                }
                            )
                            if to_number is not None:
                                df = _to_numeric(df, to_number)
                            dfs.append(df)

                if dfs:
                    tables_dict[page_num] = dfs

        logger.info(f"Extracted tables from {len(tables_dict)} pages")
        return tables_dict

    except Exception as e:
        logger.error(f"Error extracting tables: {e}")
        raise


def _chosen_pages(pages, count):
    if pages is None:
        return range(count)
    chosen = sorted(set(pages))
    if chosen and not 0 <= chosen[0] <= chosen[-1] < count:
        raise IndexError(f"The PDF has {count} page(s); a chosen page is not among them.")
    return chosen


def _number_parser():
    """``scitex_cv.parse_number``, or ImportError naming the install."""
    scitex_cv = try_import_optional("scitex_cv")
    parse = getattr(scitex_cv, "parse_number", None) if scitex_cv else None
    if parse is None:
        raise ImportError(
            "numeric=True needs scitex_cv.parse_number. Install with: "
            "pip install 'scitex-cv[tables]>=0.5.0'"
        )
    return parse


def _to_numeric(df, parse):
    """Cells that are exactly one printed number become float; attrs kept."""
    attrs = dict(df.attrs)
    out = df.astype(object).map(
        lambda v: (parse(v) if parse(v) is not None else v) if isinstance(v, str) else v
    )
    out.attrs.update(attrs)
    out.attrs["numeric"] = True
    return out


def _table_ocr_reader():
    """``scitex_cv.read_tables``, or ImportError naming the install."""
    if not FITZ_AVAILABLE or fitz is None:
        raise ImportError(
            "PyMuPDF (fitz) is required to render PDF pages for table OCR. "
            "Install with: pip install PyMuPDF"
        )
    scitex_cv = try_import_optional("scitex_cv")
    reader = getattr(scitex_cv, "read_tables", None) if scitex_cv else None
    if reader is None:
        raise ImportError(
            "Table OCR was requested (mode='tables', ocr=True) but "
            "scitex_cv.read_tables is not available. Install with: "
            "pip install 'scitex-cv[tables]>=0.5.0', then fetch its models once with "
            "`scitex-cv models fetch`"
        )
    return reader


def _ocr_page_tables(lpath, page_num, reader, vlm, dpi, engine) -> List:
    """Render one page and read its tables with scitex_cv.read_tables."""
    import numpy as np

    doc = fitz.open(lpath)
    try:
        pix = doc[page_num].get_pixmap(dpi=dpi, colorspace=fitz.csRGB, alpha=False)
        img = np.frombuffer(pix.samples, dtype=np.uint8).reshape(
            pix.height, pix.width, 3
        )
    finally:
        doc.close()
    scale = 72.0 / dpi
    dfs = []
    for table in reader(img, engine=engine, vlm=vlm):
        df = table.df
        bbox_px = [float(v) for v in table.bbox] if table.bbox is not None else None
        df.attrs.update(
            {
                "page": page_num,
                "bbox": [v * scale for v in bbox_px] if bbox_px else None,
                "bbox_px": bbox_px,
                "dpi": dpi,
                "method": table.method,
                "ok": table.ok,
                "warnings": list(table.warnings),
                "notes": list(table.notes),
                "html": table.html,
            }
        )
        if table.warnings:
            logger.warning(
                f"page {page_num}: table read by {table.method} failed checks: "
                + "; ".join(table.warnings)
            )
        dfs.append(df)
    return dfs


# ---------------------------------------------------------------------------
# Image extraction
# ---------------------------------------------------------------------------
def _extract_images(
    lpath: str, output_dir: str = None, save_as_jpg: bool = True
) -> List[Dict[str, Any]]:
    """
    Extract images from PDF with metadata.

    Args:
        lpath: Path to PDF file
        output_dir: Directory to save images (optional)
        save_as_jpg: If True, convert all images to JPG format (default: True)

    Returns:
        List of dicts containing image metadata and paths. ``page`` counts from 1;
        ``bboxes`` holds (x0, y0, x1, y1) in points from the top left of the page
        for each place where the image is shown, none if it is not shown.
    """
    if not FITZ_AVAILABLE:
        raise ImportError(
            "PyMuPDF (fitz) required for image extraction. Install with:\n"
            "  pip install PyMuPDF"
        )

    images_info = []

    try:
        doc = fitz.open(lpath)

        for page_num, page in enumerate(doc):
            image_list = page.get_images()

            for img_index, img in enumerate(image_list):
                xref = img[0]
                base_image = doc.extract_image(xref)
                image_bytes = base_image["image"]
                original_ext = base_image["ext"]

                image_info = {
                    "page": page_num + 1,
                    "index": img_index,
                    "bboxes": [tuple(box) for box in page.get_image_rects(xref)],
                    "width": base_image["width"],
                    "height": base_image["height"],
                    "colorspace": base_image["colorspace"],
                    "bpc": base_image["bpc"],
                    "original_ext": original_ext,
                    "size_bytes": len(image_bytes),
                }

                if output_dir:
                    _save_image(
                        image_bytes,
                        original_ext,
                        page_num,
                        img_index,
                        output_dir,
                        save_as_jpg,
                        image_info,
                    )

                images_info.append(image_info)

        doc.close()

        logger.info(f"Extracted {len(images_info)} images from PDF")
        return images_info

    except Exception as e:
        logger.error(f"Error extracting images: {e}")
        raise


def _save_image(
    image_bytes: bytes,
    original_ext: str,
    page_num: int,
    img_index: int,
    output_dir: str,
    save_as_jpg: bool,
    image_info: Dict,
) -> None:
    """Save a single extracted image to disk, updating image_info in place."""
    os.makedirs(output_dir, exist_ok=True)

    if save_as_jpg and original_ext not in ["jpg", "jpeg"]:
        try:
            import io

            from PIL import Image

            img_pil = Image.open(io.BytesIO(image_bytes))

            if img_pil.mode in ("RGBA", "LA", "P"):
                background = Image.new("RGB", img_pil.size, (255, 255, 255))
                if img_pil.mode == "P":
                    img_pil = img_pil.convert("RGBA")
                mask = img_pil.split()[-1] if img_pil.mode == "RGBA" else None
                background.paste(img_pil, mask=mask)
                img_pil = background
            elif img_pil.mode != "RGB":
                img_pil = img_pil.convert("RGB")

            filename = f"page_{page_num + 1}_img_{img_index}.jpg"
            filepath = os.path.join(output_dir, filename)
            img_pil.save(filepath, "JPEG", quality=95)
            image_info["ext"] = "jpg"

        except ImportError:
            logger.warning(
                "PIL not available for image conversion. "
                "Install with: pip install Pillow"
            )
            filename = f"page_{page_num + 1}_img_{img_index}.{original_ext}"
            filepath = os.path.join(output_dir, filename)
            with open(filepath, "wb") as img_file:
                img_file.write(image_bytes)
            image_info["ext"] = original_ext
    else:
        ext = "jpg" if original_ext == "jpeg" else original_ext
        filename = f"page_{page_num + 1}_img_{img_index}.{ext}"
        filepath = os.path.join(output_dir, filename)
        with open(filepath, "wb") as img_file:
            img_file.write(image_bytes)
        image_info["ext"] = ext

    image_info["filepath"] = filepath
    image_info["filename"] = filename


# ---------------------------------------------------------------------------
# Section extraction
# ---------------------------------------------------------------------------
def _parse_sections(text: str) -> Dict[str, str]:
    """
    Parse text into sections based on IMRaD structure.

    Sections: frontpage, abstract, introduction, methods, results,
    discussion, references.
    """
    sections = {}
    current_section = "frontpage"
    current_text = []

    section_patterns = [
        r"^abstract\s*$",
        r"^summary\s*$",
        r"^introduction\s*$",
        r"^background\s*$",
        r"^methods?\s*$",
        r"^materials?\s+and\s+methods?\s*$",
        r"^methodology\s*$",
        r"^results?\s*$",
        r"^discussion\s*$",
        r"^references?\s*$",
    ]

    lines = text.split("\n")

    for line in lines:
        line_lower = line.lower().strip()
        line_stripped = line.strip()

        is_header = False
        for pattern in section_patterns:
            if re.match(pattern, line_lower):
                if len(line_stripped) < 50:
                    if current_text:
                        sections[current_section] = "\n".join(current_text).strip()

                    current_section = line_lower.strip()
                    current_text = []
                    is_header = True
                    break

        if not is_header:
            current_text.append(line)

    if current_text:
        sections[current_section] = "\n".join(current_text).strip()

    return sections


def _extract_sections(lpath: str, backend: str, clean: bool) -> Dict[str, str]:
    """Extract text organized by sections."""
    text = _extract_text(lpath, backend, clean=False)
    sections = _parse_sections(text)

    if clean:
        for section, content in sections.items():
            sections[section] = _clean_pdf_text(content)

    return sections


# ---------------------------------------------------------------------------
# Metadata extraction
# ---------------------------------------------------------------------------
def _extract_metadata(lpath: str, backend: str) -> Dict[str, Any]:
    """Extract PDF metadata."""
    metadata = {
        "file_path": lpath,
        "file_name": os.path.basename(lpath),
        "file_size": os.path.getsize(lpath),
        "backend": backend,
    }

    if backend == "fitz" and FITZ_AVAILABLE:
        _extract_metadata_fitz(lpath, metadata)
    elif backend == "pdfplumber" and PDFPLUMBER_AVAILABLE:
        _extract_metadata_pdfplumber(lpath, metadata)
    elif backend == "pypdf2" and PYPDF2_AVAILABLE:
        _extract_metadata_pypdf2(lpath, metadata)

    metadata["md5_hash"] = _calculate_file_hash(lpath)
    return metadata


def _extract_metadata_fitz(lpath: str, metadata: Dict) -> None:
    """Populate metadata dict using fitz backend (in-place)."""

    try:
        doc = fitz.open(lpath)
        pdf_metadata = doc.metadata

        metadata.update(
            {
                "title": pdf_metadata.get("title", ""),
                "author": pdf_metadata.get("author", ""),
                "subject": pdf_metadata.get("subject", ""),
                "keywords": pdf_metadata.get("keywords", ""),
                "creator": pdf_metadata.get("creator", ""),
                "producer": pdf_metadata.get("producer", ""),
                "creation_date": str(pdf_metadata.get("creationDate", "")),
                "modification_date": str(pdf_metadata.get("modDate", "")),
                "pages": len(doc),
                "encrypted": doc.is_encrypted,
            }
        )

        doc.close()

    except Exception as e:
        logger.error(f"Error extracting metadata with fitz: {e}")


def _extract_metadata_pdfplumber(lpath: str, metadata: Dict) -> None:
    """Populate metadata dict using pdfplumber backend (in-place)."""
    try:
        import pdfplumber
    except ImportError:  # optional: pip install scitex-io[dev]
        pdfplumber = None

    try:
        with pdfplumber.open(lpath) as pdf:
            metadata["pages"] = len(pdf.pages)
            if hasattr(pdf, "metadata"):
                metadata.update(pdf.metadata)
    except Exception as e:
        logger.error(f"Error extracting metadata with pdfplumber: {e}")


def _extract_metadata_pypdf2(lpath: str, metadata: Dict) -> None:
    """Populate metadata dict using pypdf backend (in-place)."""
    try:
        import pypdf as PyPDF2  # type: ignore[import-not-found]
    except ImportError:  # optional: pip install scitex-io[dev]
        PyPDF2 = None

    try:
        reader = PyPDF2.PdfReader(lpath)

        if reader.metadata:
            metadata.update(
                {
                    "title": reader.metadata.get("/Title", ""),
                    "author": reader.metadata.get("/Author", ""),
                    "subject": reader.metadata.get("/Subject", ""),
                    "creator": reader.metadata.get("/Creator", ""),
                    "producer": reader.metadata.get("/Producer", ""),
                    "creation_date": str(reader.metadata.get("/CreationDate", "")),
                    "modification_date": str(reader.metadata.get("/ModDate", "")),
                }
            )

        metadata["pages"] = len(reader.pages)
        metadata["encrypted"] = reader.is_encrypted

    except Exception as e:
        logger.error(f"Error extracting metadata with PyPDF2: {e}")


# EOF
