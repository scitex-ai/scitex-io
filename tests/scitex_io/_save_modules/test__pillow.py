"""Pictures are encoded in memory and written by Python."""

import numpy as np
import pytest
from PIL import Image

from scitex_io._save_modules._pillow import write_picture


@pytest.mark.parametrize("suffix", [".png", ".tif", ".JPG", ".gif", ".bmp"])
def test_suffix_gives_the_format(tmp_path, suffix):
    # Arrange
    image = Image.fromarray(np.zeros((4, 6), dtype="uint8"))
    # Act
    write_picture(image, tmp_path / f"x{suffix}")
    # Assert
    assert Image.open(tmp_path / f"x{suffix}").size == (6, 4)


def test_options_reach_pillow(tmp_path):
    # Arrange
    image = Image.fromarray(np.zeros((4, 6), dtype="uint8"))
    # Act
    write_picture(image, tmp_path / "x.png", dpi=(300, 300))
    # Assert
    assert round(Image.open(tmp_path / "x.png").info["dpi"][0]) == 300
