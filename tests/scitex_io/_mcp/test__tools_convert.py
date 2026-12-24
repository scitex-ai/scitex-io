"""The MCP tools that convert HDF5 files and read spreadsheet cells."""

import asyncio
import json

import h5py
import numpy as np
import openpyxl
import pytest
import zarr

from scitex_io._mcp import _tools_convert as tools
from scitex_io._mcp.server import mcp

VALUES = np.arange(1000.0)


@pytest.fixture
def h5_file(tmp_path):
    path = tmp_path / "signal.h5"
    with h5py.File(path, "w") as h5:
        h5["group/x"] = VALUES
    return path


@pytest.fixture
def spreadsheet(tmp_path):
    book = openpyxl.Workbook()
    sheet = book.active
    sheet.title = "Prices"
    sheet["B2"] = 1.1
    sheet["B2"].number_format = "0.00"
    sheet["C3"] = "note"
    book.create_sheet("Other")["A1"] = 7
    path = tmp_path / "prices.xlsx"
    book.save(path)
    return path


@pytest.mark.parametrize(
    "name",
    [
        "io_migrate_h5_to_zarr",
        "io_migrate_h5_to_zarr_batch",
        "io_compress_hdf5",
        "io_read_cells",
    ],
)
def test_server_offers_the_tool(name):
    # Arrange
    offered = asyncio.run(mcp.list_tools())
    # Act
    names = {tool.name for tool in offered}
    # Assert
    assert name in names


def test_migrated_store_holds_the_same_values(h5_file):
    # Arrange
    result = tools.io_migrate_h5_to_zarr(str(h5_file))
    # Act
    stored = zarr.open(result["path"], mode="r")["group/x"][:]
    # Assert
    assert np.array_equal(stored, VALUES)


def test_migration_does_not_replace_an_existing_store(h5_file):
    # Arrange
    tools.io_migrate_h5_to_zarr(str(h5_file))
    # Act
    second = tools.io_migrate_h5_to_zarr(str(h5_file))
    # Assert
    assert "already exists" in second["error"]


def test_batch_converts_every_file(h5_file, tmp_path):
    # Arrange
    other = tmp_path / "other.h5"
    other.write_bytes(h5_file.read_bytes())
    # Act
    result = tools.io_migrate_h5_to_zarr_batch(
        [str(h5_file), str(other)], output_dir=str(tmp_path / "out")
    )
    # Assert
    assert result == {
        "success": True,
        "paths": [
            str(tmp_path / "out" / "signal.zarr"),
            str(tmp_path / "out" / "other.zarr"),
        ],
    }


def test_batch_with_a_missing_file_is_no_success(h5_file, tmp_path):
    # Arrange
    files = [str(h5_file), str(tmp_path / "absent.h5")]
    # Act
    result = tools.io_migrate_h5_to_zarr_batch(files)
    # Assert
    assert (result["success"], len(result["paths"]), result["error"][:6]) == (
        False,
        1,
        "1 of 2",
    )


def test_compressed_copy_holds_the_same_values(h5_file):
    # Arrange
    result = tools.io_compress_hdf5(str(h5_file))
    # Act
    with h5py.File(result["path"], "r") as h5:
        stored = h5["group/x"][:]
    # Assert
    assert np.array_equal(stored, VALUES)


def test_compression_does_not_replace_an_existing_file(h5_file, tmp_path):
    # Arrange
    target = tmp_path / "kept.h5"
    target.write_text("mine")
    # Act
    tools.io_compress_hdf5(str(h5_file), str(target))
    # Assert
    assert target.read_text() == "mine"


def test_compression_of_a_missing_file_leaves_nothing(tmp_path):
    # Arrange
    missing = str(tmp_path / "absent.h5")
    # Act
    result = tools.io_compress_hdf5(missing)
    # Assert
    assert (result["success"], list(tmp_path.iterdir())) == (False, [])


def test_cells_carry_place_and_printed_form(spreadsheet):
    # Arrange
    path = str(spreadsheet)
    # Act
    result = tools.io_read_cells(path, sheet="Prices")
    # Assert
    assert result["cells"][0] == {
        "sheet": "Prices",
        "ref": "B2",
        "value": 1.1,
        "printed": "1.10",
    }


def test_cells_say_when_some_are_missing(spreadsheet):
    # Arrange
    path = str(spreadsheet)
    # Act
    result = tools.io_read_cells(path, max_cells=2)
    # Assert
    assert (len(result["cells"]), result["truncated"]) == (2, True)


def test_unknown_sheet_names_the_sheets_there_are(spreadsheet):
    # Arrange
    path = str(spreadsheet)
    # Act
    result = tools.io_read_cells(path, sheet="Absent")
    # Assert
    assert "Prices" in result["error"]


def test_cells_of_every_kind_can_be_sent_as_json(tmp_path):
    # Arrange
    import datetime

    book = openpyxl.Workbook()
    book.active["A1"] = datetime.date(2026, 1, 2)
    path = tmp_path / "dates.xlsx"
    book.save(path)
    # Act
    sent = json.dumps(tools.io_read_cells(str(path)))
    # Assert
    assert "2026-01-02" in sent
