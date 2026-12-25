#!/usr/bin/env python3
"""Basic save/load demonstration for scitex-io.

Saves and reloads JSON, CSV, NPY, and YAML files using the unified
`save` / `load` API.

Usage:
    python 01_basic_save_load.py
"""

import scitex as stx
import os

import numpy as np
import pandas as pd

from scitex_io import load, save

OUT_DIR = os.path.join(os.path.dirname(__file__), "01_basic_save_load_out")
os.makedirs(OUT_DIR, exist_ok=True)


@stx.session
def main(CONFIG=stx.session.INJECTED, logger=stx.session.INJECTED):
    save(
        {"experiment": "demo", "values": [1, 2, 3]},
        os.path.join(OUT_DIR, "config.json"),
        verbose=False,
    )
    print(f"JSON: {load(os.path.join(OUT_DIR, 'config.json'))}")

    df = pd.DataFrame({"x": np.linspace(0, 1, 5), "y": np.random.randn(5)})
    save(df, os.path.join(OUT_DIR, "data.csv"), verbose=False)
    print(f"CSV: {load(os.path.join(OUT_DIR, 'data.csv')).shape}")

    arr = np.random.randn(10, 3)
    save(arr, os.path.join(OUT_DIR, "array.npy"), verbose=False)
    print(f"NPY: shape={load(os.path.join(OUT_DIR, 'array.npy')).shape}")

    save(
        {"lr": 0.001, "epochs": 100},
        os.path.join(OUT_DIR, "config.yaml"),
        verbose=False,
    )
    print(f"YAML: {load(os.path.join(OUT_DIR, 'config.yaml'))}")

    print(f"\nAll saved to: {OUT_DIR}")
    return 0


if __name__ == "__main__":
    main()
