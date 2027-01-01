"""Check image suffix handling and TIFF pages with generated pixels."""

import pytest

from scitex_io import load, save


@pytest.mark.parametrize(
    ("suffix", "image_format"),
    [("PNG", "PNG"), ("JpEg", "JPEG"), ("TIFF", "TIFF")],
)
def test_image_round_trip_accepts_mixed_case_suffix(tmp_path, suffix, image_format):
    # Arrange
    image_module = pytest.importorskip("PIL.Image")
    image = image_module.new("RGB", (4, 3), (64, 64, 64))
    target = tmp_path / f"pixels.{suffix}"

    # Act
    path = save(image, target, verbose=False)
    with load(path) as restored:
        result = (path, restored.format, restored.size, restored.mode)

    # Assert
    assert result == (target, image_format, image.size, image.mode)


@pytest.fixture
def two_pages(tmp_path):
    image_module = pytest.importorskip("PIL.Image")
    path = tmp_path / "source.tiff"
    pages = [image_module.new("I;16", (4, 3), 257), image_module.new("I;16", (3, 2), 4097)]
    pages[0].save(path, save_all=True, append_images=pages[1:])
    return path


def _sizes(path):
    with load(path) as image:
        sizes = []
        for index in range(image.n_frames):
            image.seek(index)
            sizes.append((image.mode, image.size, image.getpixel((0, 0))))
    return sizes


@pytest.mark.parametrize(
    ("page", "expected"),
    [
        (0, [("I;16", (4, 3), 257), ("I;16", (3, 2), 4097)]),
        (1, [("I;16", (3, 2), 4097)]),
    ],
)
def test_all_tiff_pages_are_saved_unless_one_is_chosen(tmp_path, two_pages, page, expected):
    # Arrange
    with load(two_pages) as source:
        source.seek(page)
        # Act
        path = save(source, tmp_path / "copy.tiff", verbose=False)
    # Assert
    assert _sizes(path) == expected


def test_a_change_of_the_first_tiff_page_is_saved(tmp_path, two_pages):
    # Arrange
    with load(two_pages) as source:
        source.putpixel((0, 0), 9)
        # Act
        path = save(source, tmp_path / "copy.tiff", verbose=False)
    # Assert
    assert _sizes(path) == [("I;16", (4, 3), 9), ("I;16", (3, 2), 4097)]


def test_saving_leaves_a_changed_tiff_as_the_caller_had_it(tmp_path, two_pages):
    # Arrange
    with load(two_pages) as source:
        source.putpixel((0, 0), 9)
        # Act
        save(source, tmp_path / "copy.tiff", verbose=False)
        left = (source.tell(), source.getpixel((0, 0)))
    # Assert
    assert left == (0, 9)


def test_a_png_of_many_pictures_tells_what_is_not_saved(tmp_path, two_pages, caplog):
    # Arrange
    with load(two_pages) as source, caplog.at_level("WARNING"):
        # Act
        save(source, tmp_path / "one.png", verbose=False)
    # Assert
    assert "only the current one of 2 pictures" in caplog.text


@pytest.mark.parametrize("page", [0, 1])
def test_a_changed_page_is_saved_as_png(tmp_path, two_pages, page):
    # Arrange
    with load(two_pages) as source:
        source.seek(page)
        source.putpixel((0, 0), 9)
        # Act
        path = save(source, tmp_path / "one.png", verbose=False)
    # Assert
    assert _first_pixel(path) == 9


def _first_pixel(path):
    with load(path) as image:
        return image.getpixel((0, 0))


def test_a_changed_palette_picture_is_saved(tmp_path):
    # Arrange
    image_module = pytest.importorskip("PIL.Image")
    picture = image_module.new("P", (2, 2), 1)
    picture.putpalette([0, 0, 0, 10, 20, 30])
    picture.save(tmp_path / "a.tiff", save_all=True, append_images=[picture.copy()])
    with load(tmp_path / "a.tiff") as source:
        source.putpalette([0, 0, 0, 200, 100, 50])
        # Act
        path = save(source, tmp_path / "b.tiff", verbose=False)
    # Assert
    assert _first_color(path) == (200, 100, 50)


def _first_color(path):
    with load(path) as image:
        return image.convert("RGB").getpixel((0, 0))


def test_a_changed_picture_of_an_animation_is_saved(tmp_path):
    # Arrange
    image_module = pytest.importorskip("PIL.Image")
    frames = [image_module.new("L", (2, 2), value) for value in (1, 2, 3)]
    frames[0].save(tmp_path / "a.png", save_all=True, append_images=frames[1:])
    with load(tmp_path / "a.png") as source:
        source.putpixel((0, 0), 9)
        # Act
        path = save(source, tmp_path / "b.png", verbose=False)
    # Assert
    assert _first_pixel(path) == 9
