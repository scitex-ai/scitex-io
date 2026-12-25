"""The traces of a drawn bar plot name the columns of its data."""

import pytest

pytest.importorskip("matplotlib")

from matplotlib.figure import Figure  # noqa: E402

from scitex_io.bundle._extractors._extract_bar import build_bar_traces  # noqa: E402


def test_a_drawn_bar_plot_gives_one_trace_with_x_and_y():
    # Arrange
    ax = Figure().subplots()
    ax.bar([1, 2, 3], [4, 5, 6])
    # Act
    traces = [t.to_dict() for t in build_bar_traces(ax, 0)]
    # Assert
    assert [sorted(t) for t in traces] == [["trace_id", "x", "y"]]
