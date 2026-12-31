#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# Timestamp: "2025-07-11 15:44:00 (ywatanabe)"
# File: /ssh:sp:~/proj/scitex_repo/src/scitex/io/_save_modules/_zarr.py
# ----------------------------------------
import os
import zipfile

__FILE__ = __file__
__DIR__ = os.path.dirname(__FILE__)
# ----------------------------------------
# src/scitex/io/_save_modules/_zarr.py
from typing import Any, Optional

import numpy as np
try:
    import zarr
except ImportError:  # optional: pip install scitex-io[all]
    zarr = None

# Zarr v3 deprecated direct numcodecs codecs in `Group.create_array`;
# use zarr's modern codec classes instead.
try:
    from zarr.codecs import GzipCodec, ZstdCodec  # noqa: E402
except ImportError:  # optional: pip install scitex-io[all]
    GzipCodec = ZstdCodec = None

import scitex_logging as slogging

log = slogging.getLogger(__name__)


def _require_zarr_save(spath, compressor, store_type):
    """Resolve required Zarr components without creating a codec or store."""
    if zarr is None:
        raise ImportError(
            "Zarr saving requires zarr; install scitex-io[scientific]."
        )
    if isinstance(compressor, str) and (GzipCodec is None or ZstdCodec is None):
        raise ImportError(
            "Zarr string compression requires GzipCodec and ZstdCodec; "
            "install scitex-io[scientific] with Zarr>=3."
        )
    if store_type == "zip" or (
        store_type == "auto" and (spath.endswith(".zip") or spath.endswith(".zarr.zip"))
    ):
        try:
            from zarr.storage import ZipStore
        except ImportError:  # optional: pip install scitex-io[all]
            ZipStore = None
        if ZipStore is None:
            raise ImportError(
                "Zarr ZIP saving requires zarr.storage.ZipStore; "
                "install scitex-io[scientific] with Zarr>=3."
            )
        return ZipStore


def _save_zarr(
    obj: Any,
    spath: str,
    key: Optional[str] = None,
    compressor="zstd",
    chunks=True,
    store_type="auto",
    consolidate_metadata=False,
    **kwargs,
):
    """
    Save object to Zarr format with automatic chunking and compression.

    Parameters:
    -----------
    obj : Any
        Object to save (dict, array, etc.)
    spath : str
        Path to Zarr store (.zarr extension or .zarr.zip)
    key : str, optional
        Key/group path within Zarr store
    compressor : str
        Compression algorithm ('zstd', 'lz4', 'gzip')
    chunks : bool or tuple
        Chunking strategy
    store_type : str
        'auto' (detect from extension), 'directory', or 'zip'
    consolidate_metadata : bool
        Consolidate metadata to reduce file count (directory stores only)
    """
    from .._path_modules._old_file import new_beside

    ZipStore = _require_zarr_save(spath, compressor, store_type)
    parts = [part for part in (key or "").split("/") if part]
    if {".", ".."} & set(parts):
        raise ValueError(f"A group name in a Zarr store cannot be . or ..: {key!r}")

    # Convert to dict if needed
    if not isinstance(obj, dict):
        obj = {"data": obj}

    # Determine store type
    if store_type == "auto":
        if spath.endswith(".zip") or spath.endswith(".zarr.zip"):
            store_type = "zip"
        else:
            store_type = "directory"

    if store_type == "zip" and parts and os.path.isfile(spath):
        _add_to_zip_store(
            obj, spath, key, compressor=compressor, chunks=chunks, **kwargs
        )
        return

    # Create appropriate store
    if store_type == "zip":
        store = ZipStore(spath, mode="w")
        root = zarr.open(store, mode="w")
    else:
        # Directory store
        # Remove file if it exists (tempfile creates files, but zarr needs directories)
        if os.path.exists(spath) and not os.path.isdir(spath):
            os.remove(spath)

        # Open or create the store. One that cannot be opened is not replaced.
        root = zarr.open(spath, mode="a")

    # Handle compressor configuration — zarr v3 accepts a list of
    # zarr.codecs.* instances on `create_array(..., compressors=[...])`.
    # We map our friendly string names; unknown names fall back to zstd.
    # lz4 has no native zarr v3 codec class — alias to zstd.
    if isinstance(compressor, str):
        compressor_map = {
            "zstd": [ZstdCodec(level=3)],
            "lz4": [ZstdCodec(level=1)],
            "gzip": [GzipCodec(level=5)],
        }
        compressor = compressor_map.get(compressor.lower(), [ZstdCodec(level=3)])


    # Save datasets. Zarr v3 deprecated `Group.create_dataset` in favour
    # of `Group.create_array`. Use create_array with explicit shape/
    # dtype derived from the input array — that's the new contract.
    def _create(group, name, data, **kw):
        return group.create_array(name, shape=data.shape, dtype=data.dtype, **kw)

    def write_datasets(target_group):
        for dataset_name, data in obj.items():
            if isinstance(data, str):
                # String data — no compression.
                arr = np.array(data)
                ds = _create(target_group, dataset_name, arr, compressors=None)
                ds[...] = arr
            elif isinstance(data, (int, float, bool)):
                # Scalar — wrap in 0-d array.
                arr = np.array(data)
                ds = _create(target_group, dataset_name, arr)
                ds[...] = arr
            else:
                # Array data
                data_array = np.asarray(data)

                if data_array.dtype == np.object_:
                    # Complex objects — pickle them.
                    import pickle

                    pickled_data = pickle.dumps(data)
                    arr = np.frombuffer(pickled_data, dtype=np.uint8)
                    ds = _create(
                        target_group,
                        dataset_name,
                        arr,
                        compressors=compressor,
                    )
                    ds[...] = arr
                    ds.attrs["_type"] = "pickled"
                else:
                    # Regular array data. Zarr v3 wants `chunks` either as
                    # a concrete tuple or the literal "auto" — convert
                    # legacy `chunks=True` to "auto".
                    z_chunks = "auto" if chunks is True else chunks
                    ds = _create(
                        target_group,
                        dataset_name,
                        data_array,
                        chunks=z_chunks,
                        compressors=compressor,
                        **kwargs,
                    )
                    ds[...] = data_array

    if not parts:
        write_datasets(root)
    elif store_type == "zip":  # always a new file
        write_datasets(root.create_group("/".join(parts)))
    else:
        # An earlier group of this name is replaced when the new one is complete.
        group = root
        for part in parts[:-1]:
            group = group[part] if part in group else group.create_group(part)
        with new_beside(os.path.join(spath, *parts)) as new_path:
            write_datasets(
                zarr.open_group(
                    new_path, mode="w", zarr_format=root.metadata.zarr_format
                )
            )

    # Close ZIP store if needed
    if store_type == "zip":
        store.close()

    # The list of a consolidated store does not know what was just written.
    if getattr(root.metadata, "consolidated_metadata", None) is not None:
        zarr.consolidate_metadata(root.store)

    # Consolidate metadata if requested (directory stores only)
    if store_type == "directory" and consolidate_metadata:
        try:
            zarr.consolidate_metadata(spath)
            log.info(f"✅ Saved to Zarr (consolidated): {spath}" + (f"/{key}" if key else ""))
        except:
            log.info(f"✅ Saved to Zarr: {spath}" + (f"/{key}" if key else ""))
    else:
        log.info(f"✅ Saved to Zarr ({store_type}): {spath}" + (f"/{key}" if key else ""))



def _add_to_zip_store(obj, spath, key, **options):
    """Save a group into an existing ZIP store and keep its other groups."""
    from .._path_modules._old_file import new_beside

    with new_beside(spath) as new_path:
        folder = f"{new_path}.extracted"
        with zipfile.ZipFile(spath) as archive:
            archive.extractall(folder)
        _save_zarr(obj, folder, key=key, store_type="directory", **options)
        with zipfile.ZipFile(new_path, "w", zipfile.ZIP_STORED) as archive:
            for parent, _, names in os.walk(folder):
                for name in names:
                    path = os.path.join(parent, name)
                    archive.write(path, os.path.relpath(path, folder))


# EOF
