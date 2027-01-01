#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Tests for ``scitex_io._path_modules._symlink``.

``_symlink`` / ``_symlink_to`` are the convenience-link helpers used by
``save(..., symlink_from_cwd=...)`` / ``symlink_to=...``. ``sh`` is the
small ``subprocess.run`` wrapper they use to shell out to ``ln`` / ``rm``.

Real-collaborator style: every test runs the real helpers against real
paths under ``tmp_path`` (and the real ``sh`` → real ``ln``/``rm``). No
mocks. The self-loop-guard test (scitex-io#55) crafts the exact argument
shape that drives ``_symlink``'s defensive ``rel_target == basename``
branch and asserts the link is refused.
"""

from __future__ import annotations

import os
import threading

import numpy as np
import pandas as pd
import pytest

import scitex_io as sio
from scitex_io._path_modules._symlink import _symlink, _symlink_to, sh

# ---------------------------------------------------------------------------
# sh — the subprocess wrapper
# ---------------------------------------------------------------------------


class TestSh:
    def test_sh_returns_true_on_success(self):
        # Arrange — `true` always exits 0.
        # Act
        ok = sh(["true"])
        # Assert
        assert ok is True

    def test_sh_returns_false_on_failure(self):
        # Arrange — `false` always exits non-zero.
        # Act
        ok = sh(["false"])
        # Assert
        assert ok is False

    def test_sh_runs_argv_list_not_just_first_token(self, tmp_path):
        # Regression: a prior shell=True bug ran only command[0]. Verify
        # the full argv reaches the program by having `touch` create a
        # real file named by argv[1].
        # Arrange
        target = tmp_path / "created_by_sh.txt"
        # Act
        ok = sh(["touch", str(target)])
        # Assert
        assert ok is True and target.exists()


# ---------------------------------------------------------------------------
# _symlink — cwd-anchor link creation
# ---------------------------------------------------------------------------


class TestSymlink:
    def test_creates_cwd_anchor_symlink(self, tmp_path):
        # Arrange — a real saved file + a distinct cwd-anchor location.
        saved = tmp_path / "out" / "data.npy"
        saved.parent.mkdir(parents=True)
        saved.write_bytes(b"\x00")
        anchor = tmp_path / "data.npy"
        # Act — spath != spath_cwd, target resolves elsewhere → link made.
        _symlink(
            spath=str(saved),
            spath_cwd=str(anchor),
            symlink_from_cwd=True,
            verbose=False,
            spath_final=str(saved),
        )
        # Assert
        assert anchor.is_symlink()

    def test_cwd_anchor_resolves_to_saved_file(self, tmp_path):
        # Arrange
        saved = tmp_path / "out" / "data.npy"
        saved.parent.mkdir(parents=True)
        saved.write_bytes(b"payload")
        anchor = tmp_path / "data.npy"
        # Act
        _symlink(
            spath=str(saved),
            spath_cwd=str(anchor),
            symlink_from_cwd=True,
            verbose=False,
            spath_final=str(saved),
        )
        # Assert — following the link reaches the real bytes.
        assert anchor.resolve().read_bytes() == b"payload"

    def test_no_link_when_symlink_from_cwd_false(self, tmp_path):
        # Arrange
        saved = tmp_path / "out" / "data.npy"
        saved.parent.mkdir(parents=True)
        saved.write_bytes(b"\x00")
        anchor = tmp_path / "data.npy"
        # Act — feature disabled → nothing created at the anchor.
        _symlink(
            spath=str(saved),
            spath_cwd=str(anchor),
            symlink_from_cwd=False,
            verbose=False,
            spath_final=str(saved),
        )
        # Assert
        assert not anchor.exists()

    def test_no_link_when_spath_equals_spath_cwd(self, tmp_path):
        # Arrange — when the saved path IS the anchor, there is nothing to
        # link (the `spath != spath_cwd` guard short-circuits).
        same = tmp_path / "data.npy"
        same.write_bytes(b"\x00")
        # Act
        _symlink(
            spath=str(same),
            spath_cwd=str(same),
            symlink_from_cwd=True,
            verbose=False,
            spath_final=str(same),
        )
        # Assert — still a regular file, not replaced by a self-symlink.
        assert same.is_file() and not same.is_symlink()

    def test_self_loop_guard_refuses_link_when_rel_target_is_own_basename(
        self, tmp_path
    ):
        # scitex-io#55 defensive guard: if the relative target computed
        # against dirname(spath_cwd) equals basename(spath_cwd), creating
        # the link would make a `x -> x` self-loop. The guard logs and
        # returns WITHOUT creating anything.
        #
        # Craft the exact shape: spath_cwd lives in <tmp>/d/x.csv; pass a
        # DISTINCT spath (so the `spath != spath_cwd` gate passes) but a
        # spath_final equal to spath_cwd, so
        # relpath(spath_final, dirname(spath_cwd)) == "x.csv" ==
        # basename(spath_cwd) → guard fires.
        # Arrange
        d = tmp_path / "d"
        d.mkdir()
        anchor = d / "x.csv"  # spath_cwd
        # Act
        _symlink(
            spath=str(tmp_path / "elsewhere" / "x.csv"),  # != anchor
            spath_cwd=str(anchor),
            symlink_from_cwd=True,
            verbose=False,
            spath_final=str(anchor),  # rel target folds to own basename
        )
        # Assert — guard refused: no file/symlink created at the anchor.
        assert not anchor.exists() and not anchor.is_symlink()

    def test_self_loop_guard_does_not_raise(self, tmp_path):
        # Arrange — same self-loop shape; the guard must return cleanly,
        # never raise.
        d = tmp_path / "d"
        d.mkdir()
        anchor = d / "x.csv"
        completed = False
        # Act
        _symlink(
            spath=str(tmp_path / "elsewhere" / "x.csv"),
            spath_cwd=str(anchor),
            symlink_from_cwd=True,
            verbose=False,
            spath_final=str(anchor),
        )
        completed = True
        # Assert
        assert completed


# ---------------------------------------------------------------------------
# _symlink_to — explicit destination link
# ---------------------------------------------------------------------------


class TestSymlinkTo:
    def test_creates_symlink_at_destination(self, tmp_path):
        # Arrange
        saved = tmp_path / "out" / "data.npy"
        saved.parent.mkdir(parents=True)
        saved.write_bytes(b"\x00")
        dest = tmp_path / "links" / "alias.npy"
        # Act
        _symlink_to(str(saved), str(dest), verbose=False)
        # Assert
        assert dest.is_symlink()

    def test_destination_resolves_to_saved_file(self, tmp_path):
        # Arrange
        saved = tmp_path / "out" / "data.npy"
        saved.parent.mkdir(parents=True)
        saved.write_bytes(b"payload")
        dest = tmp_path / "links" / "alias.npy"
        # Act
        _symlink_to(str(saved), str(dest), verbose=False)
        # Assert
        assert dest.resolve().read_bytes() == b"payload"

    def test_accepts_pathlib_destination(self, tmp_path):
        # Arrange — symlink_to passed as a Path is coerced via str().
        from pathlib import Path

        saved = tmp_path / "out" / "data.npy"
        saved.parent.mkdir(parents=True)
        saved.write_bytes(b"\x00")
        dest = Path(tmp_path) / "links" / "alias.npy"
        # Act
        _symlink_to(str(saved), dest, verbose=False)
        # Assert
        assert dest.is_symlink()

    def test_no_destination_creates_nothing(self, tmp_path):
        # Arrange — falsy symlink_to short-circuits (no link requested).
        saved = tmp_path / "data.npy"
        saved.write_bytes(b"\x00")
        before = set(os.listdir(tmp_path))
        # Act
        _symlink_to(str(saved), None, verbose=False)
        # Assert — directory contents unchanged.
        assert set(os.listdir(tmp_path)) == before




class TestEarlierFilesAtTheLink:
    """A link replaces a link, never a file or what an earlier link points to."""

    def test_second_save_with_the_same_link_keeps_the_first_file(self, tmp_path):
        # Arrange
        link = str(tmp_path / "latest.json")
        first = tmp_path / "run1.json"
        sio.save([1], str(first), symlink_to=link, verbose=False)
        # Act
        sio.save([2], str(tmp_path / "run2.json"), symlink_to=link, verbose=False)
        # Assert
        assert (first.is_symlink(), first.read_text().split()) == (False, ["[", "1", "]"])

    def test_link_points_to_the_file_saved_last(self, tmp_path):
        # Arrange
        link = tmp_path / "latest.json"
        sio.save([1], str(tmp_path / "run1.json"), symlink_to=link, verbose=False)
        # Act
        sio.save([2], str(tmp_path / "run2.json"), symlink_to=link, verbose=False)
        # Assert
        assert os.readlink(link) == "run2.json"

    def test_real_file_at_the_link_stays(self, tmp_path):
        # Arrange
        real = tmp_path / "real.json"
        real.write_text("earlier")
        # Act
        sio.save([2], str(tmp_path / "run2.json"), symlink_to=real, verbose=False)
        # Assert
        assert (real.is_symlink(), real.read_text()) == (False, "earlier")

    def test_real_file_in_a_folder_given_as_link_stays(self, tmp_path):
        # Arrange
        real = tmp_path / "latest" / "run.json"
        real.parent.mkdir()
        real.write_text("earlier")
        # Act
        sio.save(
            [2], str(tmp_path / "run.json"), symlink_to=real.parent, verbose=False
        )
        # Assert
        assert (real.is_symlink(), real.read_text()) == (False, "earlier")

    def test_link_goes_into_a_folder_given_as_link(self, tmp_path):
        # Arrange
        folder = tmp_path / "latest"
        folder.mkdir()
        # Act
        sio.save([2], str(tmp_path / "run.json"), symlink_to=folder, verbose=False)
        # Assert
        assert (folder / "run.json").resolve() == tmp_path / "run.json"


def _standing(folder):
    """What stands in ``folder``: content of files, and ``-> name`` for links."""
    return {
        p.name: f"-> {os.path.basename(os.readlink(p))}"
        if p.is_symlink()
        else ("folder" if p.is_dir() else p.read_text())
        for p in folder.iterdir()
    }


class Picture:
    """Is saved as a picture with a CSV file beside it."""

    def __init__(self, number):
        self.number = number

    def savefig(self, path, **options):
        with open(path, "w") as file:
            file.write(f"picture {self.number}")

    def export_as_csv(self):
        return pd.DataFrame({"number": [self.number]})


class TestEveryKindOfLink:
    def test_folder_that_is_missing_loses_no_file_of_the_run(self, tmp_path):
        # Arrange: ``./data`` is meant as a folder, but there is none yet
        out = tmp_path / "out"
        # Act
        for name in ("a.txt", "b.txt", "c.txt"):
            sio.save(name, str(out / name), symlink_to=tmp_path / "data", verbose=False)
        # Assert
        assert _standing(out) == {n: n for n in ("a.txt", "b.txt", "c.txt")}

    def test_link_to_a_data_folder_stays_and_gets_the_new_link(self, tmp_path):
        # Arrange
        disk = tmp_path / "disk"
        disk.mkdir()
        (tmp_path / "data").symlink_to(disk)
        # Act
        sio.save("1", str(tmp_path / "a.txt"), symlink_to=tmp_path / "data")
        # Assert
        assert (_standing(tmp_path)["data"], _standing(disk)) == (
            "-> disk",
            {"a.txt": "-> a.txt"},
        )

    def test_second_store_changes_the_link_not_the_first_store(self, tmp_path):
        # Arrange
        pytest.importorskip("zarr")
        link = tmp_path / "latest.zarr"
        sio.save({"x": np.ones(3)}, str(tmp_path / "1.zarr"), symlink_to=link)
        before = sorted(os.listdir(tmp_path / "1.zarr"))
        # Act
        sio.save({"x": np.ones(3)}, str(tmp_path / "2.zarr"), symlink_to=link)
        # Assert
        assert (_standing(tmp_path)["latest.zarr"], before) == (
            "-> 2.zarr",
            sorted(os.listdir(tmp_path / "1.zarr")),
        )

    def test_real_store_at_the_link_stays_as_it_is(self, tmp_path):
        # Arrange
        pytest.importorskip("zarr")
        real = tmp_path / "real.zarr"
        sio.save({"x": np.ones(3)}, str(real))
        before = sorted(os.listdir(real))
        # Act
        sio.save({"x": np.ones(3)}, str(tmp_path / "2.zarr"), symlink_to=real)
        # Assert
        assert sorted(os.listdir(real)) == before

    def test_csv_beside_an_earlier_picture_stays(self, tmp_path):
        # Arrange
        link = tmp_path / "latest.png"
        sio.save(Picture(1), str(tmp_path / "run1.png"), symlink_to=link)
        # Act
        sio.save(Picture(2), str(tmp_path / "run2.png"), symlink_to=link)
        # Assert
        found = _standing(tmp_path)
        assert [found[n] for n in ("run1.png", "latest.csv")] + [
            "1" in found["run1.csv"]
        ] == ["picture 1", "-> run2.csv", True]

    def test_second_link_from_the_working_folder_keeps_the_first_file(self, tmp_path):
        # Arrange
        for name in ("run1", "run2"):
            (tmp_path / name).write_text(name)
        link = str(tmp_path / "x")
        _symlink(str(tmp_path / "run1"), link, True, False)
        # Act
        _symlink(str(tmp_path / "run2"), link, True, False)
        # Assert
        assert _standing(tmp_path) == {"run1": "run1", "run2": "run2", "x": "-> run2"}

    def test_folder_at_the_link_from_the_working_folder_stays(self, tmp_path):
        # Arrange
        (tmp_path / "x").mkdir()
        (tmp_path / "run1").write_text("run1")
        # Act
        _symlink(str(tmp_path / "run1"), str(tmp_path / "x"), True, False)
        # Assert
        assert _standing(tmp_path / "x") == {}


class TestFolderForLinks:
    """``symlink_to="./data"`` collects links, also if there is no folder yet."""

    def test_missing_folder_is_made_and_holds_every_link(self, tmp_path):
        # Arrange
        data = tmp_path / "data"
        # Act
        for name in ("a.txt", "b.txt"):
            sio.save(name, str(tmp_path / name), symlink_to=data, verbose=False)
        # Assert
        assert _standing(data) == {"a.txt": "-> a.txt", "b.txt": "-> b.txt"}

    def test_slash_at_the_end_means_a_folder(self, tmp_path):
        # Arrange
        data = f"{tmp_path}/run_v1.2/"
        # Act
        sio.save("1", str(tmp_path / "a.txt"), symlink_to=data, verbose=False)
        # Assert
        assert _standing(tmp_path / "run_v1.2") == {"a.txt": "-> a.txt"}

    def test_name_with_an_ending_is_a_link(self, tmp_path):
        # Arrange
        link = tmp_path / "latest.txt"
        # Act
        sio.save("1", str(tmp_path / "a.txt"), symlink_to=link, verbose=False)
        # Assert
        assert _standing(tmp_path)["latest.txt"] == "-> a.txt"

    def test_earlier_link_without_an_ending_stays_a_link(self, tmp_path):
        # Arrange
        (tmp_path / "a.txt").write_text("a")
        (tmp_path / "latest").symlink_to(tmp_path / "a.txt")
        # Act
        sio.save("b", str(tmp_path / "b.txt"), symlink_to=tmp_path / "latest")
        # Assert
        assert _standing(tmp_path)["latest"] == "-> b.txt"

    def test_csv_beside_a_picture_goes_into_a_missing_folder(self, tmp_path):
        # Arrange
        data = tmp_path / "data"
        # Act
        sio.save(Picture(1), str(tmp_path / "p.png"), symlink_to=data)
        # Assert
        assert _standing(data) == {"p.png": "-> p.png", "p.csv": "-> p.csv"}

    def test_csv_beside_a_picture_goes_into_a_folder_that_is_there(self, tmp_path):
        # Arrange
        data = tmp_path / "data"
        data.mkdir()
        # Act
        sio.save(Picture(1), str(tmp_path / "p.png"), symlink_to=data)
        # Assert
        assert _standing(data) == {"p.png": "-> p.png", "p.csv": "-> p.csv"}


class TestLinkInOneStep:
    """Whoever opens the link while it is moved on finds the earlier or the new file."""

    @staticmethod
    def _times_missing(link, move_on):
        missing, done = [], threading.Event()

        def look():
            while not done.is_set():
                missing.append(not os.path.exists(link))

        reader = threading.Thread(target=look)
        reader.start()
        for number in range(40):
            move_on(number % 2)
        done.set()
        reader.join()
        return sum(missing)

    def test_symlink_to_is_never_missing(self, tmp_path):
        # Arrange
        link = str(tmp_path / "latest")
        files = [str(tmp_path / name) for name in ("run0", "run1")]
        for file in files:
            open(file, "w").close()
        os.symlink("run0", link)
        # Act
        missing = self._times_missing(
            link, lambda n: _symlink_to(files[n], link, verbose=False)
        )
        # Assert
        assert (missing, sorted(os.listdir(tmp_path))) == (0, ["latest", "run0", "run1"])

    def test_symlink_from_cwd_is_never_missing(self, tmp_path):
        # Arrange
        link = str(tmp_path / "latest")
        files = [str(tmp_path / name) for name in ("run0", "run1")]
        for file in files:
            open(file, "w").close()
        os.symlink("run0", link)
        # Act
        missing = self._times_missing(
            link, lambda n: _symlink(files[n], link, True, False)
        )
        # Assert
        assert (missing, sorted(os.listdir(tmp_path))) == (0, ["latest", "run0", "run1"])

    def test_link_is_relative_also_through_a_linked_folder(self, tmp_path):
        # Arrange: ``data`` is a link to a folder on another level
        (tmp_path / "disk" / "deep").mkdir(parents=True)
        (tmp_path / "data").symlink_to(tmp_path / "disk" / "deep")
        (tmp_path / "run").write_text("run")
        # Act
        _symlink_to(str(tmp_path / "run"), f"{tmp_path}/data/x", verbose=False)
        # Assert
        assert os.readlink(tmp_path / "disk" / "deep" / "x") == "../../run"


if __name__ == "__main__":
    pytest.main([os.path.abspath(__file__)])
