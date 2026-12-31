#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# File: ~/proj/scitex-code/src/scitex/io/_metadata/embed_metadata_png.py

"""PNG metadata embedding using tEXt chunks."""

try:
    from PIL import Image
except ImportError:  # optional: pip install scitex-io[dev]
    Image = None
try:
    from PIL.PngImagePlugin import PngInfo
except ImportError:  # optional: pip install scitex-io[dev]
    PngInfo = None


def embed_metadata_png(image_path: str, metadata_json: str) -> None:
    """
    Embed metadata into a PNG file using tEXt chunks.

    Args:
        image_path: Path to the PNG file.
        metadata_json: JSON string of metadata to embed.
    """
    img = Image.open(image_path)
    pnginfo = PngInfo()
    pnginfo.add_text("scitex_metadata", metadata_json)
    from .._save_modules._pillow import write_picture

    write_picture(img, image_path, "PNG", pnginfo=pnginfo)
    img.close()


# EOF
