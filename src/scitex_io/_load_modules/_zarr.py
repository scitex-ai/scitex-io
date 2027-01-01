#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# Timestamp: "2025-07-11 15:44:42 (ywatanabe)"
# ----------------------------------------
import os

__FILE__ = __file__
__DIR__ = os.path.dirname(__FILE__)
# ----------------------------------------
import pickle
from contextlib import ExitStack, closing
from pathlib import Path
from typing import Any, Optional
from zipfile import is_zipfile

try:
    import zarr
except ImportError:  # optional: pip install scitex-io[all]
    zarr = None


def _load_zarr(
    lpath: str, key: Optional[str] = None, *, allow_pickle: bool = False, **kwargs
) -> Any:
    """
    Load data from Zarr store.

    Parameters:
    -----------
    lpath : str
        Path to Zarr store (directory, .zarr.zip, or consolidated)
    key : str, optional
        Key/group path within Zarr store
    allow_pickle : bool, optional
        Restore values saved as pickle. Enable only for a trusted store.

    Returns:
    --------
    Any : Loaded data
    """
    if zarr is None:
        raise ImportError("Zarr loading requires zarr; install scitex-io[scientific].")
    lpath_obj = Path(lpath)

    with ExitStack() as resources:
        try:
            if lpath_obj.is_file() and (
                lpath_obj.suffix.lower() == ".zip" or is_zipfile(lpath_obj)
            ):
                try:
                    from zarr.storage import ZipStore
                except ImportError:
                    ZipStore = zarr.ZipStore  # type: ignore[attr-defined]
                store = resources.enter_context(closing(ZipStore(lpath, mode="r")))
                root = zarr.open(store, mode="r")
            elif lpath_obj.joinpath(".zmetadata").exists():
                root = zarr.open_consolidated(lpath, mode="r")
            else:
                root = zarr.open(lpath, mode="r")
        except ValueError as error:
            raise FileNotFoundError(f"Cannot open Zarr store: {lpath}") from error
        return _read_zarr(root, key, allow_pickle=allow_pickle)


def _read_zarr(root, key, *, allow_pickle):
    # Navigate to target
    if key:
        if key not in root:
            raise KeyError(f"Key '{key}' not found in Zarr store")
        target = root[key]
    else:
        target = root

    if hasattr(target, "keys"):
        return _load_zarr_group(target, allow_pickle=allow_pickle)
    return _load_zarr_dataset(target, allow_pickle=allow_pickle)


def _load_zarr_group(group, *, allow_pickle=False):
    """Recursively load Zarr group."""
    result = {}

    for key in group.keys():
        item = group[key]
        if hasattr(item, "keys"):  # Nested group
            result[key] = _load_zarr_group(item, allow_pickle=allow_pickle)
        else:  # Dataset
            result[key] = _load_zarr_dataset(item, allow_pickle=allow_pickle)

    # Load attributes
    if hasattr(group, "attrs"):
        for attr_key, attr_value in group.attrs.items():
            result[f"_attr_{attr_key}"] = attr_value

    return result


def _load_zarr_dataset(dataset, *, allow_pickle=False):
    """Load individual Zarr dataset."""
    metadata = dataset.metadata
    if allow_pickle is not True and metadata.zarr_format == 2:
        codecs = (metadata.compressor, *(metadata.filters or ()))
        if any(getattr(codec, "codec_id", None) == "pickle" for codec in codecs):
            raise ValueError(
                f"Zarr dataset {dataset.name!r} uses the pickle codec. "
                "Pass allow_pickle=True only for a trusted store."
            )

    if (
        dataset.ndim == 1
        and dataset.dtype == "uint8"
        and dataset.attrs.get("_scitex_binary") is True
    ):
        return dataset[:].tobytes()

    # Check if it's pickled data
    if hasattr(dataset, "attrs") and dataset.attrs.get("_type") == "pickled":
        if allow_pickle is not True:
            raise ValueError(
                f"Zarr dataset {dataset.name!r} contains a pickled value. "
                "Pass allow_pickle=True only for a trusted store."
            )
        pickled_bytes = dataset[:]
        return pickle.loads(pickled_bytes.tobytes())

    # Check if it's a string
    if hasattr(dataset, "attrs") and dataset.attrs.get("_type") == "string":
        data = dataset[:]
        return data.decode("utf-8") if hasattr(data, "decode") else str(data)

    # Regular data
    # Handle 0-d arrays (scalars) differently
    if dataset.ndim == 0:
        data = dataset[()]
    else:
        data = dataset[:]

    # Handle string data
    if dataset.dtype.kind == "U":  # Unicode string
        return str(data) if dataset.ndim == 0 else data
    elif dataset.dtype.kind == "S" and hasattr(data, "decode"):
        return data.decode("utf-8")  # one value: Python bytes as 0.16.10 saved them

    return data


# EOF
