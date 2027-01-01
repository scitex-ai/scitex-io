"""Pictures whose file is closed or changed by the caller."""

import pytest

from scitex_io import H5Explorer, load, save

Image = pytest.importorskip("PIL.Image")
_COLOURS = [(200, 90, 40), (40, 90, 200), (90, 200, 40)]


@pytest.fixture
def moving(tmp_path):
    def make(ending):
        path = tmp_path / f"source.{ending}"
        first, *others = [Image.new("RGB", (4, 4), colour) for colour in _COLOURS]
        options = {"lossless": True} if ending == "webp" else {}
        first.save(path, save_all=True, append_images=others, **options)
        return path

    return make


@pytest.mark.parametrize("target", ["png", "tiff", "gif"])
@pytest.mark.parametrize("source", ["gif", "tiff", "png"])
def test_a_picture_is_saved_after_its_file_is_closed(tmp_path, moving, source, target):
    # Arrange
    with Image.open(moving(source)) as image:
        image.load()
    # Act
    path = save(image, tmp_path / f"copy.{target}", verbose=False)
    with Image.open(path) as copy:
        pixel = copy.convert("RGB").getpixel((0, 0))
    # Assert
    assert pixel == _COLOURS[0]


@pytest.mark.parametrize("target", ["png", "tiff", "gif"])
@pytest.mark.parametrize("source", ["tiff", "png", "webp"])
def test_saving_keeps_the_change_of_the_caller(tmp_path, moving, source, target):
    # Arrange
    with Image.open(moving(source)) as image:
        image.load()
        image.putpixel((0, 0), (1, 2, 3))
        # Act
        save(image, tmp_path / f"copy.{target}", verbose=False)
        left = (image.tell(), image.convert("RGB").getpixel((0, 0)))
    # Assert
    assert left == (0, (1, 2, 3))


def test_a_gif_still_holds_all_pictures(tmp_path, moving):
    # Arrange
    with Image.open(moving("tiff")) as image:
        # Act
        path = save(image, tmp_path / "copy.gif", verbose=False)
    with Image.open(path) as copy:
        count = copy.n_frames
    # Assert
    assert count == 3


def test_one_number_as_resolution_does_not_stop_a_jpeg(tmp_path):
    # Arrange
    image = Image.new("RGB", (4, 4))
    image.info["dpi"] = 300
    # Act
    path = save(image, tmp_path / "copy.jpg", verbose=False)
    # Assert
    assert path.is_file()


@pytest.mark.parametrize("ending", ["jpg", "png"])
@pytest.mark.parametrize("below", [0, 1])
def test_a_tiff_with_a_resolution_over_zero_is_saved(tmp_path, below, ending):
    # Arrange
    ratio = pytest.importorskip("PIL.TiffImagePlugin").IFDRational
    source = tmp_path / "scan.tiff"
    wrong = {282: ratio(below, 0), 283: ratio(below, 0), 296: 2}
    Image.new("RGB", (4, 4), _COLOURS[0]).save(source, tiffinfo=wrong)
    # Act
    with Image.open(source) as image:
        path = save(image, tmp_path / f"copy.{ending}", verbose=False)
    with Image.open(path) as copy:
        seen = (copy.size, copy.info.get("dpi"))
    # Assert
    assert seen == ((4, 4), None)


def test_a_grey_jpeg_does_not_get_a_colour_profile(tmp_path):
    # Arrange
    cms = pytest.importorskip("PIL.ImageCms")
    image = Image.new("RGB", (4, 4))
    image.info["icc_profile"] = cms.ImageCmsProfile(cms.createProfile("sRGB")).tobytes()
    # Act
    path = save(image.convert("L"), tmp_path / "copy.jpg", verbose=False)
    with Image.open(path) as copy:
        profile = copy.info.get("icc_profile")
    # Assert
    assert profile is None


def test_the_h5_explorer_gives_saved_bytes_as_bytes(tmp_path):
    # Arrange
    pytest.importorskip("h5py")
    path = save({"x": b"abc"}, tmp_path / "data.h5", verbose=False)
    explorer = H5Explorer(str(path))
    # Act
    value = explorer.load("x")
    explorer.close()
    # Assert
    assert value == b"abc"


def test_text_with_an_at_sign_is_no_bibtex_entry(tmp_path):
    # Arrange
    path = tmp_path / "library.bib"
    path.write_text("write to me@home{now}\n\n@misc{real, title = {T}}\n", encoding="utf-8")
    # Act
    entries = load(path)
    # Assert
    assert [entry["key"] for entry in entries] == ["real"]
