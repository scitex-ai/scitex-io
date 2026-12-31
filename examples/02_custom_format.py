#!/usr/bin/env python3
"""Custom format registration demonstration for scitex-io.

Registers a toy `.tsv3` saver/loader and round-trips data through the
unified `save` / `load` API.

Usage:
    python 02_custom_format.py
"""

from pathlib import Path

from scitex_io import list_formats, load, register_loader, register_saver, save


@register_saver(".tsv3")
def save_tsv3(obj, path, **kwargs):
    with open(path, "w", encoding="utf-8") as f:
        for row in obj:
            f.write("\t".join(str(x) for x in row[:3]) + "\n")


@register_loader(".tsv3")
def load_tsv3(path, **kwargs):
    rows = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            rows.append(line.rstrip("\n").split("\t"))
    return rows


def main():
    fmts = list_formats()
    print(
        f"Formats: {len(fmts['save']['builtin'])} save, {len(fmts['load']['builtin'])} load"
    )
    data = [[1, 2, 3], [4, 5, 6]]
    output_dir = Path(__file__).resolve().parent / "02_custom_format_out"
    path = save(data, output_dir / "custom.tsv3", verbose=False)
    print(f"Custom .tsv3: {load(path)}")
    return 0


if __name__ == "__main__":
    main()
