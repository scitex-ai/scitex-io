#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# Timestamp: "2025-07-11 15:44:00 (ywatanabe)"
# ----------------------------------------
import json
import os
import shutil
import threading
import time
import uuid
import zipfile
from contextlib import contextmanager
from pathlib import Path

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

try:
    from zarr.errors import ContainsArrayError
except ImportError:  # optional: pip install scitex-io[all]
    ContainsArrayError = ValueError

import scitex_logging as slogging

from ._lists import is_masked, list_as_array

log = slogging.getLogger(__name__)

# Files of Zarr itself, in formats 2 and 3.
_OWN_FILES = {"zarr.json", ".zarray", ".zgroup", ".zattrs", ".zmetadata"}


def _require_zarr_save(spath, compressor, store_type):
    """Resolve required Zarr components without creating a codec or store."""
    if zarr is None:
        raise ImportError("Zarr saving requires zarr; install scitex-io[scientific].")
    if isinstance(compressor, str) and (GzipCodec is None or ZstdCodec is None):
        raise ImportError(
            "Zarr string compression requires GzipCodec and ZstdCodec; "
            "install scitex-io[scientific] with Zarr>=3.1."
        )
    if store_type == "zip" or (
        store_type == "auto" and (spath.lower().endswith(".zip"))
    ):
        try:
            from zarr.storage import ZipStore
        except ImportError:  # optional: pip install scitex-io[all]
            ZipStore = None
        if ZipStore is None:
            raise ImportError(
                "Zarr ZIP saving requires zarr.storage.ZipStore; "
                "install scitex-io[scientific] with Zarr>=3.1."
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
    _zip_store=None,
    _building_directory=False,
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
    for name in obj:
        names = [part for part in str(name).split("/") if part]
        if not names or _OWN_FILES & set(names) or "\0" in str(name):
            raise ValueError(f"A value in a Zarr store cannot have the name {name!r}.")

    # Determine store type
    if store_type == "auto":
        if spath.lower().endswith(".zip"):
            store_type = "zip"
        else:
            store_type = "directory"

    if store_type == "zip" and _zip_store is None:
        options = {"compressor": compressor, "chunks": chunks, **kwargs}
        with _one_at_a_time(spath):
            if parts and os.path.isfile(spath):
                _add_to_zip_store(obj, spath, key, **options)
                return
            with new_beside(spath) as new_path, ZipStore(new_path, mode="w") as store:
                _save_zarr(
                    obj,
                    new_path,
                    key=key,
                    store_type="zip",
                    _zip_store=store,
                    **options,
                )
        log.info(f"✅ Saved to Zarr (zip): {spath}" + (f"/{key}" if key else ""))
        return

    # Create appropriate store
    if store_type == "zip":
        root = zarr.open(_zip_store, mode="w")
    else:
        with _one_at_a_time(spath):
            if not _building_directory and not os.path.isdir(spath):
                with new_beside(spath, follow_links=False) as staged_path:
                    _save_zarr(
                        obj,
                        staged_path,
                        key=key,
                        compressor=compressor,
                        chunks=chunks,
                        store_type="directory",
                        consolidate_metadata=consolidate_metadata,
                        _building_directory=True,
                        **kwargs,
                    )
                log.info(
                    f"✅ Saved to Zarr (directory): {spath}"
                    + (f"/{key}" if key else "")
                )
                return
            # An earlier directory that cannot be opened is left in place.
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
            if isinstance(data, str) and not data.endswith("\0"):
                # String data — no compression.
                arr = np.array(data)
                ds = _create(target_group, dataset_name, arr, compressors=None)
                ds[...] = arr
            elif (
                isinstance(data, (int, float, bool)) and np.array(data).dtype != object
            ):
                # Scalar — wrap in 0-d array.
                arr = np.array(data)
                ds = _create(target_group, dataset_name, arr)
                ds[...] = arr
            else:
                # Array data
                binary = isinstance(data, bytes)
                if binary:
                    data_array = np.frombuffer(data, dtype=np.uint8)
                elif isinstance(data, str) or is_masked(data):
                    data_array = None  # Zarr would drop the end, or the mask
                elif isinstance(data, (list, tuple)):
                    data_array = list_as_array(data)
                else:
                    data_array = np.asarray(data)

                if data_array is None or data_array.dtype == np.object_:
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
                    options = dict(kwargs)
                    if binary:
                        # As a string, Zarr would drop zero bytes at its end.
                        options["attributes"] = {
                            **(kwargs.get("attributes") or {}),
                            "_scitex_binary": True,
                        }
                    ds = _create(
                        target_group,
                        dataset_name,
                        data_array,
                        chunks=z_chunks,
                        compressors=compressor,
                        **options,
                    )
                    ds[...] = data_array

    if store_type == "zip":
        write_datasets(root.create_group("/".join(parts)) if parts else root)
        return

    if not parts:
        for name in obj:
            above = str(name).split("/")[:-1]
            taken = ["/".join(above[:i]) for i in range(1, len(above) + 1)]
            if name in root or any(isinstance(root.get(x), zarr.Array) for x in taken):
                raise ContainsArrayError(spath, name)
        # Nothing is added before all of it is written.
        room = os.path.join(spath, f".{uuid.uuid4().hex}")
        try:
            write_datasets(
                zarr.open_group(room, mode="w", zarr_format=root.metadata.zarr_format)
            )
            with _one_at_a_time(spath):
                _move_into(room, spath)
        finally:
            shutil.rmtree(room, ignore_errors=True)
    else:
        # An earlier group of this name is replaced when the new one is complete.
        from .._path_modules._zarr_directory import check_zarr_directory

        with _one_at_a_time(spath):
            group = root
            parent = Path(spath)
            for part in parts[:-1]:
                parent /= part
                if parent.is_symlink():
                    raise ValueError(
                        f"Cannot save through a Zarr group symlink: {parent}"
                    )
                group = group[part] if part in group else group.create_group(part)
            destination = parent / parts[-1]
            if destination.is_symlink() or destination.exists():
                check_zarr_directory(destination, zarr.open)
            with new_beside(
                destination,
                follow_links=False,
                check_replaced=lambda prior: check_zarr_directory(
                    Path(prior), zarr.open
                ),
            ) as new_path:
                write_datasets(
                    zarr.open_group(
                        new_path, mode="w", zarr_format=root.metadata.zarr_format
                    )
                )

    # The list of a consolidated store does not know what was just written.
    if getattr(root.metadata, "consolidated_metadata", None) is not None:
        zarr.consolidate_metadata(root.store)

    # Consolidate metadata if requested (directory stores only)
    label = "directory"
    if consolidate_metadata:
        try:
            zarr.consolidate_metadata(spath)
        except Exception:
            log.debug(f"Could not consolidate Zarr metadata at {spath}")
        else:
            label = "consolidated"
    if not _building_directory:
        log.info(f"✅ Saved to Zarr ({label}): {spath}" + (f"/{key}" if key else ""))


_mine = threading.local()  # folders that this thread has locked


@contextmanager
def _one_at_a_time(spath):
    """Let one saver at a time change the store at ``spath``.

    The folder is locked, so that no lock file stays. Where a folder cannot be
    locked, as on some network drives, savers are not kept apart. A save from
    within a save, in the same thread, does not wait for itself.
    """
    folder = os.path.dirname(os.path.realpath(spath))
    held = _mine.__dict__.setdefault("folders", set())
    try:
        import fcntl

        handle = None if folder in held else os.open(folder, os.O_RDONLY)
    except (ImportError, OSError):
        handle = None
    if handle is None:
        yield
        return
    try:
        _wait_for_lock(fcntl, handle, folder, spath)
        held.add(folder)
        yield
    finally:
        held.discard(folder)
        # Closing alone does not end the lock: a process forked meanwhile has the
        # handle too, and would keep all other savers waiting as long as it lives.
        try:
            fcntl.flock(handle, fcntl.LOCK_UN)
        except OSError:
            pass  # it could not be locked either
        os.close(handle)


def _wait_for_lock(fcntl, handle, folder, spath):
    started, told = time.monotonic(), False
    while True:
        try:
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
            return
        except BlockingIOError:
            if not told and time.monotonic() - started > 10:
                told = True
                log.warning(f"{spath} waits: another program has locked {folder}.")
            time.sleep(0.02)
        except OSError:
            log.warning(f"{folder} cannot be locked; save to {spath} one by one.")
            return


def _move_into(room, folder):
    """Move what stands in the group ``room`` into the group ``folder``."""
    for name in sorted(os.listdir(room)):
        new, path = os.path.join(room, name), os.path.join(folder, name)
        if not os.path.lexists(path):
            os.rename(new, path)
        elif os.path.isdir(new):
            if _is_array(new) or _is_array(path):  # another saver was faster
                raise ContainsArrayError(folder, name)
            _move_into(new, path)  # a group that both have


def _is_array(folder):
    if os.path.exists(os.path.join(folder, ".zarray")):  # format 2
        return True
    try:
        with open(os.path.join(folder, "zarr.json")) as f:
            return json.load(f).get("node_type") == "array"
    except FileNotFoundError:
        return False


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
