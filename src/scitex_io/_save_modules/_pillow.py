#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# File: src/scitex_io/_save_modules/_pillow.py
"""Write Pillow images so that a full disk is an error."""

import io
import os

from scitex_dev import try_import_optional

Image = try_import_optional("PIL", "Image")


def write_picture(image, path, format=None, **options):
    """Save the Pillow ``image`` to ``path``.

    Pillow's own JPEG writer leaves half a picture on a full disk and raises
    nothing. Encoded in memory first, the picture is written by Python, which
    does raise.
    """
    if format is None:
        suffix = os.path.splitext(str(path))[1].lower()
        format = Image.registered_extensions()[suffix]
    encoded = io.BytesIO()
    image.save(encoded, format, **options)
    with open(path, "wb") as file:
        file.write(encoded.getbuffer())


# EOF
