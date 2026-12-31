"""Functions that write files keep the earlier ones until the new ones are complete."""

import stat
import subprocess
import sys
import zipfile

import h5py
import numpy as np
import pytest
from PIL import Image

import scitex_io as sio
from scitex_io.bundle import _core as bundles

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
