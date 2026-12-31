#!/usr/bin/env python3
"""Basic save/load demonstration for scitex-io.

Saves and reloads JSON, CSV, NPY, and YAML files using the unified
`save` / `load` API.

Usage:
    python -m pip install scitex  # for @stx.session
    python 01_basic_save_load.py
"""

from pathlib import Path

import scitex as stx
import numpy as np
import pandas as pd

from scitex_io import load, save


@stx.session
def main(CONFIG=stx.session.INJECTED, logger=stx.session.INJECTED):
    output_dir = Path(__file__).resolve().parent / "01_basic_save_load_out"
    config_path = save(
        {"experiment": "demo", "values": [1, 2, 3]},
        output_dir / "config.json",
        verbose=False,
    )
    print(f"JSON: {load(config_path)}")

    df = pd.DataFrame({"x": np.linspace(0, 1, 5), "y": np.arange(5)})
    csv_path = save(df, output_dir / "data.csv", verbose=False)
    print(f"CSV: {load(csv_path).shape}")

    arr = np.arange(12).reshape(3, 4)
    array_path = save(arr, output_dir / "array.npy", verbose=False)
    print(f"NPY: shape={load(array_path).shape}")

    yaml_path = save(
        {"lr": 0.001, "epochs": 100},
        output_dir / "config.yaml",
        verbose=False,
    )
    print(f"YAML: {load(yaml_path)}")

    print(f"\nAll saved to: {yaml_path.parent}")
    return 0


if __name__ == "__main__":
    main()
