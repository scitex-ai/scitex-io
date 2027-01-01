"""Animated PNG files through save() and load()."""

import pytest

from scitex_io import load, save

Image = pytest.importorskip("PIL.Image")
PngInfo = pytest.importorskip("PIL.PngImagePlugin").PngInfo


def _pictures(mode):
    pictures = []
    for k in range(3):
        picture = Image.new("RGBA", (6, 6), (60 * k, 90, 200, 255 - 100 * k)).convert(mode)
        picture.putpixel((k, k), picture.getpixel((5, 5)) if k == 0 else 1 if mode in "PL" else 0)
        pictures.append(picture)
    return pictures


@pytest.fixture
def source(tmp_path):
    def make(mode="RGB", **options):
        first, *others = _pictures(mode)
        path = tmp_path / "source.png"
        options = {"duration": [100, 200, 300], "loop": 2, **options}
        first.save(path, save_all=True, append_images=others, **options)
        return path

    return make


def _content(path):
    """Pixels and time of each picture, and how often they are shown."""
    with Image.open(path) as image:
        pictures = []
        for index in range(image.n_frames):
            image.seek(index)
            pictures.append((image.convert("RGBA").tobytes(), image.info.get("duration")))
        return pictures, image.info.get("loop"), image.info.get("default_image")


@pytest.mark.parametrize(
    ("mode", "options"),
    [
        *[(mode, {}) for mode in ("RGB", "RGBA", "P", "L")],
        ("RGBA", {"blend": 1}),
        ("RGBA", {"disposal": 1}),
        ("RGBA", {"disposal": 2}),
        ("RGB", {"default_image": True, "duration": [100, 200]}),
        ("RGBA", {"default_image": True, "duration": [100, 200]}),
    ],
)
def test_an_animated_png_keeps_pictures_and_times(tmp_path, source, mode, options):
    # Arrange
    path = source(mode, **options)
    with load(path) as image:
        # Act
        copy = save(image, tmp_path / "copy.png", verbose=False)
    # Assert
    assert _content(copy) == _content(path)


def test_a_change_of_the_first_picture_is_saved_and_stays(tmp_path, source):
    # Arrange
    path = source()
    with load(path) as image:
        image.putpixel((3, 3), (1, 2, 3))
        # Act
        copy = save(image, tmp_path / "copy.png", verbose=False)
        left = image.convert("RGBA").tobytes()
    content, before = _content(copy)[0], _content(path)[0]
    # Assert
    assert (content[0][0], content[1:]) == (left, before[1:])


def test_a_chosen_later_picture_is_saved_alone(tmp_path, source):
    # Arrange
    path = source()
    with load(path) as image:
        image.seek(1)
        # Act
        copy = save(image, tmp_path / "copy.png", verbose=False)
    with Image.open(copy) as image:
        result = (image.n_frames, image.convert("RGBA").tobytes())
    # Assert
    assert result == (1, _content(path)[0][1][0])


def test_the_texts_of_an_animated_png_stay(tmp_path, source):
    # Arrange
    info = PngInfo()
    info.add_text("Title", "waves")
    with load(source(pnginfo=info)) as image:
        # Act
        copy = save(image, tmp_path / "copy.png", verbose=False)
    with Image.open(copy) as image:
        texts = dict(image.text)
    # Assert
    assert texts == {"Title": "waves"}


def test_turned_to_a_later_picture_it_becomes_a_whole_gif(tmp_path, source):
    # Arrange
    with load(source()) as image:
        image.seek(1)
        # Act
        copy = save(image, tmp_path / "copy.gif", verbose=False)
        page = image.tell()
    with Image.open(copy) as image:
        count = image.n_frames
    # Assert
    assert (count, page) == (3, 1)
