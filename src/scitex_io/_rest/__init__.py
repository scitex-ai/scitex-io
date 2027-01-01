#!/usr/bin/env python3
"""The Web API and agent tools of scitex-io, declared once for any SciTeX host.

``io.tables.read`` is ``POST /api/v1/io/tables/read`` and the tool
``io_tables_read``: it reads the tables of one PDF in a project.
"""

try:
    from scitex_sdk.app.api_ops import ApiOperation, build_plugin
    from scitex_sdk.app.api_plugin import ApiError, ApiField, ApiSchema
except ImportError as exc:  # optional: pip install scitex-io[server]
    raise ImportError(
        "scitex_io._rest needs scitex-sdk. Install with: pip install 'scitex-io[server]'"
    ) from exc

OPERATIONS = (
    ApiOperation(
        "io",
        "tables",
        "read",
        "scitex_io._rest._handlers:read_tables",
        summary="Read the tables of a PDF in the project, as rows of cells",
        item=False,
        read_only=True,
        project_scoped=True,
        params=(
            ApiField("path", "string", True, "PDF inside the project, e.g. data/report.pdf"),
            ApiField("page", "integer", False, "One page, counted from 1; default: all pages"),
            ApiField("ocr", "boolean", False, "Read a scanned page from its picture; needs page"),
            ApiField("numeric", "boolean", False, "Give cells that are one number as numbers"),
        ),
        response=ApiSchema("Tables", (ApiField("path"), ApiField("tables", "array"))),
        errors=(
            ApiError("io.file_not_found", 404, "No such file in the project"),
            ApiError("io.path_outside_project", 422, "The path leaves the project"),
            ApiError("io.not_readable", 422, "The file cannot be read as a PDF"),
            ApiError("io.invalid_request", 400, "The page or the options do not fit"),
            ApiError("io.reader_missing", 503, "The host lacks a package for this"),
        ),
        compute_cost="heavy",
    ),
)

PLUGIN = build_plugin("io", "SciTeX IO API", "1", OPERATIONS)

__all__ = ["OPERATIONS", "PLUGIN"]

# EOF
