#!/usr/bin/env python3
"""netCDF files, read by xarray."""

from importlib.util import find_spec

from scitex_dev import try_import_optional

xarray = try_import_optional("xarray")

_INSTALL = "Reading this .nc file needs {}: pip install 'scitex-io[netcdf]'"


def _load_netcdf(lpath, **kwargs):
    """Return an ``xarray.Dataset`` that is in memory; the file is closed.

    SciPy reads the classic format and h5netcdf netCDF-4. ``group=`` and the
    other options of ``xarray.load_dataset`` can be given.
    """
    if xarray is None:
        raise ImportError(_INSTALL.format("xarray"))
    try:
        return xarray.load_dataset(lpath, **kwargs)
    except (ValueError, ImportError) as error:
        missing = _missing_reader(lpath)
        if missing is None:
            raise
        raise ImportError(_INSTALL.format(missing)) from error


def _missing_reader(lpath):
    """The package that reads this kind of netCDF file, if none is installed."""
    with open(lpath, "rb") as file:
        start = file.read(8)
    if start.startswith(b"CDF"):
        needed = ["scipy"]
    elif start == b"\x89HDF\r\n\x1a\n":
        needed = ["h5netcdf", "h5py"]
    else:  # empty or another kind of file: no package helps
        return None
    if find_spec("netCDF4") is not None:  # reads both kinds
        return None
    return next((name for name in needed if find_spec(name) is None), None)


# EOF
