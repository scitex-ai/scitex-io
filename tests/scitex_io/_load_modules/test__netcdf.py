"""netCDF files through load()."""

import subprocess
import sys
from importlib.util import find_spec

import numpy as np
import pytest

from scitex_io import load

xarray = pytest.importorskip("xarray")


@pytest.fixture
def weather():
    values = np.array([[12.5, 13.75], [11.5, np.nan]], dtype="float32")
    return xarray.Dataset(
        {"temperature": (("latitude", "time"), values, {"units": "degC"})},
        coords={"latitude": [35.0, 36.0], "time": np.array(["2020-01-01", "2020-01-02"], "M8[ns]")},
        attrs={"title": "Made for a test"},
    )


@pytest.mark.parametrize(
    ("engine", "needed"), [("scipy", "scipy"), ("h5netcdf", "h5netcdf")]
)
def test_a_dataset_is_read_whole(tmp_path, weather, engine, needed):
    # Arrange
    pytest.importorskip(needed)
    path = tmp_path / "weather.nc"
    weather.to_netcdf(path, engine=engine)
    # Act
    result = load(path)
    # Assert
    assert result.identical(weather)


def test_the_file_is_closed_after_reading(tmp_path, weather):
    # Arrange
    pytest.importorskip("scipy")
    path = tmp_path / "weather.nc"
    weather.to_netcdf(path, engine="scipy")
    result = load(path)
    # Act
    path.unlink()
    # Assert
    assert float(result["temperature"][0, 0]) == 12.5


def test_one_group_can_be_read(tmp_path, weather):
    # Arrange
    pytest.importorskip("h5netcdf")
    path = tmp_path / "weather.nc"
    weather.to_netcdf(path, engine="h5netcdf", group="japan")
    # Act
    result = load(path, group="japan")
    # Assert
    assert result.identical(weather)


@pytest.mark.parametrize(
    ("hidden", "start"),
    [
        ("xarray", b"CDF\x01"),
        ("scipy", b"CDF\x01"),
        ("h5netcdf", b"\x89HDF\r\n\x1a\n"),
        pytest.param(
            "h5py",
            b"\x89HDF\r\n\x1a\n",
            marks=pytest.mark.skipif(find_spec("h5netcdf") is None, reason="needs h5netcdf"),
        ),
    ],
)
def test_a_missing_package_is_named_with_the_install_line(tmp_path, hidden, start):
    # Arrange
    path = tmp_path / "weather.nc"
    path.write_bytes(start)
    code = (
        "import sys\n"
        f"for name in ('netCDF4', {hidden!r}): sys.modules[name] = None\n"
        "from scitex_io import load\n"
        f"load({str(path)!r})\n"
    )
    # Act
    told = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True).stderr
    # Assert
    assert f"needs {hidden}: pip install 'scitex-io[netcdf]'" in told


@pytest.mark.parametrize("content", [b"", b"no netCDF at all"])
def test_a_wrong_file_is_not_called_a_missing_package(tmp_path, content):
    # Arrange
    path = tmp_path / "weather.nc"
    path.write_bytes(content)
    message = ""
    # Act
    try:
        load(path)
    except Exception as error:
        message = f"{type(error).__name__}: {error}"
    # Assert
    assert message and "needs h5netcdf" not in message
