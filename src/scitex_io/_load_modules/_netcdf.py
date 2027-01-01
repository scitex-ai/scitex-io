#!/usr/bin/env python3
"""netCDF files, read by xarray."""

from scitex_dev import try_import_optional

xarray = try_import_optional("xarray")


def _load_netcdf(lpath, **kwargs):
    """Return an ``xarray.Dataset`` that is in memory; the file is closed.

    SciPy reads the classic format and h5netcdf netCDF-4. ``group=`` and the
    other options of ``xarray.load_dataset`` can be given.
    """
    if xarray is None:
        raise ImportError("Reading .nc needs: pip install 'scitex-io[netcdf]'")
    return xarray.load_dataset(lpath, **kwargs)


# EOF
