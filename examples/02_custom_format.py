#!/usr/bin/env python3
"""Custom format registration demonstration for scitex-io.

Registers a toy `.tsv3` saver/loader and round-trips data through the
unified `save` / `load` API.

Usage:
    python 02_custom_format.py
"""

import scitex as stx
import os

from scitex_io import list_formats, load, register_loader, register_saver, save

OUT_DIR = os.path.join(os.path.dirname(__file__), "02_custom_format_out")
os.makedirs(OUT_DIR, exist_ok=True)


@register_saver(".tsv3")
def save_tsv3(obj, path, **kwargs):
    with open(path, "w") as f:
        for row in obj:
            f.write("\t".join(str(x) for x in row[:3]) + "\n")


@register_loader(".tsv3")
def load_tsv3(path, **kwargs):
    rows = []
    with open(path) as f:
        for line in f:
            rows.append(line.strip().split("\t"))
    return rows


@stx.session
def main(CONFIG=stx.session.INJECTED, logger=stx.session.INJECTED):
    fmts = list_formats()
    print(
        f"Formats: {len(fmts['save']['builtin'])} save, {len(fmts['load']['builtin'])} load"
    )
    data = [[1, 2, 3], [4, 5, 6]]
    save(data, os.path.join(OUT_DIR, "custom.tsv3"), verbose=False)
    print(f"Custom .tsv3: {load(os.path.join(OUT_DIR, 'custom.tsv3'))}")
    return 0


if __name__ == "__main__":
    main()
