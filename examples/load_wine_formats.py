"""Open five formats in one call with the UCI Wine Quality dataset.

Install `scitex-io[formats]` and download the original dataset ZIP from
https://doi.org/10.24432/C56S3T (Cortez et al., CC BY 4.0). Pass the ZIP
and a new directory. The script converts a subset of the original columns
and prints what SciTeX IO actually loaded. It does not download anything.
"""

import argparse
import json
from pathlib import Path
from zipfile import ZipFile

import h5py
import numpy as np
import pandas as pd
from PIL import Image
from scipy.io import savemat

import scitex_io as sio


def prepare_files(archive_path, directory):
    columns = ["pH", "alcohol", "quality"]
    with ZipFile(archive_path) as archive:
        with archive.open("winequality-red.csv") as source:
            red = pd.read_csv(source, sep=";", usecols=columns)[columns]
        with archive.open("winequality-white.csv") as source:
            white = pd.read_csv(source, sep=";", usecols=columns)[columns]

    directory.mkdir()
    red.to_csv(directory / "red.csv", index=False)
    white.to_excel(directory / "white.xlsx", index=False)
    savemat(directory / "ph.mat", {"ph": white["pH"].to_numpy()})
    with h5py.File(directory / "measurements.h5", "w") as measurements:
        measurements["alcohol"] = red["alcohol"].to_numpy()

    # Eight rows of eight red-wine measurements, mapped from 0–20% vol to gray.
    alcohol = red["alcohol"].iloc[:64].to_numpy().reshape(8, 8)
    pixels = np.rint(alcohol * (255 / 20)).astype(np.uint8)
    Image.fromarray(pixels).save(directory / "alcohol.png")


def describe_loaded(value):
    if isinstance(value, dict):
        return {
            "type": type(value).__name__,
            "arrays": {
                key: describe_loaded(item)
                for key, item in value.items()
                if hasattr(item, "shape")
            },
        }
    return {"type": type(value).__name__, "shape": list(np.asarray(value).shape)}


def run_example():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path, help="UCI Wine Quality ZIP")
    parser.add_argument("directory", type=Path, help="new directory for five files")
    args = parser.parse_args()
    incoming = args.directory.resolve()
    prepare_files(args.archive, incoming)

    pattern = str(incoming / "*")
    paths = sio.glob(pattern)
    values = sio.load(pattern)
    files = {Path(path).name: value for path, value in zip(paths, values, strict=True)}
    red = files["red.csv"]
    white = files["white.xlsx"]

    print(
        json.dumps(
            {
                "files": {
                    name: describe_loaded(value) for name, value in files.items()
                },
                "wine": {
                    color: {
                        "first_rows": table.head(3).to_dict(orient="split")["data"],
                        "mean_alcohol_by_quality": (
                            table.groupby("quality")["alcohol"].mean().to_dict()
                        ),
                    }
                    for color, table in (("red", red), ("white", white))
                },
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    run_example()
