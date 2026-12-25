"""What is saved to YAML comes back from load."""

import pandas as pd
import pytest
import yaml

import scitex_io as sio


@pytest.mark.parametrize(
    "data",
    [
        {"lr": 1e-05, "big": 1e20},
        {"country": "NO", "answer": "yes"},
        {"t": "12:30", "long": "1:30:00"},
        {"on": 1, "Off": 2},
        {"flag": True, "none": None, "text": "true"},
        ["no", ["off"]],
    ],
    ids=["numbers", "words", "times", "keys", "types", "list"],
)
def test_saved_yaml_comes_back(tmp_path, data):
    # Arrange
    path = str(tmp_path / "c.yaml")
    sio.save(data, path, verbose=False)
    # Act
    loaded = sio.load(path)
    # Assert
    assert loaded == data


def test_loading_a_saved_file_gives_no_warning(tmp_path, recwarn):
    # Arrange
    path = str(tmp_path / "c.yaml")
    sio.save({"country": "NO", "on": ["off"]}, path, verbose=False)
    # Act
    sio.load(path)
    # Assert
    assert [str(w.message) for w in recwarn if "c.yaml" in str(w.message)] == []


def test_words_are_quoted_for_yaml_1_1_readers(tmp_path):
    # Arrange
    path = tmp_path / "c.yaml"
    sio.save({"country": "NO"}, str(path), verbose=False)
    # Act
    loaded = yaml.safe_load(path.read_text())
    # Assert
    assert loaded == {"country": "NO"}


def test_two_columns_of_the_same_name_raise(tmp_path):
    # Arrange
    table = pd.DataFrame([[1, 2]], columns=["a", "a"])
    # Act
    # Assert
    with pytest.raises(ValueError, match="same name"):
        sio.save(table, str(tmp_path / "d.yaml"), verbose=False)


def test_two_rows_of_the_same_name_raise(tmp_path):
    # Arrange
    table = pd.DataFrame({"a": [1, 2]}, index=["x", "x"])
    # Act
    # Assert
    with pytest.raises(ValueError, match="same name"):
        sio.save(table, str(tmp_path / "d.yaml"), verbose=False)


if __name__ == "__main__":
    import os

    import pytest

    pytest.main([os.path.abspath(__file__)])

# --------------------------------------------------------------------------------
# Start of Source Code from: /home/ywatanabe/proj/scitex-code/src/scitex/io/_save_modules/_yaml.py
# --------------------------------------------------------------------------------
# #!/usr/bin/env python3
# # -*- coding: utf-8 -*-
# # Timestamp: "2025-05-16 12:26:16 (ywatanabe)"
# # File: /data/gpfs/projects/punim2354/ywatanabe/scitex_repo/src/scitex/io/_save_modules/_yaml.py
#
# from pathlib import Path
# from ruamel.yaml import YAML
#
#
# def _convert_paths_to_strings(obj):
#     """
#     Recursively convert pathlib.Path objects to strings and DotDict objects to regular dicts in a data structure.
#
#     Parameters
#     ----------
#     obj : any
#         The object to process. Can be dict, list, tuple, DotDict, Path, or any other type.
#
#     Returns
#     -------
#     any
#         Copy of the object with all Path objects converted to strings and DotDict objects converted to regular dicts.
#     """
#     if isinstance(obj, Path):
#         return str(obj)
#     elif hasattr(obj, "to_dict") and callable(getattr(obj, "to_dict")):
#         # Handle DotDict or similar objects with to_dict() method
#         dict_obj = obj.to_dict()
#         return _convert_paths_to_strings(dict_obj)
#     elif isinstance(obj, dict):
#         return {key: _convert_paths_to_strings(value) for key, value in obj.items()}
#     elif isinstance(obj, (list, tuple)):
#         converted_list = [_convert_paths_to_strings(item) for item in obj]
#         return tuple(converted_list) if isinstance(obj, tuple) else converted_list
#     else:
#         return obj
#
#
# def _save_yaml(obj, spath):
#     """
#     Save a Python object as a YAML file.
#
#     Automatically converts any pathlib.Path objects and DotDict objects within
#     the data structure before serialization, as YAML cannot directly serialize
#     these complex objects.
#
#     Parameters
#     ----------
#     obj : dict or DotDict
#         The object to serialize to YAML. Can contain pathlib.Path objects and
#         DotDict objects, which will be automatically converted to strings and
#         regular dicts respectively.
#     spath : str
#         Path where the YAML file will be saved.
#
#     Returns
#     -------
#     None
#     """
#     # Convert any Path objects to strings before YAML serialization
#     obj_with_strings = _convert_paths_to_strings(obj)
#
#     yaml = YAML()
#     yaml.preserve_quotes = True
#     yaml.indent(mapping=4, sequence=4, offset=2)
#
#     with open(spath, "w") as f:
#         yaml.dump(obj_with_strings, f)

# --------------------------------------------------------------------------------
# End of Source Code from: /home/ywatanabe/proj/scitex-code/src/scitex/io/_save_modules/_yaml.py
# --------------------------------------------------------------------------------


# === merged from test__small_handlers.py ===
#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Round-trip tests for the small save-handler modules:
  _yaml, _plotly, _text, _csv, _pickle, _joblib, _torch,
  _optuna_study_as_csv_and_pngs

Each test uses real I/O — no mocks. Deps are installed in [dev] extras.
"""


import pickle
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from scitex_io._save_modules._csv import _save_csv
from scitex_io._save_modules._joblib import _save_joblib
from scitex_io._save_modules._pickle import _save_pickle
from scitex_io._save_modules._text import _save_text
from scitex_io._save_modules._torch import _save_torch
from scitex_io._save_modules._yaml import _convert_paths_to_strings, _save_yaml

# --- _yaml.py ---------------------------------------------------------------


class TestSaveYaml:
    def test_dict_round_trip_loaded_a_1(self, tmp_path):
        # Arrange
        # Arrange
        from ruamel.yaml import YAML
        out = tmp_path / "data.yaml"
        _save_yaml({"a": 1, "b": [1, 2, 3]}, str(out))
        yaml = YAML()
        # Act
        with open(out) as f:
            loaded = yaml.load(f)
        # Act
        # Assert
        # Assert
        assert loaded["a"] == 1

    def test_dict_round_trip_list_loaded_b_1_2_3(self, tmp_path):
        # Arrange
        # Arrange
        from ruamel.yaml import YAML
        out = tmp_path / "data.yaml"
        _save_yaml({"a": 1, "b": [1, 2, 3]}, str(out))
        yaml = YAML()
        # Act
        with open(out) as f:
            loaded = yaml.load(f)
        # Act
        # Assert
        # Assert
        assert list(loaded["b"]) == [1, 2, 3]


    def test_path_objects_converted_to_strings_loaded_path_etc_hostname(self, tmp_path):
        # Arrange
        # Arrange
        from ruamel.yaml import YAML
        out = tmp_path / "data.yaml"
        _save_yaml({"path": Path("/etc/hostname")}, str(out))
        yaml = YAML()
        # Act
        with open(out) as f:
            loaded = yaml.load(f)
        # Act
        # Assert
        # Assert
        assert loaded["path"] == "/etc/hostname"

    def test_path_objects_converted_to_strings_isinstance_loaded_path_str(self, tmp_path):
        # Arrange
        # Arrange
        from ruamel.yaml import YAML
        out = tmp_path / "data.yaml"
        _save_yaml({"path": Path("/etc/hostname")}, str(out))
        yaml = YAML()
        # Act
        with open(out) as f:
            loaded = yaml.load(f)
        # Act
        # Assert
        # Assert
        assert isinstance(loaded["path"], str)


    def test_convert_paths_recursive_out_p_a(self):
        # Arrange
        # Arrange
        nested = {
            "p": Path("/a"),
            "list": [Path("/b"), {"deep": Path("/c")}],
            "tuple": (Path("/d"), 1),
            "primitive": 42,
        }
        # Act
        out = _convert_paths_to_strings(nested)
        # Act
        # Assert
        # Assert
        assert out["p"] == "/a"

    def test_convert_paths_recursive_out_list_0_b(self):
        # Arrange
        # Arrange
        nested = {
            "p": Path("/a"),
            "list": [Path("/b"), {"deep": Path("/c")}],
            "tuple": (Path("/d"), 1),
            "primitive": 42,
        }
        # Act
        out = _convert_paths_to_strings(nested)
        # Act
        # Assert
        # Assert
        assert out["list"][0] == "/b"

    def test_convert_paths_recursive_out_list_1_deep_c(self):
        # Arrange
        # Arrange
        nested = {
            "p": Path("/a"),
            "list": [Path("/b"), {"deep": Path("/c")}],
            "tuple": (Path("/d"), 1),
            "primitive": 42,
        }
        # Act
        out = _convert_paths_to_strings(nested)
        # Act
        # Assert
        # Assert
        assert out["list"][1]["deep"] == "/c"

    def test_convert_paths_recursive_isinstance_out_tuple_tuple(self):
        # Arrange
        # Arrange
        nested = {
            "p": Path("/a"),
            "list": [Path("/b"), {"deep": Path("/c")}],
            "tuple": (Path("/d"), 1),
            "primitive": 42,
        }
        # Act
        out = _convert_paths_to_strings(nested)
        # Act
        # Assert
        # Assert
        assert isinstance(out["tuple"], tuple)

    def test_convert_paths_recursive_out_tuple_0_d(self):
        # Arrange
        # Arrange
        nested = {
            "p": Path("/a"),
            "list": [Path("/b"), {"deep": Path("/c")}],
            "tuple": (Path("/d"), 1),
            "primitive": 42,
        }
        # Act
        out = _convert_paths_to_strings(nested)
        # Act
        # Assert
        # Assert
        assert out["tuple"][0] == "/d"

    def test_convert_paths_recursive_out_primitive_42(self):
        # Arrange
        # Arrange
        nested = {
            "p": Path("/a"),
            "list": [Path("/b"), {"deep": Path("/c")}],
            "tuple": (Path("/d"), 1),
            "primitive": 42,
        }
        # Act
        out = _convert_paths_to_strings(nested)
        # Act
        # Assert
        # Assert
        assert out["primitive"] == 42


    def test_convert_dotdict_to_dict_out_is_dict(self):
        # Arrange
        # Arrange
        from scitex_io._utils import DotDict
        d = DotDict({"a": 1, "p": Path("/x")})
        # Act
        out = _convert_paths_to_strings(d)
        # Act
        # Assert
        # Assert
        assert isinstance(out, dict)

    def test_convert_dotdict_to_dict_out_a_1(self):
        # Arrange
        # Arrange
        from scitex_io._utils import DotDict
        d = DotDict({"a": 1, "p": Path("/x")})
        # Act
        out = _convert_paths_to_strings(d)
        # Act
        # Assert
        # Assert
        assert out["a"] == 1

    def test_convert_dotdict_to_dict_out_p_x(self):
        # Arrange
        # Arrange
        from scitex_io._utils import DotDict
        d = DotDict({"a": 1, "p": Path("/x")})
        # Act
        out = _convert_paths_to_strings(d)
        # Act
        # Assert
        # Assert
        assert out["p"] == "/x"


    def test_via_sio_save(self, tmp_path):
        # Arrange
        # Arrange
        import scitex_io as sio

        out = tmp_path / "via_save.yaml"
        sio.save({"x": 1}, str(out), verbose=False)
        from ruamel.yaml import YAML

        yaml = YAML()
        # Act
        # Act
        with open(out) as f:
            loaded = yaml.load(f)
        # Assert
        # Assert
        assert loaded["x"] == 1


class TestNestedYamlCompatibility:
    @pytest.mark.parametrize(
        "payload",
        [
            pytest.param(
                {
                    "results": [
                        {
                            "name": "first",
                            "value": 0.0,
                            "details": {"count": 2, "missing": None},
                        },
                        {
                            "name": "second",
                            "value": -1.5,
                            "details": {"count": 3, "missing": None},
                        },
                    ]
                },
                id="mapping-sequence-of-nested-mappings",
            ),
            pytest.param(
                [
                    {"name": "first", "values": [0, 1], "enabled": True},
                    {"name": "second", "values": [2, 3], "enabled": False},
                ],
                id="root-sequence-of-mappings",
            ),
            pytest.param(
                {"groups": [{"values": [[0, 1], [2, 3]], "label": "世界"}]},
                id="nested-mapping-and-sequences",
            ),
        ],
    )
    def test_nested_mapping_sequences_round_trip_with_safe_loader(
        self, tmp_path, payload
    ):
        # Arrange
        from scitex_io._load_modules._yaml import _load_yaml

        out = tmp_path / "nested.yaml"

        # Act
        _save_yaml(payload, str(out))
        loaded = _load_yaml(str(out))

        # Assert
        assert loaded == payload

    def test_nested_mapping_sequences_preserve_path_conversion(self, tmp_path):
        # Arrange
        from scitex_io._load_modules._yaml import _load_yaml

        payload = {
            "files": [
                {"path": Path("first.txt"), "details": {"count": 0}},
                {"path": Path("second.txt"), "details": {"count": 1}},
            ]
        }
        out = tmp_path / "paths.yaml"

        # Act
        _save_yaml(payload, str(out))
        loaded = _load_yaml(str(out))

        # Assert
        assert loaded == {
            "files": [
                {"path": "first.txt", "details": {"count": 0}},
                {"path": "second.txt", "details": {"count": 1}},
            ]
        }


# --- _text.py ---------------------------------------------------------------

