#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# Time-stamp: "2024-11-14 07:56:27 (ywatanabe)"
# File: ./scitex_repo/src/scitex/io/_load_modules/_eeg.py

import os
import warnings
from typing import Any, Optional

try:
    import mne

    MNE_AVAILABLE = True
except ImportError:
    mne = None  # type: ignore[assignment]
    MNE_AVAILABLE = False


def _load_eeg_data(
    lpath: str,
    *,
    mne_module: Optional[Any] = None,
    isfile: Optional[Any] = None,
    **kwargs,
) -> Any:
    """
    Load EEG data based on file extension and associated files using MNE-Python.

    This function supports various EEG file formats including BrainVision, EDF, BDF, GDF, CNT, EGI, and SET.
    It also handles special cases for .eeg files (BrainVision and Nihon Koden).
    A BrainVision .vmrk file uses the sibling .vhdr header with the same stem.

    Parameters:
    -----------
    lpath : str
        The path to the EEG file to be loaded.
    mne_module : module, optional
        Override the MNE module (defaults to the real ``mne``). Used by
        tests to inject a hand-rolled fake reader namespace.
    isfile : callable, optional
        Override ``os.path.isfile`` (defaults to the real one). Used by
        tests of the ``.eeg`` companion-file detection.
    **kwargs : dict
        Additional keyword arguments to be passed to the specific MNE loading function.

    Returns:
    --------
    raw : mne.io.Raw
        The loaded raw EEG data.

    Raises:
    -------
    ValueError
        If the file extension is not supported.

    Notes:
    ------
    This function uses MNE-Python to load the EEG data. It automatically detects the file format
    based on the file extension and uses the appropriate MNE function to load the data.
    """
    if mne_module is None:
        if not MNE_AVAILABLE:
            raise ImportError(
                "Loading EEG files (.vhdr / .vmrk / .edf / .bdf / .gdf / .cnt "
                "/ .egi / .eeg / .set) requires the 'mne' package. "
                "Install with: pip install 'scitex-io[mne]'"
            )
        mne_module = mne
    if isfile is None:
        isfile = os.path.isfile

    # Get the file extension (no leading dot — branch comparisons below
    # assume the bare suffix).
    extension = lpath.rsplit(".", 1)[-1]

    allowed_extensions = [
        "vhdr",
        "vmrk",
        "edf",
        "bdf",
        "gdf",
        "cnt",
        "egi",
        "eeg",
        "set",
    ]

    if extension not in allowed_extensions:
        raise ValueError(
            "File must have one of these extensions: "
            + ", ".join("." + e for e in allowed_extensions)
        )

    # `preload=True` is enforced — drop any caller-supplied value so we
    # don't pass `preload` twice into mne.io.read_raw_*.
    kwargs.pop("preload", None)

    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)

        raw = None

        # Load the data based on the file extension
        if extension in ["vhdr", "vmrk"]:
            header = (
                os.path.splitext(lpath)[0] + ".vhdr" if extension == "vmrk" else lpath
            )
            raw = mne_module.io.read_raw_brainvision(header, preload=True, **kwargs)
        elif extension == "edf":
            # Load European data format
            raw = mne_module.io.read_raw_edf(lpath, preload=True, **kwargs)
        elif extension == "bdf":
            # Load BioSemi data format
            raw = mne_module.io.read_raw_bdf(lpath, preload=True, **kwargs)
        elif extension == "gdf":
            # Load Gen data format
            raw = mne_module.io.read_raw_gdf(lpath, preload=True, **kwargs)
        elif extension == "cnt":
            # Load Neuroscan CNT data
            raw = mne_module.io.read_raw_cnt(lpath, preload=True, **kwargs)
        elif extension == "egi":
            # Load EGI simple binary data
            raw = mne_module.io.read_raw_egi(lpath, preload=True, **kwargs)
        elif extension == "set":
            # ???
            raw = mne_module.io.read_raw(lpath, preload=True, **kwargs)
        elif extension == "eeg":
            is_BrainVision = any(
                isfile(lpath.replace(".eeg", ext)) for ext in [".vhdr", ".vmrk"]
            )
            is_NihonKoden = any(
                isfile(lpath.replace(".eeg", ext)) for ext in [".21e", ".pnt", ".log"]
            )

            # Brain Vision
            if is_BrainVision:
                lpath_v = lpath.replace(".eeg", ".vhdr")
                raw = mne_module.io.read_raw_brainvision(
                    lpath_v, preload=True, **kwargs
                )
            # Nihon Koden
            if is_NihonKoden:
                # raw = mne.io.read_raw_nihon(lpath, preload=True, **kwargs)
                raw = mne_module.io.read_raw(lpath, preload=True, **kwargs)
            if raw is None:
                raise ValueError(
                    f"No associated files found for .eeg file: {lpath!r} "
                    "(expected BrainVision .vhdr/.vmrk or Nihon Koden "
                    ".21e/.pnt/.log alongside the .eeg)."
                )
        else:
            raise ValueError(f"Unsupported file extension: {extension}")

        return raw


# EOF
