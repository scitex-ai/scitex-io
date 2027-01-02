"""Page layouts in which a figure easily gets the wrong caption. All text is made up."""

import pytest

import scitex_io as sio

PAGE = (595, 842)  # A4


# Each page is a list of (kind, box, content). ``expected`` names, for each
# picture, the beginning of its caption, or None.
CASES = {
    "abbreviation_without_period": {
        "pages": [
            [
                ("picture", (60, 90, 535, 350), "growth"),
                ("text", (60, 365, 535, 405), "Fig 1. Growth at three temperatures."),
            ]
        ],
        "expected": {"growth": "Fig 1. Growth"},
    },
    "table_caption_is_not_a_figure_caption": {
        "pages": [
            [
                ("text", (60, 60, 535, 90), "Table 1. Rainfall by month."),
                ("picture", (60, 110, 535, 350), "uncaptioned"),
            ]
        ],
        "expected": {"uncaptioned": None},
    },
    # A sentence of the text begins with "Figure 2" and stands nearer to the
    # picture than the caption does.
    "sentence_that_begins_like_a_caption": {
        "pages": [
            [
                (
                    "text",
                    (60, 60, 535, 100),
                    "Figure 2 shows that the cells grew faster in warm water, as we expected.",
                ),
                ("picture", (60, 104, 535, 400), "growth"),
                (
                    "text",
                    (60, 425, 535, 465),
                    "Figure 2. Growth of the cells at three temperatures.",
                ),
            ]
        ],
        "expected": {"growth": "Figure 2. Growth"},
    },
    # Two columns. The caption of the other column begins at the height where the
    # left picture ends; the caption of the left picture comes a little later.
    "caption_of_the_other_column": {
        "pages": [
            [
                ("picture", (50, 60, 285, 300), "left"),
                ("text", (50, 330, 285, 375), "Figure 1. Weight of the mice."),
                ("picture", (310, 60, 545, 270), "right"),
                ("text", (310, 300, 545, 345), "Figure 2. Length of the mice."),
            ]
        ],
        "expected": {"left": "Figure 1. Weight", "right": "Figure 2. Length"},
    },
    # Captions stand above their pictures. The second one is nearer to the first
    # picture than the first caption is. Only the whole page shows the order:
    # nothing stands below the last picture.
    "captions_above_the_pictures": {
        "pages": [
            [
                ("text", (60, 60, 535, 90), "Figure 3. Light in the morning."),
                ("picture", (60, 110, 535, 350), "morning"),
                ("text", (60, 356, 535, 386), "Figure 4. Light in the evening."),
                ("picture", (60, 406, 535, 646), "evening"),
            ]
        ],
        "expected": {"morning": "Figure 3. Light", "evening": "Figure 4. Light"},
    },
    # A picture fills its page, and its caption opens the next page, where
    # another picture with its own caption follows.
    "caption_on_the_next_page": {
        "pages": [
            [("picture", (40, 40, 555, 800), "map")],
            [
                (
                    "text",
                    (60, 60, 535, 100),
                    "Figure 5. Map of the eleven lakes (previous page).",
                ),
                ("picture", (60, 160, 535, 420), "depth"),
                ("text", (60, 440, 535, 480), "Figure 6. Depth of the lakes."),
            ],
        ],
        "expected": {"map": "Figure 5. Map", "depth": "Figure 6. Depth"},
    },
    # Three panels are three pictures in the PDF but share one caption. The logo
    # at the top of the page has none.
    "panels_share_one_caption_and_a_logo_has_none": {
        "pages": [
            [
                ("picture", (60, 20, 150, 50), "logo"),
                ("picture", (60, 90, 210, 260), "panel A"),
                ("picture", (222, 90, 372, 260), "panel B"),
                ("picture", (384, 90, 535, 260), "panel C"),
                (
                    "text",
                    (60, 275, 535, 325),
                    "Figure 7. Sleep of the fish. (A) Day. (B) Night. (C) Both.",
                ),
            ]
        ],
        "expected": {
            "logo": None,
            "panel A": "Figure 7. Sleep",
            "panel B": "Figure 7. Sleep",
            "panel C": "Figure 7. Sleep",
        },
    },
}


def _write_pdf(path, pages):
    """Draw the pages; each picture gets its own grey, so none is shared."""
    fitz = pytest.importorskip("fitz")
    document = fitz.open()
    grey = 60
    for items in pages:
        page = document.new_page(width=PAGE[0], height=PAGE[1])
        for kind, box, content in items:
            rect = fitz.Rect(*box)
            if kind == "text":
                if page.insert_textbox(rect, content, fontsize=10) < 0:
                    raise ValueError(f"The text does not fit its box: {content}")
                continue
            if kind == "drawing":
                page.draw_rect(rect)
                continue
            size = fitz.IRect(0, 0, int(rect.width), int(rect.height))
            pixels = fitz.Pixmap(fitz.csGRAY, size)
            pixels.clear_with(grey)
            grey += 20
            page.insert_image(rect, pixmap=pixels)
    document.save(path)
    document.close()


def _named(found, pages):
    """Name each picture that was found by the place where it was drawn."""
    named = {}
    for number, items in enumerate(pages, start=1):
        for kind, box, name in items:
            if kind != "picture":
                continue
            captions = [
                pair["caption"]
                for pair in found
                if pair["page"] == number
                and all(abs(a - b) <= 2 for a, b in zip(pair["bbox"], box))
            ]
            named[name] = (
                captions[0] if len(captions) == 1 else f"found {len(captions)}"
            )
    return named


def _begins(caption, beginning):
    if caption is None or beginning is None:
        return caption is beginning
    return " ".join(caption.split()).startswith(beginning)


@pytest.mark.parametrize("name", CASES)
def test_each_picture_gets_its_own_caption(tmp_path, name):
    # Arrange
    case = CASES[name]
    _write_pdf(tmp_path / "x.pdf", case["pages"])
    # Act
    got = _named(sio.load(str(tmp_path / "x.pdf"), mode="figures"), case["pages"])
    # Assert
    wrong = {
        picture: got[picture]
        for picture, beginning in case["expected"].items()
        if not _begins(got[picture], beginning)
    }
    assert wrong == {}


# In these, more than one answer is possible, so no caption may be given.
UNCLEAR = {
    "one_caption_between_two_pictures": [
        ("picture", (60, 60, 535, 300), "upper"),
        ("text", (60, 320, 535, 350), "Figure 1. One of the two pictures."),
        ("picture", (60, 370, 535, 610), "lower"),
    ],
    "two_captions_with_the_same_number": [
        ("picture", (60, 60, 535, 260), "upper"),
        ("text", (60, 275, 535, 305), "Figure 1. Rain in spring."),
        ("picture", (60, 400, 535, 600), "lower"),
        ("text", (60, 615, 535, 645), "Figure 1. Rain in autumn."),
    ],
    "caption_beside_the_picture": [
        ("picture", (60, 60, 300, 300), "left"),
        ("text", (330, 100, 535, 160), "Figure 1. Snow in winter."),
    ],
}


@pytest.mark.parametrize("name", UNCLEAR)
def test_unclear_figures_stay_unknown(tmp_path, name):
    # Arrange
    _write_pdf(tmp_path / "x.pdf", [UNCLEAR[name]])
    # Act
    found = sio.load(str(tmp_path / "x.pdf"), mode="figures")
    # Assert
    assert {(pair["result"], pair["caption"]) for pair in found} == {("unknown", None)}


def test_short_captions_joined_by_the_reader_stay_unknown(tmp_path):
    # Arrange
    pdf = tmp_path / "columns.pdf"
    _write_pdf(
        pdf,
        [
            [
                ("picture", (50, 60, 292, 300), "left"),
                ("picture", (302, 60, 545, 300), "right"),
                ("text", (50, 310, 292, 360), "Figure 1. Left."),
                ("text", (302, 310, 545, 360), "Figure 2. Right."),
            ]
        ],
    )
    # Act
    found = sio.load(str(pdf), mode="figures")
    # Assert
    assert [(pair["result"], pair["caption"]) for pair in found] == [
        ("unknown", None),
        ("unknown", None),
    ]


def test_extracted_images_say_where_they_are_shown(tmp_path):
    # Arrange
    box = (60, 104, 535, 400)
    _write_pdf(tmp_path / "x.pdf", [[], [("picture", box, "growth")]])
    # Act
    (image,) = sio.load(
        str(tmp_path / "x.pdf"), mode="images", output_dir=str(tmp_path / "out")
    )
    # Assert
    assert (image["page"], image["bboxes"]) == (2, [pytest.approx(box, abs=2)])


def test_vector_figure_with_embedded_images_pairs_once(tmp_path):
    # Arrange
    pdf = tmp_path / "mixed.pdf"
    box = (60, 90, 535, 350)
    _write_pdf(
        pdf,
        [
            [
                ("drawing", box, ""),
                ("picture", (95, 125, 240, 245), "left inset"),
                ("picture", (325, 130, 480, 255), "right inset"),
                ("text", (60, 365, 535, 405), "Figure 1. Flow from left to right."),
            ]
        ],
    )
    # Act
    pairs = sio.load(pdf, mode="figures")
    # Assert
    assert [(pair["kind"], pair["bbox"], pair["result"]) for pair in pairs] == [
        ("drawing", pytest.approx(box, abs=2), "paired")
    ]
