"""netCDF files through load()."""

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
