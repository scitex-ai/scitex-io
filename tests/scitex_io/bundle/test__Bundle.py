#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Bundles of every kind can be saved and loaded with the default settings."""

import contextlib
import io
import warnings
import zipfile

import matplotlib
import pandas as pd
import pytest

matplotlib.use("Agg")

from matplotlib import pyplot as plt  # noqa: E402

import scitex_io.bundle  # noqa: E402
from scitex_io.bundle import (  # noqa: E402
    Bundle,
    BundleNotFoundError,
    from_matplotlib,
)
from scitex_io.bundle._children import ValidationError, embed_child  # noqa: E402
from scitex_io.bundle._storage import get_storage  # noqa: E402

TABLE = b"x,y\n1,2\n3,4\n"
KINDS = ["figure", "plot", "table", "stats", "text", "shape", "image"]


def _png():
    fig, ax = plt.subplots(figsize=(1, 1))
    ax.plot([0, 1])
    buf = io.BytesIO()
    fig.savefig(buf, format="png")
    plt.close(fig)
    return buf.getvalue()


def _fill(bundle, tmp_path):
    """Give a new bundle the content its kind is for."""
    kind = bundle.bundle_type
    if kind == "figure":
        child = tmp_path / "child"
        _new(child, "text", tmp_path).save()
        bundle.add_child(child, label="A")
    elif kind == "plot":
        bundle.storage.write("payload/data.csv", TABLE)
        bundle.encoding = {
            "traces": [
                {"trace_id": "t", "x": {"column": "x"}, "y": {"column": "y"}},
            ]
        }
    elif kind == "table":
        bundle.storage.write("payload/table.csv", TABLE)
    elif kind == "stats":
        pytest.importorskip("scitex_stats", minversion="1.6.0")
        from scitex_io.bundle.kinds._stats import test_result_to_stats

        bundle.stats = test_result_to_stats({"method": "t-test", "p_value": 0.01})
    elif kind == "text":
        spec = bundle.spec.to_dict()
        bundle.spec = {**spec, "text": {"content": "hello"}}
    elif kind == "shape":
        spec = bundle.spec.to_dict()
        bundle.spec = {**spec, "shape": {"shape_type": "rectangle"}}
    elif kind == "image":
        bundle.storage.write("payload/image.png", _png())
    return bundle


def _new(path, kind, tmp_path):
    return _fill(Bundle(path, create=True, kind=kind), tmp_path)


def _content(bundle):
    """What the bundle holds, without the time of the last change."""
    held = bundle.to_dict()
    held["spec"].pop("modified_at")
    del held["path"], held["is_zip"]
    if held.get("stats") == {"analyses": []}:
        del held["stats"]  # a new bundle has an empty list, a loaded one nothing
    files = [
        n
        for n in sorted(bundle.storage.list())
        if n.startswith(("payload/", "children/"))
    ]
    return held, {n: bundle.storage.read(n) for n in files}


@pytest.mark.parametrize("suffix", ["", ".zip"], ids=["folder", "zip"])
@pytest.mark.parametrize("kind", KINDS)
def test_new_bundle_is_saved_and_loaded(tmp_path, kind, suffix):
    # Arrange
    path = tmp_path / f"new{suffix}"
    bundle = _new(path, kind, tmp_path)
    # Act
    bundle.save()
    # Assert
    assert _content(Bundle(path)) == _content(bundle)


@pytest.mark.parametrize("suffix", ["", ".zip"], ids=["folder", "zip"])
@pytest.mark.parametrize("kind", KINDS)
def test_saved_bundle_is_valid_without_warnings(tmp_path, kind, suffix):
    # Arrange
    path = tmp_path / f"new{suffix}"
    _new(path, kind, tmp_path).save()
    # Act
    result = Bundle(path).validate("strict")
    # Assert
    assert (result.errors, result.warnings) == ([], [])


@pytest.mark.parametrize("kind", KINDS)
def test_loaded_bundle_can_be_changed_and_saved_again(tmp_path, kind):
    # Arrange
    path = tmp_path / "new.zip"
    _new(path, kind, tmp_path).save()
    bundle = Bundle(path)
    bundle.spec.name = "renamed"
    # Act
    bundle.save()
    # Assert
    assert _content(Bundle(path)) == _content(bundle)


@pytest.mark.parametrize("kind", KINDS)
def test_empty_bundle_can_be_saved_and_loaded(tmp_path, kind):
    # Arrange
    path = tmp_path / "empty"
    # Act
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", UserWarning)
        Bundle(path, create=True, kind=kind).save()
    # Assert
    assert Bundle(path).bundle_type == kind


@pytest.mark.parametrize(
    "kind, file", [("table", "payload/table.csv"), ("image", "payload/image.png")]
)
def test_saving_without_the_data_warns_and_names_the_file(tmp_path, kind, file):
    # Arrange
    kind_schema = f"scitex.io.bundle.payload.{kind}@1"
    bundle = Bundle(tmp_path / "empty", create=True, kind=kind)
    bundle.spec.payload_schema = kind_schema
    # Act
    save = bundle.save
    # Assert
    with pytest.warns(UserWarning, match=f"without data: {file} is missing"):
        save()


def test_strict_saving_refuses_a_table_without_data(tmp_path):
    # Arrange
    bundle = Bundle(tmp_path / "empty", create=True, kind="table")
    # Act
    save = bundle.save
    # Assert
    with pytest.raises(ValidationError, match="payload/table.csv"):
        save(validation_level="strict")


@pytest.mark.parametrize("kind", ["figure", "plot", "table", "image"])
def test_saving_to_another_path_takes_the_data_along(tmp_path, kind):
    # Arrange
    bundle = _new(tmp_path / "one.zip", kind, tmp_path)
    bundle.save()
    # Act
    bundle.save(tmp_path / "two")
    # Assert
    assert _content(Bundle(tmp_path / "two")) == _content(Bundle(tmp_path / "one.zip"))


def _another_bundle(path, tmp_path):
    """A bundle at ``path`` with a child and a payload file."""
    bundle = Bundle(path, create=True, kind="figure")
    _fill(bundle, tmp_path)
    bundle.storage.write("payload/table.csv", b"old\n")
    bundle.save()
    return bundle


def _files(path):
    storage = get_storage(path)
    return {n: storage.read(n) for n in storage.list()}


@pytest.mark.parametrize("suffix", ["", ".zip"], ids=["folder", "zip"])
def test_another_bundle_at_the_new_path_is_refused_by_name(tmp_path, suffix):
    # Arrange
    old = _another_bundle(tmp_path / f"old{suffix}", tmp_path)
    child = old.spec.children[0]
    bundle = Bundle(tmp_path / f"new{suffix}", create=True, kind="figure")
    # Act
    save = bundle.save
    # Assert
    with pytest.raises(
        FileExistsError, match=rf"\(children/{child}, payload/table.csv\): delete it"
    ):
        save(old.path)


@pytest.mark.parametrize("suffix", ["", ".zip"], ids=["folder", "zip"])
def test_refused_saving_changes_no_file_and_not_the_path(tmp_path, suffix):
    # Arrange
    old = _another_bundle(tmp_path / f"old{suffix}", tmp_path)
    before = _files(old.path)
    bundle = Bundle(tmp_path / f"new{suffix}", create=True, kind="figure")
    # Act
    with contextlib.suppress(FileExistsError):
        bundle.save(old.path)
    # Assert
    assert (_files(old.path), bundle.path) == (before, tmp_path / f"new{suffix}")


@pytest.mark.parametrize("suffix", ["", ".zip"], ids=["folder", "zip"])
def test_other_files_at_the_new_path_are_kept(tmp_path, suffix):
    # Arrange
    target = get_storage(tmp_path / f"there{suffix}")
    target.write("notes.txt", b"mine")
    bundle = _new(tmp_path / "new", "table", tmp_path)
    # Act
    bundle.save(target.path)
    # Assert
    assert (target.read("notes.txt"), target.read("payload/table.csv")) == (
        b"mine",
        TABLE,
    )


@pytest.mark.parametrize("suffix", ["", ".zip"], ids=["folder", "zip"])
def test_saving_the_same_bundle_there_again_is_allowed(tmp_path, suffix):
    # Arrange
    bundle = _new(tmp_path / "one", "figure", tmp_path)
    bundle.save()
    Bundle(tmp_path / "one").save(tmp_path / f"two{suffix}")
    bundle.spec.name = "renamed"
    # Act
    bundle.save(tmp_path / f"two{suffix}")
    # Assert
    assert Bundle(tmp_path / f"two{suffix}").spec.name == "renamed"


def test_half_written_folder_is_not_taken_for_a_bundle(tmp_path):
    # Arrange: a file named children stops the saving in the middle
    bundle = _new(tmp_path / "one", "figure", tmp_path)
    (tmp_path / "two").mkdir()
    (tmp_path / "two" / "children").write_text("")
    with contextlib.suppress(OSError):
        bundle.save(tmp_path / "two")
    # Act
    load = Bundle
    # Assert
    with pytest.raises(BundleNotFoundError, match="may have been interrupted"):
        load(tmp_path / "two")


def test_manifest_and_spec_are_written_last(tmp_path):
    # Arrange
    path = tmp_path / "new.zip"
    _new(path, "figure", tmp_path).save(render=False)
    # Act
    with zipfile.ZipFile(path) as zf:
        names = zf.namelist()
    # Assert
    assert names[-2:] == ["new/canonical/spec.json", "new/manifest.json"]


def test_child_of_an_older_bundle_is_not_loaded_as_a_child(tmp_path):
    # Arrange: a new bundle is created where another one was
    old = _another_bundle(tmp_path / "old", tmp_path)
    Bundle(old.path, create=True, kind="figure").save()
    # Act
    children = Bundle(old.path).load_children()
    # Assert
    assert children == {}


def test_plot_is_drawn_in_the_size_of_the_bundle(tmp_path):
    # Arrange
    bundle = Bundle(
        tmp_path / "p", create=True, size_mm={"width": 50.8, "height": 25.4}
    )
    _fill(bundle, tmp_path)
    # Act
    fig = bundle.render()
    # Assert
    assert (
        tuple(fig.get_size_inches().round(6)),
        fig.axes[0].lines[0].get_ydata().tolist(),
    ) == ((2.0, 1.0), [2, 4])


def test_bundle_saved_without_a_manifest_can_be_saved_again(tmp_path):
    # Arrange: from_matplotlib is one way to a bundle
    path = tmp_path / "old"
    fig, ax = plt.subplots()
    ax.plot([1, 2], [3, 4])
    from_matplotlib(fig, path, csv_df=pd.DataFrame({"x": [1, 2], "y": [3, 4]}))
    plt.close(fig)
    (path / "manifest.json").unlink(missing_ok=True)
    # Act
    Bundle(path).save()
    # Assert
    assert (path / "manifest.json").exists()


def test_saving_again_keeps_the_picture_of_the_original_figure(tmp_path):
    # Arrange: render() would draw this scatter plot as a line
    path = tmp_path / "scatter"
    fig, ax = plt.subplots()
    ax.scatter([1, 2, 3], [3, 1, 2])
    data = pd.DataFrame({"x": [1, 2, 3], "y": [3, 1, 2]})
    from_matplotlib(fig, path, csv_df=data)
    plt.close(fig)
    picture = path / "artifacts/exports/figure.png"
    before = picture.read_bytes()
    # Act
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", UserWarning)
        Bundle(path).save()
    # Assert
    assert picture.read_bytes() == before


def test_embed_child_accepts_a_valid_child_when_asked_to_check(tmp_path):
    # Arrange
    child = _new(tmp_path / "child", "text", tmp_path)
    child.save()
    parent = Bundle(tmp_path / "parent", create=True, kind="figure")
    # Act
    _, child_id = embed_child(parent.storage, child.path, validate=True)
    # Assert
    assert child_id == child.spec.id


def test_load_names_bundle_for_a_folder_only_bundle_can_open(tmp_path):
    # Arrange
    path = tmp_path / "table"
    _new(path, "table", tmp_path).save()
    # Act
    load = scitex_io.bundle.load
    # Assert
    with pytest.raises(BundleNotFoundError, match="Open it with"):
        load(path)


# EOF
