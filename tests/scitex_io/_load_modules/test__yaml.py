#!/usr/bin/env python3
# Time-stamp: "2025-06-02 14:22:00 (ywatanabe)"
# File: ./scitex_repo/tests/scitex/io/_load_modules/test__yaml.py

"""Tests for YAML file loading functionality.

This module tests the _load_yaml function from scitex_io._load_modules._yaml,
which handles loading YAML files with validation and optional key lowercasing.
"""

import os
import tempfile
import warnings

import pytest

# Required for scitex.io module
pytest.importorskip("h5py")
pytest.importorskip("zarr")
import yaml


@pytest.fixture
def basic_yaml_data():
    """Write a simple yaml file under tmp_path-like NamedTemporaryFile."""
    # Arrange
    with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False) as f:
        f.write("key: value\nnumber: 42\nlist:\n  - 1\n  - 2\n  - 3\n")
        path = f.name
    try:
        yield path
    finally:
        os.unlink(path)


def test_load_yaml_basic_returns_value_for_key():
    # Arrange
    from scitex_io._load_modules._yaml import _load_yaml

    with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False) as f:
        f.write("key: value\nnumber: 42\n")
        temp_path = f.name
    try:
        # Act
        loaded_data = _load_yaml(temp_path)
        # Assert
        assert loaded_data["key"] == "value"
    finally:
        os.unlink(temp_path)


def test_load_yaml_basic_returns_int_for_number():
    # Arrange
    from scitex_io._load_modules._yaml import _load_yaml

    with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False) as f:
        f.write("key: value\nnumber: 42\n")
        temp_path = f.name
    try:
        # Act
        loaded_data = _load_yaml(temp_path)
        # Assert
        assert loaded_data["number"] == 42
    finally:
        os.unlink(temp_path)


def test_load_yaml_basic_returns_list_for_list_key():
    # Arrange
    from scitex_io._load_modules._yaml import _load_yaml

    with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False) as f:
        f.write("list:\n  - 1\n  - 2\n  - 3\n")
        temp_path = f.name
    try:
        # Act
        loaded_data = _load_yaml(temp_path)
        # Assert
        assert loaded_data["list"] == [1, 2, 3]
    finally:
        os.unlink(temp_path)


def test_load_yaml_yml_extension_returns_value_for_test_key():
    # Arrange
    from scitex_io._load_modules._yaml import _load_yaml

    with tempfile.NamedTemporaryFile(mode="w", suffix=".yml", delete=False) as f:
        f.write("test: yml_extension")
        temp_path = f.name
    try:
        # Act
        loaded_data = _load_yaml(temp_path)
        # Assert
        assert loaded_data["test"] == "yml_extension"
    finally:
        os.unlink(temp_path)


@pytest.fixture
def complex_yaml_path():
    # Arrange
    yaml_data = """
nested:
  level1:
    level2:
      value: deep
array_of_objects:
  - id: 1
    name: first
  - id: 2
    name: second
null_value: null
boolean: true
float: 3.14159
multiline: |
  This is a
  multiline string
"""
    with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False) as f:
        f.write(yaml_data)
        path = f.name
    try:
        yield path
    finally:
        os.unlink(path)


def test_load_yaml_complex_returns_deep_for_nested_path(complex_yaml_path):
    # Arrange
    from scitex_io._load_modules._yaml import _load_yaml

    # Act
    loaded_data = _load_yaml(complex_yaml_path)
    # Assert
    assert loaded_data["nested"]["level1"]["level2"]["value"] == "deep"


def test_load_yaml_complex_array_objects_have_length_two(complex_yaml_path):
    # Arrange
    from scitex_io._load_modules._yaml import _load_yaml

    # Act
    loaded_data = _load_yaml(complex_yaml_path)
    # Assert
    assert len(loaded_data["array_of_objects"]) == 2


def test_load_yaml_complex_null_value_is_none(complex_yaml_path):
    # Arrange
    from scitex_io._load_modules._yaml import _load_yaml

    # Act
    loaded_data = _load_yaml(complex_yaml_path)
    # Assert
    assert loaded_data["null_value"] is None


def test_load_yaml_complex_boolean_value_is_true(complex_yaml_path):
    # Arrange
    from scitex_io._load_modules._yaml import _load_yaml

    # Act
    loaded_data = _load_yaml(complex_yaml_path)
    # Assert
    assert loaded_data["boolean"] is True


def test_load_yaml_complex_float_value_is_close_to_pi(complex_yaml_path):
    # Arrange
    from scitex_io._load_modules._yaml import _load_yaml

    # Act
    loaded_data = _load_yaml(complex_yaml_path)
    # Assert
    assert abs(loaded_data["float"] - 3.14159) < 1e-6


def test_load_yaml_complex_multiline_contains_substring(complex_yaml_path):
    # Arrange
    from scitex_io._load_modules._yaml import _load_yaml

    # Act
    loaded_data = _load_yaml(complex_yaml_path)
    # Assert
    assert "multiline string" in loaded_data["multiline"]


@pytest.fixture
def mixed_case_yaml_path():
    # Arrange
    yaml_data = """
UpperCase: value1
MixedCase: value2
lowercase: value3
ALLCAPS: value4
"""
    with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False) as f:
        f.write(yaml_data)
        path = f.name
    try:
        yield path
    finally:
        os.unlink(path)


def test_load_yaml_without_lower_preserves_uppercase_key(mixed_case_yaml_path):
    # Arrange
    from scitex_io._load_modules._yaml import _load_yaml

    # Act
    normal_data = _load_yaml(mixed_case_yaml_path)
    # Assert
    assert "UpperCase" in normal_data


def test_load_yaml_with_lower_lowercases_uppercase_key(mixed_case_yaml_path):
    # Arrange
    from scitex_io._load_modules._yaml import _load_yaml

    # Act
    lower_data = _load_yaml(mixed_case_yaml_path, lower=True)
    # Assert
    assert "uppercase" in lower_data


def test_load_yaml_with_lower_preserves_value_for_lowered_key(mixed_case_yaml_path):
    # Arrange
    from scitex_io._load_modules._yaml import _load_yaml

    # Act
    lower_data = _load_yaml(mixed_case_yaml_path, lower=True)
    # Assert
    assert lower_data["uppercase"] == "value1"


def test_load_yaml_refuses_colliding_lowercase_keys(tmp_path):
    # Arrange
    from scitex_io import load

    path = tmp_path / "settings.yaml"
    path.write_text("Rate: 1\nrate: 2\n", encoding="utf-8")
    # Act
    error = pytest.raises(yaml.YAMLError, match=r"settings\.yaml:.*'Rate'.*'rate'")
    # Assert
    with error:
        load(path, lower=True)


def test_load_yaml_preserves_case_distinct_keys_by_default(tmp_path):
    # Arrange
    from scitex_io import load

    path = tmp_path / "settings.yaml"
    path.write_text("Rate: 1\nrate: 2\n", encoding="utf-8")
    # Act
    result = load(path)
    # Assert
    assert result == {"Rate": 1, "rate": 2}


def test_load_yaml_lower_preserves_typed_keys(tmp_path):
    # Arrange
    from scitex_io import load

    path = tmp_path / "settings.yaml"
    path.write_text(
        '42: number\n"42": text\ntrue: flag\nName: value\n', encoding="utf-8"
    )
    # Act
    result = load(path, lower=True)
    # Assert
    assert [(type(key), key, value) for key, value in result.items()] == [
        (int, 42, "number"),
        (str, "42", "text"),
        (bool, True, "flag"),
        (str, "name", "value"),
    ]


@pytest.mark.parametrize(
    ("document", "expected"),
    [
        ("", None),
        ("42\n", 42),
        ('"Name"\n', "Name"),
        ("- Name: value\n", [{"Name": "value"}]),
    ],
)
def test_load_yaml_lower_preserves_non_mapping_roots(tmp_path, document, expected):
    # Arrange
    from scitex_io import load

    path = tmp_path / "settings.yaml"
    path.write_text(document, encoding="utf-8")
    # Act
    result = load(path, lower=True)
    # Assert
    assert result == expected


def test_load_yaml_nonexistent_path_raises_filenotfounderror_for_txt():
    # Arrange
    from scitex_io._load_modules._yaml import _load_yaml

    # Act
    ctx = pytest.raises(FileNotFoundError)
    # Assert
    with ctx:
        _load_yaml("test.txt")


def test_load_yaml_nonexistent_path_raises_filenotfounderror_for_json():
    # Arrange
    from scitex_io._load_modules._yaml import _load_yaml

    # Act
    ctx = pytest.raises(FileNotFoundError)
    # Assert
    with ctx:
        _load_yaml("/path/to/file.json")


def test_load_yaml_invalid_yaml_content_raises_yamlerror():
    # Arrange
    from scitex_io._load_modules._yaml import _load_yaml

    with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False) as f:
        f.write("key: [unclosed bracket\nother: {unclosed: brace")
        temp_path = f.name
    try:
        # Act
        ctx = pytest.raises(yaml.YAMLError)
        # Assert
        with ctx:
            _load_yaml(temp_path)
    finally:
        os.unlink(temp_path)


def test_load_yaml_empty_file_returns_none():
    # Arrange
    from scitex_io._load_modules._yaml import _load_yaml

    with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False) as f:
        temp_path = f.name
    try:
        # Act
        loaded_data = _load_yaml(temp_path)
        # Assert
        assert loaded_data is None
    finally:
        os.unlink(temp_path)


def _write(tmp_path, text):
    path = tmp_path / "c.yaml"
    path.write_text(text)
    return str(path)


def test_load_yaml_reads_numbers_words_and_times_by_yaml_1_2(tmp_path):
    # Arrange
    from scitex_io._load_modules._yaml import _load_yaml

    path = _write(tmp_path, "lr: 1e-05\nt: 12:30\nn: 010\n")
    # Act
    loaded = _load_yaml(path)
    # Assert
    assert loaded == {"lr": 1e-05, "t": "12:30", "n": 10}


@pytest.mark.parametrize("word", ["yes", "No", "ON", "off"])
def test_load_yaml_unquoted_word_is_text_and_warns(tmp_path, word):
    # Arrange
    from scitex_io._load_modules._yaml import _load_yaml

    path = _write(tmp_path, f"a: 1\nmodel:\n  flag: {word}\n")
    # Act
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        loaded = _load_yaml(path)
    # Assert
    assert (loaded["model"]["flag"], [str(w.message) for w in caught]) == (
        word,
        [
            f"{path}: line 3, key 'model.flag': {word}. "
            "Read as text now; write true or false."
        ],
    )


def test_load_yaml_many_words_give_one_warning(tmp_path):
    # Arrange
    from scitex_io._load_modules._yaml import _load_yaml

    path = _write(tmp_path, "a: yes\nb: [on, 1, off]\nno: 1\n")
    # Act
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        _load_yaml(path)
    # Assert
    assert [str(w.message).partition(": ")[2] for w in caught] == [
        "line 1, key 'a': yes; line 2, key 'b[0]': on; line 2, key 'b[2]': off; "
        "line 3, key 'no': no. Read as text now; write true or false."
    ]


def test_load_yaml_quoted_words_and_comments_do_not_warn(tmp_path):
    # Arrange
    from scitex_io._load_modules._yaml import _load_yaml

    path = _write(tmp_path, "a: 'no'  # on or off\nb: yes we can\nc: |\n  no\n")
    # Act
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        _load_yaml(path)
    # Assert
    assert caught == []


def test_load_yaml_same_key_twice_raises(tmp_path):
    # Arrange
    from scitex_io._load_modules._yaml import _load_yaml

    path = _write(tmp_path, "a: 1\na: 2\n")
    # Act
    # Assert
    with pytest.raises(yaml.YAMLError):
        _load_yaml(path)


def test_load_yaml_unicode_japanese_value():
    # Arrange
    from scitex_io._load_modules._yaml import _load_yaml

    yaml_data = "japanese: こんにちは\n"
    with tempfile.NamedTemporaryFile(
        mode="w", suffix=".yaml", delete=False, encoding="utf-8"
    ) as f:
        f.write(yaml_data)
        temp_path = f.name
    try:
        # Act
        loaded_data = _load_yaml(temp_path)
        # Assert
        assert loaded_data["japanese"] == "こんにちは"
    finally:
        os.unlink(temp_path)


def test_load_yaml_unicode_emoji_value():
    # Arrange
    from scitex_io._load_modules._yaml import _load_yaml

    yaml_data = "emoji: 🎉🐍\n"
    with tempfile.NamedTemporaryFile(
        mode="w", suffix=".yaml", delete=False, encoding="utf-8"
    ) as f:
        f.write(yaml_data)
        temp_path = f.name
    try:
        # Act
        loaded_data = _load_yaml(temp_path)
        # Assert
        assert loaded_data["emoji"] == "🎉🐍"
    finally:
        os.unlink(temp_path)


def test_load_yaml_unicode_mixed_value():
    # Arrange
    from scitex_io._load_modules._yaml import _load_yaml

    yaml_data = "mixed: Hello 世界\n"
    with tempfile.NamedTemporaryFile(
        mode="w", suffix=".yaml", delete=False, encoding="utf-8"
    ) as f:
        f.write(yaml_data)
        temp_path = f.name
    try:
        # Act
        loaded_data = _load_yaml(temp_path)
        # Assert
        assert loaded_data["mixed"] == "Hello 世界"
    finally:
        os.unlink(temp_path)


def test_load_yaml_nonexistent_explicit_path_raises_filenotfounderror():
    # Arrange
    from scitex_io._load_modules._yaml import _load_yaml

    # Act
    ctx = pytest.raises(FileNotFoundError)
    # Assert
    with ctx:
        _load_yaml("/nonexistent/path/file.yaml")


if __name__ == "__main__":
    import os

    import pytest

    pytest.main([os.path.abspath(__file__)])
