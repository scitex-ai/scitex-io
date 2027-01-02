"""Functions that write files keep the earlier ones until the new ones are complete."""

import os
import stat
import subprocess
import sys
import threading
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import h5py
import matplotlib
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import pytest
from PIL import Image

import scitex_io as sio
from scitex_io.bundle import _core as bundles

matplotlib.use("Agg")
zarr = pytest.importorskip("zarr")


class Unsavable:
    def __reduce__(self):
        raise TypeError("cannot be saved")


def _error(call, *args, **kwargs):
    try:
        call(*args, **kwargs)
    except Exception as caught:
        return type(caught)
    return None


def _tree(folder):
    return {
        path.relative_to(folder).as_posix(): path.read_bytes()
        for path in folder.rglob("*")
        if path.is_file()
    }


def _bundle(folder, text="mine"):
    (folder / "payload").mkdir(parents=True)
    (folder / "spec.json").write_text(f'{{"note": "{text}"}}')
    (folder / "payload/data.csv").write_text("a\n1\n")
    return folder


def test_cache_survives_a_value_that_cannot_be_stored(tmp_path):
    # Arrange
    value = 5
    sio.cache("run", "value", cache_root=tmp_path)
    before = _tree(tmp_path)
    value = Unsavable()
    # Act
    error = _error(lambda: _cache_value(value, tmp_path))
    # Assert
    assert (error, _tree(tmp_path)) == (TypeError, before)


def _cache_value(value, folder):
    sio.cache("run", "value", cache_root=folder)


FULL_DISK = """
import resource, signal, sys
import scitex_io as sio

signal.signal(signal.SIGXFSZ, signal.SIG_IGN)
# Without room Python 3.11 would leave cut .pyc files, which stop later programs.
sys.dont_write_bytecode = True
resource.setrlimit(resource.RLIMIT_FSIZE, (20_000, 20_000))
sio.embed_metadata(sys.argv[1], {"a": 1})
"""


def _draw(path):
    if path.suffix == ".svg":
        shapes = "<path d='M0 0'/>" * 5000
        path.write_text(f'<svg xmlns="http://www.w3.org/2000/svg">{shapes}</svg>')
    else:
        noise = np.random.default_rng(0).integers(0, 255, (300, 300, 3), dtype=np.uint8)
        Image.fromarray(noise).save(path)


@pytest.mark.parametrize("extension", ["png", "jpg", "pdf", "svg"])
def test_picture_survives_metadata_that_find_no_room(tmp_path, extension):
    # Arrange
    path = tmp_path / f"figure.{extension}"
    _draw(path)
    before = _tree(tmp_path)
    # Act
    done = subprocess.run(
        [sys.executable, "-c", FULL_DISK, str(path)], capture_output=True
    )
    # Assert
    assert (done.returncode != 0, _tree(tmp_path)) == (True, before)


def test_bundle_copied_onto_itself_stays(tmp_path):
    # Arrange
    _bundle(tmp_path / "a.plot")
    before = _tree(tmp_path)
    # Act
    bundles.copy(tmp_path / "a.plot", tmp_path / "a.plot", overwrite=True)
    # Assert
    assert _tree(tmp_path) == before


@pytest.mark.parametrize("name", ["bad.plot.zip", "bad.txt"])
def test_bundle_survives_a_copy_that_fails(tmp_path, name):
    # Arrange
    _bundle(tmp_path / "a.plot")
    (tmp_path / name).write_bytes(b"no archive")
    before = _tree(tmp_path)
    # Act
    error = _error(bundles.copy, tmp_path / name, tmp_path / "a.plot", overwrite=True)
    # Assert
    assert (error is not None, _tree(tmp_path)) == (True, before)


def test_bundle_copy_replaces_the_whole_earlier_bundle(tmp_path):
    # Arrange
    _bundle(tmp_path / "a.plot", "new")
    _bundle(tmp_path / "b.plot", "old")
    (tmp_path / "b.plot/extra.txt").write_text("old")
    # Act
    bundles.copy(tmp_path / "a.plot", tmp_path / "b.plot", overwrite=True)
    # Assert
    assert _tree(tmp_path / "b.plot") == _tree(tmp_path / "a.plot")


def test_figure_saved_as_zip_leaves_a_folder_of_that_name_alone(tmp_path):
    # Arrange
    _bundle(tmp_path / "f.figure")
    before = _tree(tmp_path)
    # Act
    saved = bundles.save({"spec": {"panels": []}}, tmp_path / "f.figure.zip")
    left = _tree(tmp_path)
    left.pop("f.figure.zip")
    # Assert
    assert (saved.name, left) == ("f.figure.zip", before)


def test_figure_zip_has_its_name_as_top_folder(tmp_path):
    # Arrange
    path = tmp_path / "f.figure.zip"
    # Act
    bundles.save({"spec": {"panels": []}}, path)
    with zipfile.ZipFile(path) as archive:
        top = {name.split("/")[0] for name in archive.namelist()}
    # Assert
    assert top == {"f.figure"}


def test_figure_can_be_saved_again_with_its_own_panel(tmp_path):
    # Arrange
    figure = tmp_path / "f.figure"
    panel = _bundle(figure / "A.plot")
    before = _tree(panel)
    # Act
    bundles.save({"spec": {"panels": []}, "plots": {"A": panel}}, figure)
    # Assert
    assert _tree(panel) == before


@pytest.mark.parametrize("top", ["", "template.plot/"])
def test_archive_is_unpacked_into_the_folder_asked_for(tmp_path, top):
    # Arrange
    with zipfile.ZipFile(tmp_path / "source.plot.zip", "w") as archive:
        archive.writestr(f"{top}spec.json", "{}")
        archive.writestr(f"{top}payload/data.csv", "a\n1\n")
    (tmp_path / "spec.json").write_text("mine")
    # Act
    result = bundles.unpack(tmp_path / "source.plot.zip", tmp_path / "panel.plot")
    names = sorted(entry.name for entry in tmp_path.iterdir())
    # Assert
    assert (sorted(_tree(result)), names, (tmp_path / "spec.json").read_text()) == (
        ["payload/data.csv", "spec.json"],
        ["panel.plot", "source.plot.zip", "spec.json"],
        "mine",
    )


def test_unpacked_folder_has_the_usual_permissions(tmp_path):
    # Arrange
    (tmp_path / "usual").mkdir()
    with zipfile.ZipFile(tmp_path / "source.plot.zip", "w") as archive:
        archive.writestr("spec.json", "{}")
    # Act
    result = bundles.unpack(tmp_path / "source.plot.zip")
    # Assert
    assert stat.S_IMODE(result.stat().st_mode) == stat.S_IMODE(
        (tmp_path / "usual").stat().st_mode
    )


def test_zarr_store_survives_a_conversion_that_fails(tmp_path):
    # Arrange
    from scitex_io.utils.h5_to_zarr import migrate_h5_to_zarr

    source = tmp_path / "data.h5"
    with h5py.File(source, "w") as file:
        file["x"] = np.arange(5)
    migrate_h5_to_zarr(source, show_progress=False)
    before = _tree(tmp_path / "data.zarr")
    with h5py.File(source, "w") as file:
        file["x"] = np.arange(50)
        file["gone"] = h5py.ExternalLink("absent.h5", "/x")
    # Act
    error = _error(migrate_h5_to_zarr, source, overwrite=True, show_progress=False)
    names = sorted(entry.name for entry in tmp_path.iterdir())
    # Assert
    assert (error is not None, _tree(tmp_path / "data.zarr"), names) == (
        True,
        before,
        ["data.h5", "data.zarr"],
    )


def test_zarr_group_survives_a_save_that_fails(tmp_path):
    # Arrange
    path = tmp_path / "store.zarr"
    sio.save({"x": np.arange(3)}, str(path), key="run/one", verbose=False)
    before = _tree(path)
    broken = {"x": np.arange(9), "y": Unsavable()}
    # Act
    error = _error(sio.save, broken, str(path), key="run/one", verbose=False)
    # Assert
    assert (error, _tree(path)) == (TypeError, before)


def test_zarr_group_is_replaced_and_its_neighbours_stay(tmp_path):
    # Arrange
    path = str(tmp_path / "store.zarr")
    for key, size in (("run/one", 3), ("run/two", 4), ("run/one", 5)):
        sio.save({"x": np.arange(size)}, path, key=key, verbose=False)
    # Act
    store = zarr.open(path, mode="r")
    found = {name: store[f"run/{name}/x"].shape for name in store["run"].group_keys()}
    # Assert
    assert found == {"one": (5,), "two": (4,)}


def test_zarr_group_name_cannot_leave_the_store(tmp_path):
    # Arrange
    (tmp_path / "mine").mkdir()
    (tmp_path / "mine/notes.txt").write_text("mine")
    path = str(tmp_path / "store.zarr")
    # Act
    error = _error(sio.save, {"x": np.arange(3)}, path, key="../mine", verbose=False)
    # Assert
    assert (error, _tree(tmp_path)) == (ValueError, {"mine/notes.txt": b"mine"})


def test_zarr_store_that_cannot_be_opened_is_not_emptied(tmp_path):
    # Arrange
    path = tmp_path / "store.zarr"
    sio.save({"x": np.arange(3)}, str(path), verbose=False)
    (path / "zarr.json").write_text("damaged")
    before = _tree(path)
    # Act
    error = _error(sio.save, {"y": np.arange(3)}, str(path), verbose=False)
    # Assert
    assert (error is not None, _tree(path)) == (True, before)


def _groups(path):
    store = str(path)
    if path.is_file():
        store = zarr.storage.ZipStore(store, mode="r")
    groups = zarr.open(store, mode="r").groups()
    return {name: sorted(group.array_keys()) for name, group in groups}


def test_zip_store_keeps_its_other_groups(tmp_path):
    # Arrange
    path = tmp_path / "store.zarr"
    options = {"store_type": "zip", "verbose": False}
    sio.save({"x": np.arange(3)}, str(path), key="one", **options)
    # Act
    sio.save({"y": np.arange(3)}, str(path), key="two", **options)
    # Assert
    assert _groups(path) == {"one": ["x"], "two": ["y"]}


def test_zip_store_survives_a_group_that_fails(tmp_path):
    # Arrange
    path = tmp_path / "store.zarr"
    options = {"store_type": "zip", "verbose": False}
    sio.save({"x": np.arange(3)}, str(path), key="one", **options)
    before = _tree(tmp_path)
    # Act
    error = _error(sio.save, {"y": Unsavable()}, str(path), key="two", **options)
    # Assert
    assert (error, _tree(tmp_path)) == (TypeError, before)


@pytest.mark.skipif(not Path("/proc/self/fd").is_dir(), reason="needs Linux procfs")
def test_failed_zip_save_closes_archive_while_exception_is_retained(tmp_path):
    # Arrange
    path = tmp_path / "store.zarr"
    # Act
    error = None
    try:
        sio.save({"x": Unsavable()}, str(path), store_type="zip", verbose=False)
    except TypeError as caught:
        error = caught
    targets = map(os.path.realpath, Path("/proc/self/fd").iterdir())
    open_archives = [target for target in targets if target.startswith(f"{tmp_path}/")]
    # Assert
    assert (str(error), open_archives, list(tmp_path.iterdir())) == (
        "cannot be saved",
        [],
        [],
    )


def test_group_in_a_store_of_format_2_can_be_read(tmp_path):
    # Arrange
    path = tmp_path / "store.zarr"
    zarr.open_group(str(path), mode="w", zarr_format=2)
    # Act
    sio.save({"x": np.arange(3)}, str(path), key="one", compressor=None, verbose=False)
    # Assert
    assert _groups(path) == {"one": ["x"]}


def test_consolidated_store_shows_what_was_added(tmp_path):
    # Arrange
    path = tmp_path / "store.zarr"
    sio.save({"x": np.arange(3)}, str(path), key="one", verbose=False)
    zarr.consolidate_metadata(str(path))
    # Act
    sio.save({"y": np.arange(9)}, str(path), key="two", verbose=False)
    sio.save({"z": np.arange(9)}, str(path), key="one", verbose=False)
    # Assert
    assert _groups(path) == {"one": ["z"], "two": ["y"]}


def test_replaced_file_keeps_its_permissions(tmp_path):
    # Arrange
    source = _bundle(tmp_path / "a.plot")
    path = tmp_path / "a.plot.zip"
    path.write_text("private")
    path.chmod(0o600)
    # Act
    bundles.pack(source, path)
    # Assert
    assert stat.S_IMODE(path.stat().st_mode) == 0o600


def test_link_in_the_target_path_is_followed_before_the_dots(tmp_path):
    # Arrange
    source = _bundle(tmp_path / "a.plot")
    (tmp_path / "far/in").mkdir(parents=True)
    (tmp_path / "link").symlink_to(tmp_path / "far/in")
    (tmp_path / "x.plot.zip").write_text("somebody else's")
    # Act
    bundles.pack(source, f"{tmp_path}/link/../x.plot.zip")
    other = (tmp_path / "x.plot.zip").read_text()
    # Assert
    assert ((tmp_path / "far/x.plot.zip").is_file(), other) == (True, "somebody else's")


def test_file_behind_a_link_is_the_one_replaced(tmp_path):
    # Arrange
    source = _bundle(tmp_path / "a.plot")
    (tmp_path / "real.zip").write_text("old")
    link = tmp_path / "x.plot.zip"
    link.symlink_to(tmp_path / "real.zip")
    # Act
    bundles.pack(source, link)
    # Assert
    assert (link.is_symlink(), zipfile.is_zipfile(tmp_path / "real.zip")) == (
        True,
        True,
    )


@pytest.mark.parametrize("name", ["x.plot", "old", "new"])
def test_folder_can_replace_a_file(tmp_path, name):
    # Arrange
    source = _bundle(tmp_path / "a.plot")
    (tmp_path / name).write_text("old")
    # Act
    bundles.copy(source, tmp_path / name, overwrite=True)
    # Assert
    assert _tree(tmp_path / name) == _tree(source)


def test_figure_copied_into_its_own_panel_ends(tmp_path):
    # Arrange
    figure = _bundle(tmp_path / "f.figure")
    _bundle(figure / "A.plot")
    before = _tree(figure)
    # Act
    bundles.copy(figure, figure / "A.plot", overwrite=True)
    # Assert
    assert _tree(figure / "A.plot") == before


def test_unpack_does_not_write_through_a_link(tmp_path):
    # Arrange
    archive = bundles.pack(_bundle(tmp_path / "a.plot"))
    (tmp_path / "outside.json").write_text("mine")
    target = tmp_path / "b.plot"
    target.mkdir()
    (target / "spec.json").symlink_to(tmp_path / "outside.json")
    (target / "notes.txt").write_text("mine")
    # Act
    bundles.unpack(archive, target)
    kept = (tmp_path / "outside.json").read_text(), (target / "notes.txt").read_text()
    # Assert
    assert kept == ("mine", "mine")


def test_figure_archive_with_one_panel_keeps_the_panel_folder(tmp_path):
    # Arrange
    with zipfile.ZipFile(tmp_path / "f.figure.zip", "w") as archive:
        archive.writestr("A.plot/spec.json", "{}")
    # Act
    result = bundles.unpack(tmp_path / "f.figure.zip")
    # Assert
    assert sorted(_tree(result)) == ["A.plot/spec.json"]


def test_failed_zarr_first_write_leaves_no_store(tmp_path):
    # Arrange
    path = tmp_path / "store.zarr"
    # Act
    error = _error(sio.save, {"x": Unsavable()}, str(path), verbose=False)
    # Assert
    assert (error, list(tmp_path.iterdir())) == (TypeError, [])


def test_failed_zarr_replacement_keeps_the_existing_file(tmp_path):
    # Arrange
    path = tmp_path / "store.zarr"
    path.write_text("a file")
    before = _tree(tmp_path), path.stat().st_ino
    # Act
    error = _error(sio.save, {"x": Unsavable()}, str(path), verbose=False)
    # Assert
    assert (error, _tree(tmp_path), path.stat().st_ino) == (TypeError, *before)


def _error_when_first_moved(then, call, *args, **kwargs):
    """Call ``call``; run ``then`` right after its first ``os.rename``."""

    def after_rename(frame, event, function):
        if event == "c_return" and function is os.rename:
            sys.setprofile(None)
            then()

    sys.setprofile(after_rename)
    try:
        call(*args, **kwargs)
    except BaseException as caught:
        return type(caught)
    finally:
        sys.setprofile(None)
    return None


def _press_ctrl_c():
    raise KeyboardInterrupt


def test_ctrl_c_while_the_earlier_folder_is_moved_keeps_it(tmp_path):
    # Arrange
    source = _bundle(tmp_path / "a.plot", "new")
    _bundle(tmp_path / "b.plot", "earlier")
    before = _tree(tmp_path)
    # Act
    error = _error_when_first_moved(
        _press_ctrl_c, bundles.copy, source, tmp_path / "b.plot", overwrite=True
    )
    # Assert
    assert (error, _tree(tmp_path)) == (KeyboardInterrupt, before)


def test_earlier_folder_is_kept_when_another_program_takes_its_place(tmp_path):
    # Arrange
    source = _bundle(tmp_path / "a.plot", "new")
    target = _bundle(tmp_path / "b.plot", "earlier")
    earlier = (target / "spec.json").read_bytes()

    def other_program():
        target.mkdir()
        (target / "log.txt").write_text("other")

    # Act
    _error_when_first_moved(other_program, bundles.copy, source, target, overwrite=True)
    # Assert
    assert earlier in _tree(tmp_path).values()


def test_unpack_leaves_a_folder_in_use_in_its_place(tmp_path):
    # Arrange
    archive = bundles.pack(_bundle(tmp_path / "a.plot"))
    target = tmp_path / "b.plot"
    target.mkdir()
    before = target.stat().st_ino
    # Act
    bundles.unpack(archive, target)
    # Assert
    assert target.stat().st_ino == before


def test_unpack_keeps_the_permissions_of_a_private_file(tmp_path):
    # Arrange
    archive = bundles.pack(_bundle(tmp_path / "a.plot"))
    target = _bundle(tmp_path / "b.plot", "earlier")
    (target / "spec.json").chmod(0o600)
    # Act
    bundles.unpack(archive, target)
    # Assert
    assert stat.S_IMODE((target / "spec.json").stat().st_mode) == 0o600


def test_replaced_folder_keeps_its_permissions(tmp_path):
    # Arrange
    source = _bundle(tmp_path / "a.plot")
    target = _bundle(tmp_path / "b.plot", "earlier")
    target.chmod(0o700)
    # Act
    bundles.copy(source, target, overwrite=True)
    # Assert
    assert stat.S_IMODE(target.stat().st_mode) == 0o700


FULL_AT_20_KB = """
import resource, signal, sys
import numpy as np
from PIL import Image
import scitex_io as sio
from scitex_io.utils.h5_to_zarr import migrate_h5_to_zarr

signal.signal(signal.SIGXFSZ, signal.SIG_IGN)
# Without room Python 3.11 would leave cut .pyc files, which stop later programs.
sys.dont_write_bytecode = True
resource.setrlimit(resource.RLIMIT_FSIZE, (20_000, 20_000))
{call}
"""


def _run_with_little_room(call, *paths):
    """Whether ``call`` ends with an error if no file can grow over 20 KB."""
    script = FULL_AT_20_KB.replace("{call}", call)
    command = [sys.executable, "-c", script, *map(str, paths)]
    return subprocess.run(command, capture_output=True).returncode != 0


def _noise(size=300):
    values = np.random.default_rng(0).random((size, size, 3)) * 255
    return Image.fromarray(values.astype("uint8"))


@pytest.mark.parametrize("suffix", [".jpg", ".png", ".tif", ".gif", ".pdf"])
def test_earlier_picture_survives_a_full_disk(tmp_path, suffix):
    # Arrange
    path = tmp_path / f"picture{suffix}"
    sio.save(_noise(), str(path), verbose=False)
    before = _tree(tmp_path)
    call = "sio.save(Image.fromarray(np.random.default_rng(1).integers(0, 255, "
    call += "(300, 300, 3), dtype='uint8')), sys.argv[1], verbose=False)"
    # Act
    failed = _run_with_little_room(call, path)
    # Assert
    assert (failed, _tree(tmp_path)) == (True, before)


def test_earlier_jpeg_survives_metadata_on_a_full_disk(tmp_path):
    # Arrange
    path = tmp_path / "picture.jpg"
    _noise().save(path)
    before = _tree(tmp_path)
    # Act
    failed = _run_with_little_room("sio.embed_metadata(sys.argv[1], {'a': 1})", path)
    # Assert
    assert (failed, _tree(tmp_path)) == (True, before)


def test_earlier_store_survives_a_conversion_on_a_full_disk(tmp_path):
    # Arrange
    source, store = tmp_path / "new.h5", tmp_path / "x.zarr"
    with h5py.File(source, "w") as file:
        file["a"] = np.random.default_rng(0).random(50_000)
    sio.save({"a": np.arange(9)}, str(store), verbose=False)
    before = _tree(tmp_path)
    call = "migrate_h5_to_zarr(sys.argv[1], sys.argv[2], overwrite=True)"
    # Act
    failed = _run_with_little_room(call, source, store)
    # Assert
    assert (failed, _tree(tmp_path)) == (True, before)


def _entry(key):
    return [{"entry_type": "article", "key": key, "fields": {"title": "t"}}]


def test_entries_added_to_a_bib_file_keep_the_earlier_ones(tmp_path):
    # Arrange
    path = tmp_path / "x.bib"
    sio.save(_entry("one"), str(path), verbose=False)
    # Act
    sio.save(_entry("two"), str(path), append=True, verbose=False)
    text = path.read_text()
    # Assert
    assert ("{one," in text, "{two," in text) == (True, True)


def test_earlier_file_survives_a_compression_on_a_full_disk(tmp_path):
    # Arrange
    source, target = tmp_path / "x.h5", tmp_path / "small.h5"
    with h5py.File(source, "w") as file:
        file["a"] = np.random.default_rng(0).random(50_000)
    target.write_bytes(b"mine")
    before = _tree(tmp_path)
    call = "from scitex_io.utils import compress_hdf5; compress_hdf5(*sys.argv[1:])"
    # Act
    failed = _run_with_little_room(call, source, target)
    # Assert
    assert (failed, _tree(tmp_path)) == (True, before)


TABLE = pd.DataFrame({"a": [1, 2]})
ARRAYS = {"a": np.arange(3)}


PICTURES = [".PNG", ".Jpg", ".JPEG", ".TIF", ".Tiff", ".GIF", ".PDF"]


@pytest.mark.parametrize("suffix", PICTURES)
def test_picture_with_capital_letters_in_the_ending_is_written(tmp_path, suffix):
    # Arrange
    path = tmp_path / f"x{suffix}"
    path.write_bytes(b"earlier")
    small = tmp_path / f"y{suffix.lower()}"
    sio.save(_noise(9), str(small), verbose=False)
    # Act
    sio.save(_noise(9), str(path), verbose=False)
    # Assert
    assert path.read_bytes()[:4] == small.read_bytes()[:4]


@pytest.mark.parametrize(
    "suffix, value",
    [
        *((suffix, TABLE) for suffix in (".CSV", ".XLSX", ".PARQUET", ".Feather")),
        (".NPY", ARRAYS["a"]),
        *((suffix, ARRAYS) for suffix in (".NPZ", ".PKL", ".JOBLIB")),
    ],
)
def test_data_with_capital_letters_in_the_ending_comes_back(tmp_path, suffix, value):
    # Arrange
    path = tmp_path / f"x{suffix}"
    path.write_bytes(b"earlier")
    # Act
    sio.save(value, str(path), verbose=False)
    loaded = sio.load(str(path))
    column = loaded if suffix == ".NPY" else loaded["a"]
    # Assert
    assert list(column) == list(value if suffix == ".NPY" else value["a"])


@pytest.mark.parametrize("suffix", [".csv", ".CSV"])
def test_rows_added_to_a_csv_keep_the_earlier_ones(tmp_path, suffix):
    # Arrange
    path = tmp_path / f"x{suffix}"
    sio.save(TABLE, str(path), verbose=False)
    # Act
    sio.save(TABLE, str(path), mode="a", header=False, verbose=False)
    # Assert
    assert len(pd.read_csv(path)) == 4


def test_failed_exclusive_csv_save_leaves_no_file(tmp_path):
    # Arrange
    path = tmp_path / "new.csv"
    call = 'sio.save({"value": ["x" * 30_000]}, sys.argv[1], mode="x", verbose=False)'
    # Act
    failed = _run_with_little_room(call, path)
    # Assert
    assert (failed, list(tmp_path.iterdir())) == (True, [])


def test_exclusive_csv_save_does_not_replace_an_existing_file(tmp_path):
    # Arrange
    path = tmp_path / "existing.csv"
    path.write_text("earlier\n")
    earlier_inode = path.stat().st_ino
    # Act
    error = _error(sio.save, TABLE, str(path), mode="x", verbose=False)
    # Assert
    assert (error, path.read_text(), path.stat().st_ino) == (
        FileExistsError,
        "earlier\n",
        earlier_inode,
    )


def test_exclusive_csv_save_preserves_a_link_and_creates_its_target(tmp_path):
    # Arrange
    path = tmp_path / "new.csv"
    missing = tmp_path / "missing.csv"
    path.symlink_to(missing)
    # Act
    sio.save(TABLE, str(path), mode="x", verbose=False)
    # Assert
    assert (path.readlink(), pd.read_csv(missing).equals(TABLE)) == (missing, True)


def test_failed_exclusive_copy_leaves_no_destination(tmp_path):
    # Arrange
    staged = tmp_path / "staged.csv"
    staged.write_bytes(b"x" * 30_000)
    before = _tree(tmp_path)
    call = "from scitex_io._path_modules._old_file import _copy_exclusive\n"
    call += "_copy_exclusive(sys.argv[1], sys.argv[2])"
    # Act
    failed = _run_with_little_room(call, staged, tmp_path / "new.csv")
    # Assert
    assert (failed, _tree(tmp_path)) == (True, before)


def test_exclusive_copy_keeps_an_existing_destination(tmp_path):
    # Arrange
    from scitex_io._path_modules._old_file import _copy_exclusive

    staged, destination = tmp_path / "staged.csv", tmp_path / "existing.csv"
    staged.write_bytes(b"replacement\n")
    destination.write_bytes(b"earlier\n")
    before = _tree(tmp_path), destination.stat().st_ino
    # Act
    error = _error(_copy_exclusive, staged, destination)
    # Assert
    assert (error, _tree(tmp_path), destination.stat().st_ino) == (
        FileExistsError,
        *before,
    )


class Paper:
    _papers = [1]

    def __init__(self, key):
        self.key = key

    def _to_bibtex(self, include_enriched=True):
        return f"@article{{{self.key},\n  title = {{t}}\n}}\n"


class PaperCollection(Paper):
    pass


@pytest.mark.parametrize("kind", [Paper, PaperCollection])
def test_papers_added_to_a_bib_file_keep_the_earlier_ones(tmp_path, kind):
    # Arrange
    path = tmp_path / "x.bib"
    sio.save(kind("one"), str(path), verbose=False)
    # Act
    sio.save(kind("two"), str(path), append=True, verbose=False)
    text = path.read_text()
    # Assert
    assert ("{one," in text, "{two," in text) == (True, True)


def test_saver_that_writes_nothing_leaves_the_earlier_file(tmp_path):
    # Arrange
    path = tmp_path / "x.writesnothing"
    path.write_text("mine")
    sio.register_saver(".writesnothing", lambda obj, path, **kwargs: None)
    # Act
    error = _error(sio.save, 1, str(path), verbose=False)
    # Assert
    assert (error, path.read_text()) == (None, "mine")


def test_table_saved_through_a_link_leaves_the_link(tmp_path):
    # Arrange
    (tmp_path / "real.csv").write_text("earlier")
    link = tmp_path / "link.csv"
    link.symlink_to("real.csv")
    # Act
    sio.save(TABLE, str(link), verbose=False)
    # Assert
    assert (link.is_symlink(), len(pd.read_csv(tmp_path / "real.csv"))) == (True, 2)


def test_file_saved_where_a_folder_stands_leaves_the_folder(tmp_path):
    # Arrange
    folder = tmp_path / "x.json"
    folder.mkdir()
    (folder / "mine.txt").write_text("mine")
    # Act
    error = _error(sio.save, {"a": 1}, str(folder), verbose=False)
    # Assert
    assert (error is not None, (folder / "mine.txt").read_text()) == (True, "mine")


def test_named_pipe_is_written_into(tmp_path):
    # Arrange
    path = tmp_path / "x.json"
    os.mkfifo(path)
    reader = subprocess.Popen(["cat", str(path)], stdout=subprocess.PIPE)
    # Act
    sio.save({"a": 1}, str(path), verbose=False)
    try:
        received = reader.communicate(timeout=10)[0]
    except subprocess.TimeoutExpired:
        reader.kill()
        received = b"nothing"
    # Assert
    assert (b'"a": 1' in received, path.is_fifo()) == (True, True)


def _figure(number):
    figure = plt.figure(figsize=(2, 2))
    figure.patch.set_facecolor((number / 100, 0.5, 0.5))
    return figure


def _picture_state(path):
    if path.endswith((".svg", ".pdf")):
        ending = {".svg": b"</svg>", ".pdf": b"%%EOF"}[path[-4:]]
        return "whole" if Path(path).read_bytes().rstrip().endswith(ending) else "half"
    with Image.open(path) as picture:
        picture.load()
    return "whole"


@pytest.mark.parametrize("suffix", [".png", ".jpg", ".tif", ".gif", ".svg", ".pdf"])
def test_figure_saved_again_and_again_is_never_seen_half_written(tmp_path, suffix):
    # Arrange: figures are drawn in one thread, a reader looks in another
    path = str(tmp_path / f"x{suffix}")
    sio.save(_figure(0), path, verbose=False)
    seen, done = set(), threading.Event()

    def look():
        while not done.is_set():
            try:
                seen.add(_picture_state(path))
            except Exception as error:
                seen.add(type(error).__name__)

    reader = threading.Thread(target=look)
    reader.start()
    # Act
    for number in range(1, 15):
        sio.save(_figure(number), path, verbose=False)
        plt.close("all")
    done.set()
    reader.join()
    # Assert
    assert (seen, sorted(p.suffix for p in tmp_path.iterdir())) == ({"whole"}, [suffix])


class RecipeFigure:
    """Writes its recipe beside the picture, as a figrecipe figure does."""

    def save_recipe(self):
        raise NotImplementedError

    def savefig(self, path, **options):
        Path(path).write_bytes(b"picture")
        Path(path).with_suffix(".yaml").write_text("recipe")


class RecipeAxis:
    def __init__(self):
        self.figure = RecipeFigure()


_WITHOUT_MATPLOTLIB = """
import sys
for name in ("matplotlib", "matplotlib.axes", "matplotlib.figure", "matplotlib.pyplot"):
    sys.modules[name] = None
from PIL import Image
import scitex_io
scitex_io.save(Image.new("RGB", (4, 4)), sys.argv[1], verbose=False)
"""


def test_picture_is_saved_without_matplotlib_and_without_a_traceback(tmp_path):
    # Arrange
    path = tmp_path / "x.png"
    command = [sys.executable, "-c", _WITHOUT_MATPLOTLIB, str(path)]
    # Act
    run = subprocess.run(command, capture_output=True, text=True)
    # Assert
    found = (run.returncode, path.exists(), "Traceback" in run.stderr)
    assert found == (0, True, False), run.stderr


_PILLOW_LOADED_LATER = """
import sys
import scitex_io

class Own:
    def savefig(self, path, **options):
        open(path, "w").close()

scitex_io.save(Own(), sys.argv[1] + "/first.svg", verbose=False, no_csv=True)
from PIL import Image
scitex_io.save(Image.new("RGB", (4, 4)), sys.argv[1] + "/x.png", verbose=False)
"""


def test_pillow_picture_is_saved_when_pillow_is_loaded_after_the_first_save(tmp_path):
    # Arrange
    command = [sys.executable, "-c", _PILLOW_LOADED_LATER, str(tmp_path)]
    # Act
    run = subprocess.run(command, capture_output=True, text=True)
    # Assert
    assert (run.returncode, (tmp_path / "x.png").exists()) == (0, True), run.stderr


class OwnFigure(matplotlib.figure.Figure):
    """A user's figure class that writes its recipe beside the picture."""

    def savefig(self, path, **options):
        super().savefig(path, **options)
        Path(path).with_suffix(".yaml").write_text("recipe")


def test_earlier_picture_survives_a_legend_that_fails(tmp_path):
    # Arrange: the legend beside the picture cannot be written
    path = tmp_path / "x.png"
    path.write_bytes(b"earlier")
    figure = _figure(1)
    figure._separate_legend_params = [{"axis_id": "ax"}]
    # Act
    try:
        sio.save(figure, str(path), verbose=False)
        error = None
    except KeyError as caught:
        error = type(caught)
    # Assert
    assert (error, path.read_bytes()) == (KeyError, b"earlier")


@pytest.mark.parametrize("make", [RecipeFigure, RecipeAxis, OwnFigure])
def test_files_beside_a_picture_are_kept(tmp_path, make):
    # Arrange
    path = tmp_path / "x.png"
    path.write_bytes(b"earlier")
    # Act
    sio.save(make(), str(path), verbose=False, no_csv=True)
    # Assert
    assert sorted(p.name for p in tmp_path.iterdir()) == ["x.png", "x.yaml"]


@pytest.mark.parametrize("suffix", [".png", ".jpg", ".tif", ".gif"])
def test_picture_saved_by_many_threads_is_never_seen_half_written(tmp_path, suffix):
    # Arrange
    path = str(tmp_path / f"x{suffix}")
    sio.save(_noise(1), path, verbose=False)

    def save_often(number):
        for _ in range(8):
            sio.save(_noise(number), path, verbose=False)

    workers = [threading.Thread(target=save_often, args=(n,)) for n in range(2, 6)]
    seen = set()
    # Act
    for worker in workers:
        worker.start()
    while any(worker.is_alive() for worker in workers):
        try:
            seen.add(_picture_state(path))
        except Exception as error:
            seen.add(type(error).__name__)
    # Assert
    assert seen == {"whole"}


def _writer(path, number, start):
    start.wait()
    for turn in range(15):
        sio.save(_numbered(path, number * 100 + turn), path, verbose=False)


def _numbered(path, number):
    if path.endswith(".npy"):
        return np.full(20_000, number)
    if path.endswith(".csv"):
        return pd.DataFrame({"v": [number] * 3000})
    if path.endswith((".txt", ".tex")):
        return f"{number}\n" * 3000
    return {"v": [number] * 3000}


def _numbers_in(path):
    loaded = sio.load(path, cache=False)
    if path.endswith((".txt", ".tex")):
        loaded = Path(path).read_text().split()
    values = (
        loaded["v"] if path.endswith((".json", ".yaml", ".pkl", ".csv")) else loaded
    )
    return len(values), len(set(values))


@pytest.mark.parametrize("suffix", [".json", ".yaml", ".npy", ".pkl", ".txt", ".csv"])
def test_file_saved_by_many_threads_is_never_seen_half_written(tmp_path, suffix):
    # Arrange
    path = str(tmp_path / f"x{suffix}")
    sio.save(_numbered(path, 1), path, verbose=False)
    start = threading.Barrier(5)
    workers = [
        threading.Thread(target=_writer, args=(path, number, start))
        for number in range(1, 5)
    ]
    seen = set()
    # Act
    for worker in workers:
        worker.start()
    start.wait()
    while any(worker.is_alive() for worker in workers):
        try:
            seen.add(_numbers_in(path))
        except Exception as error:
            seen.add(type(error).__name__)
    for worker in workers:
        worker.join()
    seen.add(_numbers_in(path))
    # Assert
    assert seen == {(20_000 if suffix == ".npy" else 3000, 1)}


_RECIPE_FIGURE = """
import figrecipe
figure, axes = figrecipe.subplots()
axes.plot(np.random.default_rng(0).random(int(sys.argv[2])), id="line")
resource.setrlimit(resource.RLIMIT_FSIZE, (int(sys.argv[3]), -1))
sio.save(figure, sys.argv[1], verbose=False)
"""


@pytest.mark.parametrize("suffix", [".png", ".svg"])
def test_recipe_and_data_of_a_figure_survive_a_full_disk(tmp_path, suffix):
    # Arrange: room for a copy of the earlier files, but not for the new numbers
    pytest.importorskip("figrecipe")
    path = tmp_path / f"x{suffix}"
    script = _RECIPE_FIGURE.replace("sio.save", "sys.dont_write_bytecode = 1\nsio.save")
    script = FULL_AT_20_KB.split("resource.setrlimit")[0] + script
    first = [sys.executable, "-c", script, str(path), "900", "-1"]
    subprocess.run(first, check=True, capture_output=True)
    before = _tree(tmp_path)
    room = str(max(map(len, before.values())) + 6000)
    full = [*first[:4], "9000", room]
    # Act
    failed = subprocess.run(full, capture_output=True).returncode != 0
    # Assert
    assert (len(before) > 2, failed, _tree(tmp_path)) == (True, True, before)


def _recorded(points):
    figure, axes = pytest.importorskip("figrecipe").subplots()
    axes.plot(np.arange(points), id="line")
    return figure


def test_new_recipe_stays_when_only_its_check_fails(tmp_path):
    # Arrange: no reproduced picture can differ by less than nothing
    path = str(tmp_path / "x.png")
    sio.save(_recorded(3), path, verbose=False)
    # Act
    sio.save(_recorded(5), path, verbose=False, validate_mse_threshold=-1.0)
    # Assert
    rows = len(pd.read_csv(tmp_path / "x_data/line_x.csv", header=None))
    written = "x_data" in (tmp_path / "x.yaml").read_text()
    assert (rows in (5, 6), written, Path(path).exists()) == (True, True, True)


def test_recorded_resave_keeps_unrelated_data_in_the_recipe_folder(tmp_path):
    # Arrange
    picture = tmp_path / "x.png"
    sio.save(_recorded(3), str(picture), verbose=False)
    notes = tmp_path / "x_data" / "notes.txt"
    notes.write_text("Keep these notes.")

    # Act
    sio.save(_recorded(5), str(picture), verbose=False)

    # Assert
    assert notes.read_text() == "Keep these notes."


@pytest.mark.skipif(os.geteuid() == 0, reason="root may write everywhere")
def test_caption_recipe_and_data_come_back_when_the_caption_fails(tmp_path):
    # Arrange: figrecipe writes the caption last, into the file that is there
    path = str(tmp_path / "x.png")
    sio.save(_recorded(3).set_caption("Earlier."), path, verbose=False)
    (tmp_path / "x.tex").chmod(0o444)
    before = _tree(tmp_path)
    # Act
    error = _error(sio.save, _recorded(5).set_caption("New."), path, verbose=False)
    # Assert
    assert ("x.tex" in before, error, _tree(tmp_path)) == (
        True,
        PermissionError,
        before,
    )


@pytest.mark.parametrize(
    "earlier_files", [{}, {"result.png": b"earlier picture"}], ids=["new", "existing"]
)
def test_failed_recorded_save_leaves_no_new_outputs(tmp_path, earlier_files):
    # Arrange
    picture = tmp_path / "result.png"
    for name, content in earlier_files.items():
        (tmp_path / name).write_bytes(content)
    before = _tree(tmp_path)

    class BrokenRecording:
        def save_recipe(self):
            raise AssertionError("savefig owns the write")

        def savefig(self, path, **kwargs):
            output = Path(path)
            output.write_bytes(b"unfinished picture")
            output.with_suffix(".tex").write_text("new caption")
            output.with_name("result_hitmap.json").write_text("{}")
            raise OSError("write stopped")

    # Act
    error = _error(
        sio.save, BrokenRecording(), str(picture), verbose=False, no_csv=True
    )
    # Assert
    assert (error, _tree(tmp_path)) == (OSError, before)


def test_failed_recorded_save_never_falls_back_to_a_plain_picture(tmp_path):
    # Arrange
    picture = tmp_path / "result.png"
    picture.write_bytes(b"earlier picture")
    picture.with_suffix(".yaml").write_text("earlier recipe")
    before = _tree(tmp_path)

    class BrokenRecording:
        class figure:
            @staticmethod
            def savefig(path, **kwargs):
                Path(path).write_bytes(b"plain picture")

        def save_recipe(self):
            raise AssertionError("savefig owns the write")

        def savefig(self, path, **kwargs):
            Path(path).write_bytes(b"unfinished picture")
            raise ValueError("invalid recipe")

    # Act
    error = _error(
        sio.save, BrokenRecording(), str(picture), verbose=False, no_csv=True
    )
    # Assert
    assert (error, _tree(tmp_path)) == (ValueError, before)


@pytest.mark.parametrize("earlier", [{}, {"result.png": b"earlier picture"}])
def test_failed_recorded_save_keeps_another_writers_completed_figure(tmp_path, earlier):
    # Arrange
    picture = tmp_path / "result.png"
    for name, content in earlier.items():
        (tmp_path / name).write_bytes(content)
    failing_save_started = threading.Event()
    successful_save_finished = threading.Event()

    class Recording:
        def __init__(self, fails=False):
            self.fails = fails

        def save_recipe(self):
            raise AssertionError("savefig owns the write")

        def savefig(self, path, **kwargs):
            if self.fails:
                unfinished = Path(path)
                unfinished.write_bytes(b"unfinished picture")
                unfinished.with_suffix(".yaml").write_text("unfinished recipe")
                failing_save_started.set()
                successful_save_finished.wait(10)
                raise OSError("write stopped")
            output = Path(path)
            output.write_bytes(b"finished picture")
            output.with_suffix(".yaml").write_text("finished recipe")

    def save(recording):
        return _error(sio.save, recording, str(picture), verbose=False, no_csv=True)

    # Act
    with ThreadPoolExecutor(max_workers=2) as pool:
        failed = pool.submit(save, Recording(fails=True))
        failing_save_started.wait(10)
        try:
            succeeded = pool.submit(save, Recording()).result(timeout=10)
        finally:
            successful_save_finished.set()
        failure = failed.result(timeout=10)
    # Assert
    assert (failure, succeeded, _tree(tmp_path)) == (
        OSError,
        None,
        {"result.png": b"finished picture", "result.yaml": b"finished recipe"},
    )


def test_concurrent_successful_recorded_saves_keep_image_and_recipe_together(tmp_path):
    # Arrange
    picture = tmp_path / "result.png"
    first_is_publishing_image = threading.Event()
    second_finished = threading.Event()

    class Recording:
        def __init__(self, label):
            self.label = label

        def save_recipe(self):
            raise AssertionError("savefig owns the write")

        def savefig(self, path, **kwargs):
            output = Path(path)
            output.write_bytes(self.label)
            output.with_suffix(".yaml").write_bytes(self.label)

    def pause_before_image(frame, event, function):
        if (
            event == "c_call"
            and function is os.replace
            and frame.f_locals.get("destination") == picture
        ):
            first_is_publishing_image.set()
            second_finished.wait(2)

    def first():
        sys.setprofile(pause_before_image)
        try:
            sio.save(Recording(b"first"), str(picture), verbose=False, no_csv=True)
        finally:
            sys.setprofile(None)

    # Act
    with ThreadPoolExecutor(max_workers=2) as pool:
        future = pool.submit(first)
        interleaved = first_is_publishing_image.wait(10)
        try:
            sio.save(Recording(b"second"), str(picture), verbose=False, no_csv=True)
        finally:
            second_finished.set()
        future.result(timeout=10)
    # Assert
    assert (
        interleaved,
        picture.read_bytes(),
        picture.with_suffix(".yaml").read_bytes(),
    ) == (True, b"second", b"second")


@pytest.mark.skipif(
    os.name != "posix" or os.geteuid() == 0,
    reason="requires POSIX directory permissions",
)
@pytest.mark.parametrize("failure_name", ["x.yaml", "x.png"])
def test_recorded_publication_failure_restores_prior_files(tmp_path, failure_name):
    # Arrange
    picture = tmp_path / "x.png"
    picture.write_bytes(b"old picture")
    recipe = tmp_path / "x.yaml"
    (tmp_path / "previous.yaml").write_bytes(b"old recipe")
    recipe.symlink_to("previous.yaml")
    (tmp_path / "x_data").mkdir()
    (tmp_path / "x_data" / "values.csv").write_bytes(b"old values")
    before = _tree(tmp_path)
    prior_mode = stat.S_IMODE(tmp_path.stat().st_mode)

    class Recording:
        def save_recipe(self):
            raise AssertionError("savefig owns the write")

        def savefig(self, path, **kwargs):
            staged = Path(path)
            staged.write_bytes(b"new picture")
            staged.with_suffix(".yaml").write_bytes(b"new recipe")
            staged.with_suffix(".tex").write_bytes(b"new caption")
            staged.with_name("x_data").mkdir()
            (staged.with_name("x_data") / "values.csv").write_bytes(b"new values")
            staged.with_name("x_hitmap").mkdir()
            (staged.with_name("x_hitmap") / "map.json").write_bytes(b"new map")

    def change_directory_access(frame, event, function):
        if (
            function is os.replace
            and frame.f_locals.get("destination") == tmp_path / failure_name
        ):
            if event == "c_call":
                tmp_path.chmod(0o500)
            elif event == "c_exception":
                tmp_path.chmod(prior_mode)

    # Act
    sys.setprofile(change_directory_access)
    try:
        error = _error(sio.save, Recording(), str(picture), verbose=False, no_csv=True)
    finally:
        sys.setprofile(None)
        tmp_path.chmod(prior_mode)

    # Assert
    assert (
        error,
        _tree(tmp_path),
        recipe.is_symlink(),
        (tmp_path / "x_hitmap").exists(),
    ) == (PermissionError, before, True, False)


@pytest.fixture
def recording_with_legend():
    figure = matplotlib.figure.Figure()
    axis = figure.subplots()
    (line,) = axis.plot([0, 1])
    figure._separate_legend_params = [
        dict(
            figsize=(2, 1),
            handles=[line],
            labels=["line"],
            frameon=False,
            fancybox=False,
            shadow=False,
            kwargs={},
            axis_id="ax",
        )
    ]

    class Recording:
        _fig_mpl = figure

        def save_recipe(self):
            raise AssertionError("savefig owns the write")

        def savefig(self, path, **kwargs):
            figure.savefig(path)
            Path(path).with_suffix(".yaml").write_text("title: test\n")

    return Recording()


def _logged_legend_paths(caplog):
    return [
        record.message.split(" (", 1)[0]
        for record in caplog.records
        if record.message.startswith("Saved legend to:")
    ]


def test_recorded_legend_reports_its_final_path(
    tmp_path, caplog, recording_with_legend
):
    # Arrange
    picture = tmp_path / "result.png"
    legend = tmp_path / "result_ax_legend.png"

    # Act
    with caplog.at_level("INFO"):
        sio.save(recording_with_legend, str(picture), verbose=False, no_csv=True)

    # Assert
    assert (legend.is_file(), _logged_legend_paths(caplog)) == (
        True,
        [f"Saved legend to: {legend}"],
    )


def test_recorded_legend_reports_no_success_if_placement_fails(
    tmp_path, caplog, recording_with_legend
):
    # Arrange
    picture = tmp_path / "result.png"
    picture.mkdir()
    legend = tmp_path / "result_ax_legend.png"

    # Act
    with caplog.at_level("INFO"):
        error = _error(
            sio.save, recording_with_legend, str(picture), verbose=False, no_csv=True
        )

    # Assert
    assert (error, legend.exists(), _logged_legend_paths(caplog)) == (
        FileExistsError,
        False,
        [],
    )


def test_recorded_save_keeps_earlier_files_when_separate_legend_fails(tmp_path):
    # Arrange
    picture = tmp_path / "result.png"
    picture.write_bytes(b"old picture")
    picture.with_suffix(".yaml").write_bytes(b"old recipe")
    before = _tree(tmp_path)

    class Recording:
        _fig_mpl = matplotlib.figure.Figure()
        _fig_mpl._separate_legend_params = [{}]

        def save_recipe(self):
            raise AssertionError("savefig owns the write")

        def savefig(self, path, **kwargs):
            output = Path(path)
            output.write_bytes(b"new picture")
            output.with_suffix(".yaml").write_bytes(b"new recipe")

    # Act
    error = _error(sio.save, Recording(), str(picture), verbose=False, no_csv=True)

    # Assert
    assert (error, _tree(tmp_path)) == (KeyError, before)


@pytest.mark.skipif(
    os.name != "posix" or os.geteuid() == 0,
    reason="requires POSIX directory permissions",
)
@pytest.mark.parametrize("recipe_mode", [0o600, 0o400], ids=["writable", "read_only"])
def test_recorded_publication_handles_a_read_only_destination(tmp_path, recipe_mode):
    # Arrange
    picture = tmp_path / "x.png"
    picture.write_bytes(b"old picture")
    recipe = picture.with_suffix(".yaml")
    recipe.write_bytes(b"old recipe")
    prior_mode = stat.S_IMODE(tmp_path.stat().st_mode)

    class Recording:
        def save_recipe(self):
            raise AssertionError("savefig owns the write")

        def savefig(self, path, **kwargs):
            staged = Path(path)
            staged.write_bytes(b"new picture")
            staged.with_suffix(".yaml").write_bytes(b"new recipe")

    def make_destination_read_only(frame, event, function):
        if (
            event == "c_call"
            and function is os.replace
            and frame.f_locals.get("destination") == picture
        ):
            recipe.chmod(recipe_mode)
            tmp_path.chmod(0o500)

    def save_and_capture_error():
        try:
            sio.save(Recording(), str(picture), verbose=False, no_csv=True)
        except PermissionError as error:
            return error
        return None

    # Act
    sys.setprofile(make_destination_read_only)
    try:
        error = save_and_capture_error()
    finally:
        sys.setprofile(None)
        tmp_path.chmod(prior_mode)
    backups = [
        (
            (backup / "x.png").read_bytes(),
            (backup / "x.yaml").read_bytes(),
            str(backup) in "\n".join(error.__notes__),
        )
        for backup in tmp_path.glob(".figrecipe-previous-*")
        if (backup / "x.yaml").is_file()
    ]
    expected = {
        0o600: (b"old recipe", []),
        0o400: (b"new recipe", [(b"old picture", b"old recipe", True)]),
    }

    # Assert
    assert (type(error), recipe.read_bytes(), backups) == (
        PermissionError,
        *expected[recipe_mode],
    )
