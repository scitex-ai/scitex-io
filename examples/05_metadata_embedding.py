#!/usr/bin/env python3
"""Embed provenance metadata into figure files.

Demonstrates embed_metadata, read_metadata, and has_metadata for PNG files.
Supported formats: PNG (tEXt), JPEG (EXIF), SVG (XML), PDF (Info Dict).

Usage:
    Install Pillow with: python -m pip install Pillow
    python -m pip install scitex  # for @stx.session
    python 05_metadata_embedding.py
"""

from pathlib import Path

import scitex as stx
from PIL import Image

from scitex_io import embed_metadata, has_metadata, read_metadata, save

METADATA = {
    "EXPERIMENT": "exp_042",
    "MODEL": "resnet50",
    "ACCURACY": 0.94,
    "TIMESTAMP": "2026-03-11",
    "NOTES": "Baseline run with default hyperparameters",
}


@stx.session
def main(CONFIG=stx.session.INJECTED, logger=stx.session.INJECTED):
    output_dir = Path(__file__).resolve().parent / "05_metadata_embedding_out"
    path = str(save(Image.new("RGB", (16, 16), "white"), output_dir / "figure.png"))
    embed_metadata(path, METADATA)
    print("Metadata embedded into figure.png")

    assert has_metadata(path), "Expected metadata in figure.png"

    META = read_metadata(path)
    print(f"EXPERIMENT : {META['EXPERIMENT']}")
    print(f"MODEL      : {META['MODEL']}")
    print(f"ACCURACY   : {META['ACCURACY']}")

    metadata_path = save(META, output_dir / "figure_metadata.json")
    print(f"Metadata also saved to {metadata_path}")
    return 0


if __name__ == "__main__":
    main()
