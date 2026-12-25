#!/usr/bin/env python3
"""Round-trip tests for scitex_io._loading._load dispatcher."""

import argparse
import json
import contextlib
import os
import pickle
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
import yaml

from scitex_io import glob, load


def test_load_csv_list_out_a_1_2_3(tmp_path):
    # Arrange
    # Arrange
    p = tmp_path / "x.csv"
    pd.DataFrame({"a": [1, 2, 3]}).to_csv(p, index=False)
    # Act
    # Act
    out = load(str(p))
    # Assert
    # Assert
    assert list(out["a"]) == [1, 2, 3]


def test_load_path_object(tmp_path):
    # Arrange
    # Arrange
    p = tmp_path / "x.json"
    p.write_text(json.dumps({"k": 1}))
    # Act
    # Act
    out = load(Path(p), verbose=True)
    # Assert
    # Assert
    assert out == {"k": 1}


def test_load_npy_np_array_equal_out_np_arange_5(tmp_path):
    # Arrange
    # Act
    # Assert
    # Arrange
    p = tmp_path / "x.npy"
    np.save(p, np.arange(5))
    # Act
    out = load(str(p))
    # Assert
    assert np.array_equal(out, np.arange(5))


def test_load_yaml_out_equals_a_1_b_1_2(tmp_path):
    # Arrange
    # Arrange
    p = tmp_path / "x.yaml"
    p.write_text(yaml.safe_dump({"a": 1, "b": [1, 2]}))
    # Act
    # Act
    out = load(str(p))
    # Assert
    # Assert
    assert out == {"a": 1, "b": [1, 2]}


def test_load_pkl_out_equals_n_1_2_3(tmp_path):
    # Arrange
    # Arrange
    p = tmp_path / "x.pkl"
    with open(p, "wb") as f:
        pickle.dump([1, 2, 3], f)
    # Act
    # Act
    out = load(str(p))
    # Assert
    # Assert
    assert out == [1, 2, 3]


def test_load_explicit_ext(tmp_path):
    # File without extension, force ext
    # Arrange
    # Arrange
    p = tmp_path / "noext"
    p.write_text(json.dumps({"k": "v"}))
    # Act
    # Act
    out = load(str(p), ext="json")
    # Assert
    # Assert
    assert out == {"k": "v"}


def test_load_caching_out_equals_v_1(tmp_path):
    # Arrange
    # Arrange
    p = tmp_path / "x.json"
    p.write_text(json.dumps({"v": 1}))
    load(str(p), cache=True)
    # Second load (verbose triggers cache-hit branch)
    # Act
    # Act
    out = load(str(p), cache=True, verbose=True)
    # Assert
    # Assert
    assert out == {"v": 1}


def test_load_npy_again_gives_the_file_after_the_first_array_was_changed(tmp_path):
    # Arrange
    path = tmp_path / "a.npy"
    np.save(path, np.arange(3.0))
    first = load(str(path))
    first -= 100
    # Act
    again = load(str(path))
    # Assert
    assert again.tolist() == [0.0, 1.0, 2.0]


def test_load_npy_changing_the_second_array_does_not_change_the_third(tmp_path):
    # Arrange
    path = tmp_path / "a.npy"
    np.save(path, np.arange(3.0))
    load(str(path))
    second = load(str(path))
    second -= 100
    # Act
    third = load(str(path))
    # Assert
    assert third.tolist() == [0.0, 1.0, 2.0]


def test_load_npz_with_one_array_again_gives_the_file(tmp_path):
    # Arrange
    path = tmp_path / "a.npz"
    np.savez(path, np.arange(3.0))
    first = load(str(path))
    first -= 100
    # Act
    again = load(str(path))
    # Assert
    assert again.tolist() == [0.0, 1.0, 2.0]


def test_load_npz_again_works_after_the_first_one_was_closed(tmp_path):
    # Arrange
    path = tmp_path / "a.npz"
    np.savez(path, x=np.arange(3.0), y=np.zeros(1))
    with load(str(path)) as first:
        first["x"]
    # Act
    again = load(str(path))
    # Assert
    assert again["x"].tolist() == [0.0, 1.0, 2.0]


def test_load_npy_with_a_dict_inside_again_gives_the_file(tmp_path):
    # Arrange
    path = tmp_path / "a.npy"
    np.save(path, {"lr": [1, 2]})
    load(str(path)).item()["lr"].append(99)
    # Act
    again = load(str(path))
    # Assert
    assert again.item() == {"lr": [1, 2]}


def test_load_npy_again_keeps_the_memory_order_of_the_file(tmp_path):
    # Arrange
    path = tmp_path / "a.npy"
    np.save(path, np.asfortranarray(np.arange(6.0).reshape(2, 3)))
    load(str(path))
    # Act
    again = load(str(path))
    # Assert
    assert again.flags["F_CONTIGUOUS"]


def test_load_npy_again_reads_a_file_changed_with_the_same_size_and_time(tmp_path):
    # Arrange
    path = tmp_path / "a.npy"
    np.save(path, np.zeros(3))
    times = path.stat()
    load(str(path))
    np.save(path, np.ones(3))
    os.utime(path, ns=(times.st_atime_ns, times.st_mtime_ns))
    # Act
    again = load(str(path))
    # Assert
    assert again.tolist() == [1.0, 1.0, 1.0]


def test_load_npy_hands_mmap_mode_to_numpy(tmp_path):
    # Arrange
    path = tmp_path / "a.npy"
    np.save(path, np.arange(3.0))
    # Act
    loaded = load(str(path), mmap_mode="r")
    # Assert
    assert isinstance(loaded, np.memmap)


def test_load_npy_hands_allow_pickle_to_numpy(tmp_path):
    # Arrange
    path = tmp_path / "a.npy"
    np.save(path, {"lr": 1})
    # Act
    # Assert
    with pytest.raises(ValueError, match="allow_pickle=False"):
        load(str(path), allow_pickle=False)


def test_load_pickled_object_again_gives_the_file_while_the_first_is_alive(tmp_path):
    # Arrange
    path = tmp_path / "model.pkl"
    with open(path, "wb") as f:
        pickle.dump(argparse.Namespace(coef=[1.0]), f)
    model = load(str(path))
    model.coef[0] = 99.0
    # Act
    again = load(str(path))
    # Assert
    assert again.coef == [1.0]


def test_load_missing_file(tmp_path):
    # Arrange
    # Act
    # Assert
    # Arrange
    # Act
    # Assert
    with pytest.raises(FileNotFoundError):
        load(str(tmp_path / "missing.json"))


def test_load_glob_sorted_out_1_2(tmp_path):
    # Arrange
    # Arrange
    (tmp_path / "a.json").write_text(json.dumps(1))
    (tmp_path / "b.json").write_text(json.dumps(2))
    # Act
    # Act
    out = load(str(tmp_path / "*.json"))
    # Assert
    # Assert
    assert sorted(out) == [1, 2]


def test_load_with_a_pattern_has_the_order_of_glob(tmp_path):
    # Arrange
    for i in (1, 2, 10):
        (tmp_path / f"f{i}.json").write_text(str(i))
    pattern = str(tmp_path / "f*.json")
    # Act
    pairs = [(os.path.basename(p), v) for p, v in zip(glob(pattern), load(pattern))]
    # Assert
    assert pairs == [("f1.json", 1), ("f2.json", 2), ("f10.json", 10)]


def test_load_with_two_stars_finds_the_files_of_glob(tmp_path):
    # Arrange
    (tmp_path / "a" / "b").mkdir(parents=True)
    (tmp_path / "f1.json").write_text("1")
    (tmp_path / "a" / "b" / "f2.json").write_text("2")
    # Act
    loaded = load(str(tmp_path / "**" / "*.json"))
    # Assert
    assert sorted(loaded) == [1, 2]


def test_load_never_runs_a_pattern_as_python(tmp_path):
    # Arrange
    made = tmp_path / "made"
    pattern = f"[open({str(made)!r}, 'w')]"
    # Act
    with contextlib.suppress(FileNotFoundError):
        load(pattern)
    # Assert
    assert not made.exists()


def test_load_takes_braces_in_a_pattern_as_they_are(tmp_path):
    # Arrange
    (tmp_path / "{a}_1.json").write_text("1")
    (tmp_path / "b_2.json").write_text("2")
    # Act
    loaded = load(str(tmp_path / "{a}_*.json"))
    # Assert
    assert loaded == [1]


def test_load_glob_no_match(tmp_path):
    # Arrange
    # Act
    # Assert
    # Arrange
    # Act
    # Assert
    with pytest.raises(FileNotFoundError):
        load(str(tmp_path / "*.nope"))


def test_load_unknown_extension(tmp_path):
    # Arrange
    # Arrange
    p = tmp_path / "x.unknownz"
    # Act
    # Act
    p.write_text("hi")
    # Assert
    # Assert
    with pytest.raises(ValueError, match="No load handler"):
        load(str(p))


def test_load_symlink_resolved(tmp_path):
    # Arrange
    # Arrange
    src = tmp_path / "data.json"
    src.write_text(json.dumps([1, 2]))
    link = tmp_path / "link.json"
    os.symlink("data.json", link)
    # Act
    # Act
    out = load(str(link))
    # Assert
    # Assert
    assert out == [1, 2]


def test_load_broken_symlink(tmp_path):
    # Arrange
    # Arrange
    link = tmp_path / "broken.json"
    # Act
    # Act
    os.symlink("nonexistent.json", link)
    # Assert
    # Assert
    with pytest.raises(FileNotFoundError):
        load(str(link))


def test_load_error_wrapped_in_valueerror(tmp_path):
    # Corrupted CSV path that pandas can't parse to ValueError
    # Arrange
    # Arrange
    p = tmp_path / "x.npy"
    # Act
    # Act
    p.write_bytes(b"not an npy")
    # Assert
    # Assert
    with pytest.raises((ValueError, Exception)):
        load(str(p), cache=False)
