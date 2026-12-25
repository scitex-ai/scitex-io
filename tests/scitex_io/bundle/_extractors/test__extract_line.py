"""The traces of a drawn line plot name the columns of its data."""

import pytest

pytest.importorskip("matplotlib")

from matplotlib.figure import Figure  # noqa: E402

from scitex_io.bundle._extractors._extract_line import build_line_traces  # noqa: E402


def test_a_line_with_a_label_gives_one_trace_with_x_and_y():
    # Arrange
    ax = Figure().subplots()
    ax.plot([1, 2, 3], [4, 5, 6], label="dose")
    ax.plot([1, 2, 3], [6, 5, 4])
    # Act
    traces = [t.to_dict() for t in build_line_traces(ax, 0)]
    # Assert
    assert [sorted(t) for t in traces] == [["trace_id", "x", "y"]]
