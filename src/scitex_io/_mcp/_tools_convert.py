#!/usr/bin/env python3
"""MCP tools that convert HDF5 files and read spreadsheet cells.

Imported at the bottom of `server.py`, like `_tools_extra.py`.
"""

import os
from typing import Any, Dict, List, Optional

from .server import mcp


@mcp.tool()
def io_migrate_h5_to_zarr(
    h5_path: str,
    zarr_path: Optional[str] = None,
    compressor: Optional[str] = "zstd",
    overwrite: bool = False,
) -> Dict[str, Any]:
    """Convert one HDF5 file into a Zarr store and check the copy. Use when the user asks to "convert .h5 to .zarr" or has HDF5 locking problems. The HDF5 file stays.

    Parameters
    ----------
    h5_path : str
        Path to the HDF5 file.
    zarr_path : str, optional
        Path of the new store. Default: the HDF5 path with `.zarr`.
    compressor : str, optional
        `zstd`, `lz4`, `gzip`, `blosc`, or null for none.
    overwrite : bool
        If True, replace an existing Zarr store after conversion and verification.
        A directory containing unrelated files is refused.
    """
    from scitex_io import migrate_h5_to_zarr

    try:
        path = migrate_h5_to_zarr(
            h5_path,
            zarr_path,
            compressor=compressor,
            overwrite=overwrite,
            show_progress=False,
        )
        return {"success": True, "path": os.path.abspath(path)}
    except Exception as e:
        return {"success": False, "error": str(e)}


@mcp.tool()
def io_migrate_h5_to_zarr_batch(
    h5_paths: List[str],
    output_dir: Optional[str] = None,
    compressor: Optional[str] = "zstd",
    overwrite: bool = False,
) -> Dict[str, Any]:
    """Convert several HDF5 files into Zarr stores, one after the other. A file that fails does not stop the others; `success` is true only when all were converted.

    Parameters
    ----------
    h5_paths : list of str
        Paths to the HDF5 files.
    output_dir : str, optional
        Folder for the stores. Default: beside each HDF5 file.
    compressor : str, optional
        `zstd`, `lz4`, `gzip`, `blosc`, or null for none.
    overwrite : bool
        If True, replace existing Zarr stores after conversion and verification.
        Directories containing unrelated files are refused.
    """
    from scitex_io import migrate_h5_to_zarr_batch

    try:
        paths = migrate_h5_to_zarr_batch(
            h5_paths, output_dir, compressor=compressor, overwrite=overwrite
        )
    except Exception as e:
        return {"success": False, "error": str(e)}
    result = {
        "success": len(paths) == len(h5_paths),
        "paths": [os.path.abspath(path) for path in paths],
    }
    if not result["success"]:
        result["error"] = (
            f"{len(h5_paths) - len(paths)} of {len(h5_paths)} files were not "
            "converted; io_migrate_h5_to_zarr on one file tells why"
        )
    return result


@mcp.tool()
def io_compress_hdf5(
    input_file: str,
    output_file: Optional[str] = None,
    compression_level: int = 4,
    overwrite: bool = False,
) -> Dict[str, Any]:
    """Write a gzip-compressed copy of an HDF5 file. Use when the user asks to "shrink" or "compress" an `.h5/.hdf5` file. The input file stays.

    Parameters
    ----------
    input_file : str
        Path to the HDF5 file.
    output_file : str, optional
        Path of the copy. Default: `<name>.compressed<ext>` beside the input.
    compression_level : int
        gzip level 1-9; higher is smaller and slower.
    overwrite : bool
        If False, an existing file at that path is refused.
    """
    from scitex_io import compress_hdf5

    base, ext = os.path.splitext(input_file)
    target = output_file or f"{base}.compressed{ext}"
    if os.path.exists(target) and not overwrite:
        return {
            "success": False,
            "error": f"{target} exists; pass overwrite=true to replace it",
        }
    try:
        compress_hdf5(input_file, target, compression_level=compression_level)
        return {
            "success": True,
            "path": os.path.abspath(target),
            "bytes_before": os.path.getsize(input_file),
            "bytes_after": os.path.getsize(target),
        }
    except Exception as e:
        return {"success": False, "error": str(e)}


@mcp.tool()
def io_read_cells(
    path: str, sheet: Optional[str] = None, max_cells: int = 500
) -> Dict[str, Any]:
    """Read the filled cells of a spreadsheet with their A1 place and the text a reader sees (`1.10`, `1.2%`). Use when a number needs its exact place as evidence; for a table use `io_load`.

    Parameters
    ----------
    path : str
        Path to an `.xlsx`, `.xlsm` or `.xls` file.
    sheet : str, optional
        Read only this sheet. Default: all sheets.
    max_cells : int
        Return at most this many cells; `truncated` says whether some are missing.
    """
    from scitex_io import read_cells

    try:
        book = read_cells(path)
        if sheet is not None and sheet not in book:
            raise KeyError(f"no sheet {sheet!r}; there are {list(book)}")
        names = list(book) if sheet is None else [sheet]
        filled = [
            (name, cell)
            for name in names
            for cell in book[name]
            if cell.value is not None and cell.value != ""
        ]
        return {
            "success": True,
            "sheets": list(book),
            "cells": [
                {
                    "sheet": name,
                    "ref": cell.ref,
                    "value": (
                        cell.value
                        if isinstance(cell.value, (str, int, float, bool))
                        else str(cell.value)
                    ),
                    "printed": cell.printed,
                }
                for name, cell in filled[:max_cells]
            ],
            "truncated": len(filled) > max_cells,
        }
    except Exception as e:
        return {"success": False, "error": str(e)}


# EOF
