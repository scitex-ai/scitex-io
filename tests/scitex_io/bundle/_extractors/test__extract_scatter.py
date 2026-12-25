"""The traces of a drawn scatter plot name the columns of its data."""

import pytest

pytest.importorskip("matplotlib")

from matplotlib.figure import Figure  # noqa: E402

from scitex_io.bundle._extractors._extract_scatter import build_scatter_traces  # noqa: E402


def test_a_drawn_scatter_plot_gives_one_trace_with_x_and_y():
    # Arrange
    ax = Figure().subplots()
    ax.scatter([1, 2, 3], [4, 5, 6])
    # Act
    traces = [t.to_dict() for t in build_scatter_traces(ax, 0)]
    # Assert
    assert [sorted(t) for t in traces] == [["trace_id", "x", "y"]]
