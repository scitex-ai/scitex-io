"""Tests of the public PDF caption helper."""

import pytest

from scitex_io.pdf import match_caption


@pytest.mark.parametrize(
    "line, kind",
    [
        ("Figure 2. Growth of the cells", "Figure"),
        ("Fig. S3: Light", "Fig."),
        ("Fig 1. Growth at three temperatures", "Fig"),
        ("Fig 1 shows the results", None),
        ("Table 1", "Table"),
        ("図 4.1 温度", None),
        ("図 4. 温度", "図"),
        ("Figure 2 shows that the cells grew", None),
        ("Figure 2.5 shows that the cells grew", None),
        ("The cells of Figure 2.", None),
    ],
)
def test_match_caption_tells_captions_from_sentences(line, kind):
    # Arrange
    # Act
    found = match_caption(line)
    # Assert
    assert (found and found["kind"]) == kind
