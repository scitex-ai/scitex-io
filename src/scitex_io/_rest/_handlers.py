#!/usr/bin/env python3
"""Handlers of the ``tables`` resource (see :mod:`scitex_io._rest`)."""

import numbers

import pandas as pd

try:
    from scitex_sdk.app.api_exec import ApiProblem
    from scitex_sdk.host import AccessError
except ImportError as exc:  # optional: pip install scitex-io[server]
    raise ImportError(
        "scitex_io._rest needs scitex-sdk. Install with: pip install 'scitex-io[server]'"
    ) from exc

from .._load_modules._pdf import _load_pdf


def _pdf_in(project, relative):
    try:
        path = project.path(relative)
    except (AccessError, ValueError):  # ValueError: a zero byte in the name
        raise ApiProblem(
            422, "io.path_outside_project", "The path must stay inside the project."
        ) from None
    try:
        if not path.is_file():
            raise ApiProblem(404, "io.file_not_found", f"No file {relative!r} in the project.")
        with path.open("rb") as file:
            start = file.read(1024)
    except OSError:  # no permission, a name that is too long
        raise ApiProblem(422, "io.not_readable", "The file cannot be opened.") from None
    if b"%PDF-" not in start:
        raise ApiProblem(422, "io.not_readable", f"{relative!r} is no PDF file.")
    return path


def _cell(value):
    if pd.isna(value):
        return None
    return float(value) if isinstance(value, numbers.Real) else str(value)


def _as_json(table):
    """Names may repeat or be missing in a PDF, so rows are lists, not objects."""
    names = list(table.columns)
    unnamed = all(isinstance(name, numbers.Integral) for name in names)
    return {
        "page": table.attrs["page"] + 1,
        "columns": None if unnamed else [_cell(name) for name in names],
        "rows": [list(map(_cell, row)) for row in table.itertuples(index=False, name=None)],
        "method": table.attrs["method"],
        "warnings": list(table.attrs.get("warnings", [])),
    }


def read_tables(call):
    """``io.tables.read``. A request is not recorded as a step of an analysis,
    so this does not go through ``scitex_io.load`` and its observers."""
    relative, page = call.params["path"], call.params.get("page")
    ocr, numeric = call.params.get("ocr", False), call.params.get("numeric", False)
    if ocr and page is None:
        # Reading a picture takes seconds for each page.
        raise ApiProblem(400, "io.invalid_request", "With ocr, give the page to read.")
    path = _pdf_in(call.project, relative)
    pages = None if page is None else [page - 1]
    try:
        found = _load_pdf(str(path), mode="tables", ocr=ocr, numeric=numeric, pages=pages)
    except ImportError as error:
        # Not the text of the error: it can name a folder of the host.
        raise ApiProblem(
            503,
            "io.reader_missing",
            "This host lacks a package: pdfplumber for tables, scitex-cv[tables] for numeric, "
            "and with ocr also PyMuPDF and the models of scitex-cv.",
        ) from error
    except IndexError as error:
        raise ApiProblem(400, "io.invalid_request", str(error)) from error
    except Exception as error:  # the PDF packages raise many kinds
        raise ApiProblem(
            422, "io.not_readable", f"{relative!r} cannot be read as a PDF."
        ) from error
    return {"path": relative, "tables": [_as_json(t) for page in found.values() for t in page]}


# EOF
