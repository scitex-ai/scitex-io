"""Tests for scitex_io.utils.h5_to_zarr public migration API.

from __future__ import annotations
Exercises real h5py -> zarr round-trips against real files in tmp_path.
"""

import os
import zipfile
from contextlib import chdir
from pathlib import Path

import h5py
import numpy as np
import pytest

zarr = pytest.importorskip("zarr", reason="zarr not installed")
try:
    from zarr.codecs import GzipCodec  # noqa: F401  -- zarr v3 marker
except Exception:  # noqa: BLE001
    pytest.skip(
        "zarr v3 required (zarr.codecs.GzipCodec missing)",
        allow_module_level=True,
    )

from scitex_io.utils.h5_to_zarr import (
    _migrate_sequential,
    migrate_h5_to_zarr,
    migrate_h5_to_zarr_batch,
)


def _build_h5(path: Path):
    with h5py.File(path, "w") as f:
        f.attrs["title"] = "demo"
        f.create_dataset("flat", data=np.arange(24).reshape(4, 6), dtype="int32")
        g = f.create_group("group_a")
        g.attrs["k"] = 1
        g.create_dataset("nested", data=np.linspace(0.0, 1.0, 10))
        g.create_dataset("zero", shape=(0,), dtype="float64")
        h = g.create_group("sub")
        h.create_dataset("deep", data=np.array([[1, 2], [3, 4]], dtype="int64"))
    return path


def _assert_roundtrip(h5_path: Path, zarr_path: Path):
    store = zarr.open(str(zarr_path), mode="r")
    with h5py.File(h5_path, "r") as f:
        # root attrs
        assert store.attrs["title"] == f.attrs["title"]
        # flat dataset
        np.testing.assert_array_equal(store["flat"][:], f["flat"][:])
        assert store["flat"].dtype == f["flat"].dtype
        # nested
        np.testing.assert_allclose(store["group_a/nested"][:], f["group_a/nested"][:])
        assert store["group_a"].attrs["k"] == 1
        # deep
        np.testing.assert_array_equal(
            store["group_a/sub/deep"][:], f["group_a/sub/deep"][:]
        )


def test_migrate_h5_to_zarr_basic(tmp_path):
    # Arrange
    # Arrange
    h5_path = _build_h5(tmp_path / "src.h5")
    # Act
    # Act
    out = migrate_h5_to_zarr(
        h5_path, zarr_path=tmp_path / "dst.zarr", show_progress=True
    )
    # Assert
    # Assert
    assert os.path.isdir(out)
    _assert_roundtrip(h5_path, Path(out))


def test_migrate_to_a_new_relative_destination(tmp_path):
    # Arrange
    source = _build_h5(tmp_path / "src.h5")
    # Act
    with chdir(tmp_path):
        output = migrate_h5_to_zarr(source, "results/dst.zarr", show_progress=False)
    # Assert
    _assert_roundtrip(source, tmp_path / output)
    assert output == "results/dst.zarr"


def test_migrate_refuses_an_unrelated_directory_even_with_overwrite(tmp_path):
    # Arrange
    from scitex_io.utils._compat import SciTeXIOError

    source = _build_h5(tmp_path / "src.h5")
    destination = tmp_path / "keep.zarr"
    destination.mkdir()
    marker = destination / "data.txt"
    marker.write_text("unrelated data")
    # Act
    try:
        migrate_h5_to_zarr(source, destination, overwrite=True, show_progress=False)
    except SciTeXIOError:
        rejected = True
    else:
        rejected = False
    # Assert
    assert (rejected, marker.exists()) == (True, True)


def test_migrate_refuses_a_dangling_output_symlink(tmp_path):
    # Arrange
    from scitex_io.utils._compat import SciTeXIOError

    source = _build_h5(tmp_path / "src.h5")
    destination = tmp_path / "link.zarr"
    missing = tmp_path / "missing"
    destination.symlink_to(missing, target_is_directory=True)
    # Act
    try:
        migrate_h5_to_zarr(source, destination, overwrite=True, show_progress=False)
    except SciTeXIOError as error:
        rejected = "symbolic link" in str(error)
    else:
        rejected = False
    # Assert
    assert (rejected, destination.readlink(), missing.exists()) == (
        True,
        missing,
        False,
    )


@pytest.mark.parametrize("extra", ["notes.txt", "group_a/notes.txt", "flat/c/999/0"])
def test_migrate_refuses_foreign_files_inside_a_zarr_store(tmp_path, extra):
    # Arrange
    from scitex_io.utils._compat import SciTeXIOError

    source = _build_h5(tmp_path / "source.h5")
    destination = Path(migrate_h5_to_zarr(source, show_progress=False))
    foreign = destination / extra
    foreign.parent.mkdir(parents=True, exist_ok=True)
    foreign.write_bytes(b"keep this")
    # Act
    try:
        migrate_h5_to_zarr(source, destination, overwrite=True, show_progress=False)
    except SciTeXIOError:
        rejected = True
    else:
        rejected = False
    # Assert
    contents = foreign.read_bytes() if foreign.is_file() else None
    assert (rejected, contents) == (True, b"keep this")


def test_zarr_key_replacement_refuses_foreign_files(tmp_path):
    # Arrange
    from scitex_io import save

    destination = tmp_path / "store.zarr"
    save({"old": np.arange(3)}, destination, key="run", verbose=False)
    foreign = destination / "run" / "notes.txt"
    foreign.write_text("keep this")
    # Act
    try:
        save({"new": np.arange(3)}, destination, key="run", verbose=False)
    except ValueError:
        rejected = True
    else:
        rejected = False
    # Assert
    contents = foreign.read_text() if foreign.is_file() else None
    assert (rejected, contents) == (True, "keep this")


def _zarr_entry_for_layout(destination, key, layout):
    zarr_format = 2 if layout in {"v2", "consolidated"} else 3
    root = zarr.open_group(destination, mode="w", zarr_format=zarr_format)
    group = root.create_group(key) if key else root
    if layout == "consolidated":
        return destination / group.path / ".zmetadata"
    kwargs = {"data": np.arange(4), "chunks": (1,)}
    if layout == "scalar":
        kwargs = {"data": np.array(7)}
    elif layout == "shard":
        kwargs["shards"] = (2,)
    group.create_array("old", **kwargs)
    chunk_key = {"v2": "3", "v3": "c/3", "scalar": "c", "shard": "c/1"}[layout]
    entry = destination / group.path / "old" / chunk_key
    entry.read_bytes()  # Confirm that Zarr wrote this file.
    return entry


@pytest.mark.parametrize("layout", ["v2", "v3", "scalar", "shard", "consolidated"])
def test_migration_preserves_undecodable_entries(tmp_path, layout):
    # Arrange
    from scitex_io.utils._compat import SciTeXIOError

    source = _build_h5(tmp_path / "source.h5")
    destination = tmp_path / "old.zarr"
    foreign = _zarr_entry_for_layout(destination, "", layout)
    payload = b"unrelated bytes"
    foreign.write_bytes(payload)

    # Act
    try:
        migrate_h5_to_zarr(source, destination, overwrite=True, show_progress=False)
    except SciTeXIOError as error:
        rejected = "Cannot overwrite Zarr" in str(error)
    else:
        rejected = False

    # Assert
    contents = foreign.read_bytes() if foreign.is_file() else None
    assert (rejected, contents) == (True, payload)


@pytest.mark.parametrize("layout", ["v2", "v3", "scalar", "shard", "consolidated"])
def test_keyed_zarr_save_preserves_undecodable_entries(tmp_path, layout):
    # Arrange
    from scitex_io import save

    destination = tmp_path / "old.zarr"
    foreign = _zarr_entry_for_layout(destination, "run", layout)
    payload = b"unrelated bytes"
    foreign.write_bytes(payload)

    # Act
    try:
        save(
            {"new": np.arange(3)},
            destination,
            key="run",
            compressor=None,
            verbose=False,
        )
    except ValueError as error:
        rejected = "Cannot overwrite Zarr" in str(error)
    else:
        rejected = False

    # Assert
    contents = foreign.read_bytes() if foreign.is_file() else None
    assert (rejected, contents) == (True, payload)


def test_keyed_zarr_zip_save_preserves_undecodable_entries(tmp_path):
    # Arrange
    from scitex_io import save

    store = tmp_path / "old.zarr"
    foreign = _zarr_entry_for_layout(store, "run", "v3")
    foreign.write_bytes(b"unrelated bytes")
    destination = tmp_path / "old.zarr.zip"
    with zipfile.ZipFile(destination, "w") as archive:
        for entry in store.rglob("*"):
            if entry.is_file():
                archive.write(entry, entry.relative_to(store))
    original = destination.read_bytes()

    # Act
    try:
        save({"new": np.arange(3)}, destination, key="run", verbose=False)
    except ValueError as error:
        rejected = "Cannot overwrite Zarr" in str(error)
    else:
        rejected = False

    # Assert
    assert (rejected, destination.read_bytes()) == (True, original)


def _build_clean_zarr(destination, zarr_format):
    old = zarr.open_group(destination, mode="w", zarr_format=zarr_format)
    old.create_array("scalar", data=np.array(8))
    old.create_array("old_data", data=np.arange(24).reshape(4, 6), chunks=(2, 2))
    if zarr_format == 2:
        zarr.consolidate_metadata(destination)
    else:
        old.create_array("sharded", data=np.arange(5), chunks=(2,), shards=(4,))


@pytest.mark.parametrize("zarr_format", [2, 3])
def test_migrate_replaces_clean_stores_of_both_formats(tmp_path, zarr_format):
    # Arrange
    source = _build_h5(tmp_path / "source.h5")
    destination = tmp_path / "old.zarr"
    _build_clean_zarr(destination, zarr_format)
    # Act
    migrate_h5_to_zarr(source, destination, overwrite=True, show_progress=False)
    # Assert
    _assert_roundtrip(source, destination)
    assert set(zarr.open_group(destination, mode="r").keys()) == {"flat", "group_a"}


def test_migrate_batch_refuses_duplicate_output_stems(tmp_path):
    # Arrange
    from scitex_io.utils._compat import SciTeXIOError

    left, right = tmp_path / "left", tmp_path / "right"
    left.mkdir()
    right.mkdir()
    sources = [_build_h5(folder / "same.h5") for folder in (left, right)]
    # Act
    try:
        migrate_h5_to_zarr_batch(sources, tmp_path / "out", overwrite=True)
    except SciTeXIOError as error:
        rejected = "same Zarr store" in str(error)
    else:
        rejected = False
    # Assert
    assert (rejected, (tmp_path / "out").exists()) == (True, False)


def test_migrate_refuses_a_store_containing_the_source(tmp_path):
    # Arrange
    from scitex_io.utils._compat import SciTeXIOError

    first = _build_h5(tmp_path / "first.h5")
    destination = Path(migrate_h5_to_zarr(first, show_progress=False))
    nested = _build_h5(destination / "source.h5")
    expected = nested.read_bytes()
    # Act
    try:
        migrate_h5_to_zarr(nested, destination, overwrite=True, show_progress=False)
    except SciTeXIOError as error:
        rejected = "containing the input HDF5" in str(error)
    else:
        rejected = False
    # Assert
    assert (rejected, nested.read_bytes()) == (True, expected)


def test_migrate_h5_to_zarr_default_zarr_path_out_endswith_zarr(tmp_path):
    # Arrange
    # Arrange
    h5_path = _build_h5(tmp_path / "auto.h5")
    # Act
    out = migrate_h5_to_zarr(h5_path, show_progress=False)
    # Act
    # Assert
    # Assert
    assert out.endswith(".zarr")


def test_migrate_h5_to_zarr_default_zarr_path_path_out_exists(tmp_path):
    # Arrange
    # Arrange
    h5_path = _build_h5(tmp_path / "auto.h5")
    # Act
    out = migrate_h5_to_zarr(h5_path, show_progress=False)
    # Act
    # Assert
    # Assert
    assert Path(out).exists()


def test_migrate_h5_to_zarr_missing_file_raises(tmp_path):
    # Arrange
    # Act
    # Arrange
    # Act
    missing = tmp_path / "nope.h5"
    # Assert
    # Assert
    with pytest.raises(Exception):
        migrate_h5_to_zarr(missing, zarr_path=tmp_path / "x.zarr")


def test_migrate_h5_to_zarr_existing_no_overwrite_raises(tmp_path):
    # Arrange
    # Arrange
    h5_path = _build_h5(tmp_path / "src.h5")
    zp = tmp_path / "out.zarr"
    # Act
    # Act
    migrate_h5_to_zarr(h5_path, zarr_path=zp, show_progress=False)
    # Assert
    # Assert
    with pytest.raises(Exception):
        migrate_h5_to_zarr(h5_path, zarr_path=zp, show_progress=False, overwrite=False)


def test_migrate_h5_to_zarr_overwrite(tmp_path):
    # Arrange
    # Arrange
    h5_path = _build_h5(tmp_path / "src.h5")
    zp = tmp_path / "out.zarr"
    migrate_h5_to_zarr(h5_path, zarr_path=zp, show_progress=False)
    # Act
    # Act
    out = migrate_h5_to_zarr(h5_path, zarr_path=zp, show_progress=False, overwrite=True)
    # Assert
    # Assert
    assert Path(out).exists()


def test_migrate_h5_to_zarr_corrupted_file(tmp_path):
    """Force the OSError branch by writing a junk HDF5 file."""
    # Arrange
    bad = tmp_path / "bad.h5"
    # Act
    bad.write_bytes(b"not-an-hdf5-file")
    # Assert
    with pytest.raises(Exception):
        migrate_h5_to_zarr(bad, zarr_path=tmp_path / "out.zarr", show_progress=False)


def test_migrate_h5_to_zarr_no_validate(tmp_path):
    # Arrange
    # Arrange
    h5_path = _build_h5(tmp_path / "v.h5")
    # Act
    # Act
    out = migrate_h5_to_zarr(
        h5_path,
        zarr_path=tmp_path / "v.zarr",
        show_progress=False,
        validate=False,
    )
    # Assert
    # Assert
    assert Path(out).exists()


def test_migrate_h5_to_zarr_compressor_none(tmp_path):
    # Arrange
    # Arrange
    h5_path = _build_h5(tmp_path / "nc.h5")
    # Act
    # Act
    out = migrate_h5_to_zarr(
        h5_path,
        zarr_path=tmp_path / "nc.zarr",
        compressor=None,
        show_progress=False,
    )
    # Assert
    # Assert
    assert Path(out).exists()


def test_migrate_h5_to_zarr_batch_sequential_len_results_is_2(tmp_path):
    # Arrange
    # Arrange
    h5_paths = []
    for i in range(2):
        p = _build_h5(tmp_path / f"a{i}.h5")
        h5_paths.append(p)
    out_dir = tmp_path / "out"
    # Act
    results = migrate_h5_to_zarr_batch(
        h5_paths, output_dir=out_dir, parallel=False, overwrite=True
    )
    # Act
    # Assert
    # Assert
    assert len(results) == 2


def test_migrate_h5_to_zarr_batch_sequential_all_path_r_exists_for_r_in_results(
    tmp_path,
):
    # Arrange
    # Arrange
    h5_paths = []
    for i in range(2):
        p = _build_h5(tmp_path / f"a{i}.h5")
        h5_paths.append(p)
    out_dir = tmp_path / "out"
    # Act
    results = migrate_h5_to_zarr_batch(
        h5_paths, output_dir=out_dir, parallel=False, overwrite=True
    )
    # Act
    # Assert
    # Assert
    assert all(Path(r).exists() for r in results)


def test_migrate_h5_to_zarr_batch_default_output_len_results_is_1(tmp_path):
    # Arrange
    # Arrange
    p = _build_h5(tmp_path / "b0.h5")
    # Act
    results = migrate_h5_to_zarr_batch([p], output_dir=None, parallel=False)
    # Act
    # Assert
    # Assert
    assert len(results) == 1


def test_migrate_h5_to_zarr_batch_default_output_path_results_0_exists(tmp_path):
    # Arrange
    # Arrange
    p = _build_h5(tmp_path / "b0.h5")
    # Act
    results = migrate_h5_to_zarr_batch([p], output_dir=None, parallel=False)
    # Act
    # Assert
    # Assert
    assert Path(results[0]).exists()


def test_migrate_h5_to_zarr_batch_error_swallowed(tmp_path):
    """One bad path should not break the batch; it should be reported and skipped."""
    # Arrange
    good = _build_h5(tmp_path / "g.h5")
    bad = tmp_path / "missing.h5"
    out_dir = tmp_path / "bout"
    # Act
    results = migrate_h5_to_zarr_batch(
        [bad, good], output_dir=out_dir, parallel=False, overwrite=True
    )
    # Good one should appear; bad one is reported but skipped.
    # Assert
    assert any(str(out_dir) in str(r) for r in results)


def test__migrate_sequential_direct_len_out_is_1(tmp_path):
    # Arrange
    # Arrange
    h5_path = _build_h5(tmp_path / "s.h5")
    zp = tmp_path / "s.zarr"
    # Act
    out = _migrate_sequential(
        [h5_path], [zp], compressor=None, chunks=True, overwrite=True
    )
    # Act
    # Assert
    # Assert
    assert len(out) == 1


def test__migrate_sequential_direct_path_out_0_exists(tmp_path):
    # Arrange
    # Arrange
    h5_path = _build_h5(tmp_path / "s.h5")
    zp = tmp_path / "s.zarr"
    # Act
    out = _migrate_sequential(
        [h5_path], [zp], compressor=None, chunks=True, overwrite=True
    )
    # Act
    # Assert
    # Assert
    assert Path(out[0]).exists()


def test_migrate_h5_to_zarr_batch_parallel_len_results_is_2(tmp_path):
    # Arrange
    # Arrange
    h5_paths = [_build_h5(tmp_path / f"p{i}.h5") for i in range(2)]
    out_dir = tmp_path / "pout"
    # Act
    results = migrate_h5_to_zarr_batch(
        h5_paths, output_dir=out_dir, parallel=True, n_workers=1, overwrite=True
    )
    # Act
    # Assert
    # Assert
    assert len(results) == 2


def test_migrate_h5_to_zarr_batch_parallel_all_path_r_exists_for_r_in_results(tmp_path):
    # Arrange
    # Arrange
    h5_paths = [_build_h5(tmp_path / f"p{i}.h5") for i in range(2)]
    out_dir = tmp_path / "pout"
    # Act
    results = migrate_h5_to_zarr_batch(
        h5_paths, output_dir=out_dir, parallel=True, n_workers=1, overwrite=True
    )
    # Act
    # Assert
    # Assert
    assert all(Path(r).exists() for r in results)


def test_migrate_h5_to_zarr_batch_parallel_default_workers(tmp_path):
    """Trigger the n_workers=None default-branch (parallel)."""
    # Arrange
    h5_paths = [_build_h5(tmp_path / f"q{i}.h5") for i in range(2)]
    out_dir = tmp_path / "qout"
    # Act
    results = migrate_h5_to_zarr_batch(
        h5_paths, output_dir=out_dir, parallel=True, overwrite=True
    )
    # Assert
    assert len(results) == 2


def test_migrate_h5_to_zarr_chunks_tuple(tmp_path):
    """chunks tuple is passed through to migrate_dataset for a single-dataset file."""
    # Use a single-dataset H5 file so the tuple shape matches.
    # Arrange
    h5p = tmp_path / "ct.h5"
    with h5py.File(h5p, "w") as f:
        f.create_dataset("flat", data=np.arange(24).reshape(4, 6), dtype="int32")
    # Act
    out = migrate_h5_to_zarr(
        h5p,
        zarr_path=tmp_path / "ct.zarr",
        chunks=(2, 3),
        show_progress=False,
    )
    # Assert
    assert Path(out).exists()


def test_migrate_h5_to_zarr_chunks_false(tmp_path):
    # Arrange
    # Arrange
    h5_path = _build_h5(tmp_path / "cf.h5")
    # Act
    # Act
    out = migrate_h5_to_zarr(
        h5_path,
        zarr_path=tmp_path / "cf.zarr",
        chunks=False,
        show_progress=False,
    )
    # Assert
    # Assert
    assert Path(out).exists()


def test_missing_zarr_preserves_existing_overwrite_target(tmp_path, attr_restore):
    """A caller-side unavailable Zarr must refuse before an owned destination rmtree."""
    # Arrange
    import importlib

    module = importlib.import_module("scitex_io.utils.h5_to_zarr")
    source = _build_h5(tmp_path / "source.h5")
    target = tmp_path / "existing.zarr"
    target.mkdir()
    marker = target / "retained.txt"
    original = b"caller-owned existing destination"
    marker.write_bytes(original)
    attr_restore.set(module, "zarr", None)
    # Act
    try:
        module.migrate_h5_to_zarr(
            source,
            zarr_path=target,
            overwrite=True,
            compressor=None,
            show_progress=False,
        )
    except ImportError:
        pass
    # Assert
    assert marker.read_bytes() == original


def test_missing_zarr_preserves_existing_overwrite_target_raises_required_dependency_error(
    tmp_path, attr_restore
):
    """A caller-side unavailable Zarr must refuse before an owned destination rmtree."""
    # Arrange
    import importlib

    module = importlib.import_module("scitex_io.utils.h5_to_zarr")
    source = _build_h5(tmp_path / "source.h5")
    target = tmp_path / "existing.zarr"
    target.mkdir()
    marker = target / "retained.txt"
    original = b"caller-owned existing destination"
    marker.write_bytes(original)
    attr_restore.set(module, "zarr", None)
    # Act
    # Assert
    with pytest.raises(ImportError, match="migration requires zarr"):
        module.migrate_h5_to_zarr(
            source,
            zarr_path=target,
            overwrite=True,
            compressor=None,
            show_progress=False,
        )


def test_missing_zarr_batch_refuses_before_output_directory(tmp_path, attr_restore):
    # Arrange
    import importlib

    module = importlib.import_module("scitex_io.utils.h5_to_zarr")
    source = _build_h5(tmp_path / "source.h5")
    target = tmp_path / "absent-output"
    attr_restore.set(module, "zarr", None)
    # Act
    try:
        module.migrate_h5_to_zarr_batch(
            [source], output_dir=target, compressor=None, parallel=False
        )
    except ImportError:
        pass
    # Assert
    assert not target.exists()


def test_missing_zarr_batch_refuses_before_output_directory_raises_required_dependency_error(
    tmp_path, attr_restore
):
    # Arrange
    import importlib

    module = importlib.import_module("scitex_io.utils.h5_to_zarr")
    source = _build_h5(tmp_path / "source.h5")
    target = tmp_path / "absent-output"
    attr_restore.set(module, "zarr", None)
    # Act
    # Assert
    with pytest.raises(ImportError, match="batch migration requires zarr"):
        module.migrate_h5_to_zarr_batch(
            [source], output_dir=target, compressor=None, parallel=False
        )


def test_missing_zarr_empty_batch_retains_no_work_result(tmp_path, attr_restore):
    # Arrange
    import importlib

    module = importlib.import_module("scitex_io.utils.h5_to_zarr")
    attr_restore.set(module, "zarr", None)
    # Act
    result = module.migrate_h5_to_zarr_batch([], output_dir=tmp_path / "unused")
    # Assert
    assert result == []
