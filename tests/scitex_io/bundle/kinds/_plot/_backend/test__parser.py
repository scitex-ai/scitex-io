"""validate_figure_json accepts a figure and refuses one without its size."""

import pytest

from scitex_io.bundle.kinds._plot._backend._parser import validate_figure_json


def test_a_figure_with_a_size_is_valid():
    # Arrange
    figure = {"width_mm": 180, "height_mm": 120, "axes": []}
    # Act
    valid = validate_figure_json(figure)
    # Assert
    assert valid is True


def test_a_figure_without_a_size_is_refused():
    # Arrange
    figure = {"axes": []}
    # Act
    refused = pytest.raises(ValueError)
    # Assert
    with refused:
        validate_figure_json(figure)
