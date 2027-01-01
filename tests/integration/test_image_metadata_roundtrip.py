"""Round-trip metadata embedded in generated Pillow images."""

import pytest

from scitex_io import embed_metadata, load, read_metadata, save


@pytest.mark.parametrize("suffix", ["png"])
def test_image_copy_preserves_embedded_scitex_metadata(tmp_path, suffix):
    # Arrange
    image_module = pytest.importorskip("PIL.Image")
    source_path = tmp_path / f"source.{suffix}"
    target_path = tmp_path / f"copy.{suffix}"
    metadata = {"trial": 7, "label": "invented"}
    save(image_module.new("RGB", (8, 6), "red"), source_path, verbose=False)
    embed_metadata(str(source_path), metadata)
    original_bytes = source_path.read_bytes()

    # Act
    with load(source_path) as source:
        path = save(source, target_path, verbose=False)
    result = (
        read_metadata(str(source_path)),
        read_metadata(str(path)),
        source_path.read_bytes(),
    )

    # Assert
    assert result == (metadata, metadata, original_bytes)


def test_png_copy_keeps_localized_text(tmp_path):
    # Arrange
    image_module = pytest.importorskip("PIL.Image")
    png_module = pytest.importorskip("PIL.PngImagePlugin")
    source_path = tmp_path / "source.png"
    target_path = tmp_path / "copy.png"
    text = png_module.PngInfo()
    text.add_itxt("Title", "試験", lang="ja", tkey="題名")
    image_module.new("RGB", (8, 6), "blue").save(source_path, pnginfo=text)

    # Act
    with load(source_path) as source:
        path = save(source, target_path, verbose=False)
    with load(path) as restored:
        title = restored.text.get("Title")
        localized_text = (
            title,
            getattr(title, "lang", None),
            getattr(title, "tkey", None),
        )

    # Assert
    assert localized_text == ("試験", "ja", "題名")


def test_jpeg_copy_keeps_resolution_and_color_profile(tmp_path):
    # Arrange
    image_module = pytest.importorskip("PIL.Image")
    color_module = pytest.importorskip("PIL.ImageCms")
    source_path = tmp_path / "source.jpg"
    target_path = tmp_path / "copy.jpg"
    dpi = (144, 96)
    profile = color_module.ImageCmsProfile(color_module.createProfile("sRGB"))
    profile_bytes = profile.tobytes()
    image_module.new("RGB", (8, 6), "blue").save(
        source_path, dpi=dpi, icc_profile=profile_bytes
    )

    # Act
    with load(source_path) as source:
        path = save(source, target_path, verbose=False)
    with load(path) as restored:
        resolution_and_profile = (
            restored.info.get("dpi"),
            restored.info.get("icc_profile"),
        )

    # Assert
    assert resolution_and_profile == (dpi, profile_bytes)


def test_png_copy_keeps_resolution(tmp_path):
    # Arrange
    image_module = pytest.importorskip("PIL.Image")
    image_module.new("RGB", (4, 3)).save(tmp_path / "source.png", dpi=(300, 150))
    # Act
    with load(tmp_path / "source.png") as image:
        path = save(image, tmp_path / "copy.png", verbose=False)
    with image_module.open(path) as copy:
        resolution = [round(value) for value in copy.info["dpi"]]
    # Assert
    assert resolution == [300, 150]
