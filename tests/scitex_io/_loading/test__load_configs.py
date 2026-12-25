#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Tests for scitex_io._loading._load_configs.

`load_configs` normalises every filename stem + every nested string key
to UPPER_CASE on load, and the returned ``DotDict`` is case-insensitive
on string-key lookup. The tests below exercise:

  * Filename → UPPER stem
  * Nested key → UPPER attribute
  * Case-insensitive lookup of UPPER-stored nested string-mapping keys
  * Case-collision fail-loud (ValueError naming file + path + both keys)
  * DEBUG_*/debug_* promotion when IS_DEBUG is set
  * Each of the three IS_DEBUG triggers (kwarg, ``CI=True``, IS_DEBUG.yaml)
  * Empty / missing / error paths

No mocks: every test writes real YAML files into a tmp dir and points
``load_configs`` at it via the ``config_dir`` argument, exercising the
real ``glob`` + ``load`` collaborators.
"""

import os
import warnings

import pytest
import yaml

from scitex_io import load_configs
from scitex_io._loading._load_configs import ConfigLoadError
from scitex_io._utils import DotDict


def _write_configs(config_dir, files):
    """Write ``{stem: mapping}`` to ``<config_dir>/<stem>.yaml`` files.

    Real on-disk YAML so the test exercises the production ``glob`` +
    ``load`` path rather than a mocked stand-in.
    """
    os.makedirs(config_dir, exist_ok=True)
    for stem, mapping in files.items():
        with open(os.path.join(config_dir, f"{stem}.yaml"), "w") as f:
            yaml.dump(mapping, f, default_flow_style=False, sort_keys=False)


@pytest.fixture
def config_dir(tmp_path):
    """Return a fresh ``<tmp>/config`` directory path (not yet created)."""
    return os.path.join(str(tmp_path), "config")


@pytest.fixture
def ci_env_true():
    """Set ``CI=True`` for the test, restoring the prior value after."""
    saved = os.environ.get("CI")
    os.environ["CI"] = "True"
    try:
        yield
    finally:
        if saved is None:
            os.environ.pop("CI", None)
        else:
            os.environ["CI"] = saved


@pytest.fixture
def ci_env_unset():
    """Ensure ``CI`` is unset for the test, restoring the prior value."""
    saved = os.environ.get("CI")
    os.environ.pop("CI", None)
    try:
        yield
    finally:
        if saved is not None:
            os.environ["CI"] = saved


class TestLoadConfigsBasic:
    """Top-level shape: filename → UPPER stem; keys → UPPER attribute."""

    def test_returns_dotdict_instance(self, config_dir, ci_env_unset):
        # Arrange
        _write_configs(config_dir, {"config1": {"param1": "value1"}})
        # Act
        result = load_configs(IS_DEBUG=False, config_dir=config_dir)
        # Assert
        assert isinstance(result, DotDict)

    def test_filename_stem_becomes_upper_top_level_key(self, config_dir, ci_env_unset):
        # Arrange
        _write_configs(config_dir, {"config1": {"param1": "value1"}})
        # Act
        result = load_configs(IS_DEBUG=False, config_dir=config_dir)
        # Assert
        assert result.CONFIG1.PARAM1 == "value1"

    def test_integer_value_preserved(self, config_dir, ci_env_unset):
        # Arrange
        _write_configs(config_dir, {"config1": {"param2": 123}})
        # Act
        result = load_configs(IS_DEBUG=False, config_dir=config_dir)
        # Assert
        assert result.CONFIG1.PARAM2 == 123

    def test_already_upper_keys_preserved(self, config_dir, ci_env_unset):
        # Arrange
        _write_configs(config_dir, {"MODEL": {"HIDDEN_DIM": 256, "DROPOUT": 0.3}})
        # Act
        result = load_configs(IS_DEBUG=False, config_dir=config_dir)
        # Assert
        assert result.MODEL.HIDDEN_DIM == 256

    def test_merges_multiple_files(self, config_dir, ci_env_unset):
        # Arrange
        _write_configs(
            config_dir,
            {"a": {"param1": "value1"}, "b": {"param2": "value2"}},
        )
        # Act
        result = load_configs(IS_DEBUG=False, config_dir=config_dir)
        # Assert
        assert result.A.PARAM1 == "value1" and result.B.PARAM2 == "value2"


class TestUpperNormalisation:
    """The UPPER_CASE walker + case-insensitive lookup."""

    def test_lowercase_top_key_becomes_upper(self, config_dir, ci_env_unset):
        # Arrange
        _write_configs(config_dir, {"preprocess": {"sample_rate": 1_000}})
        # Act
        result = load_configs(IS_DEBUG=False, config_dir=config_dir)
        # Assert
        assert result.PREPROCESS.SAMPLE_RATE == 1_000

    def test_nested_lowercase_key_becomes_upper(self, config_dir, ci_env_unset):
        # Arrange
        _write_configs(
            config_dir, {"preprocess": {"nested": {"field_a": "a", "field_b": 42}}}
        )
        # Act
        result = load_configs(IS_DEBUG=False, config_dir=config_dir)
        # Assert
        assert result.PREPROCESS.NESTED.FIELD_A == "a"


class TestCaseInsensitiveLookup:
    """The Issue #32 fix: lowercase lookup of UPPER-stored string keys."""

    def test_keys_returns_upper_canonical_form(self, config_dir, ci_env_unset):
        # Arrange
        _write_configs(
            config_dir,
            {"SEIZURE": {"STR2COLOR": {"seizure": "red", "unknown": "gray"}}},
        )
        # Act
        result = load_configs(IS_DEBUG=False, config_dir=config_dir)
        # Assert
        assert set(result.SEIZURE.STR2COLOR.keys()) == {"SEIZURE", "UNKNOWN"}

    def test_lowercase_getitem_resolves_upper_stored_key(
        self, config_dir, ci_env_unset
    ):
        # Arrange
        _write_configs(config_dir, {"SEIZURE": {"STR2COLOR": {"seizure": "red"}}})
        # Act
        result = load_configs(IS_DEBUG=False, config_dir=config_dir)
        # Assert
        assert result.SEIZURE.STR2COLOR["seizure"] == "red"

    def test_upper_getitem_resolves_upper_stored_key(self, config_dir, ci_env_unset):
        # Arrange
        _write_configs(config_dir, {"SEIZURE": {"STR2COLOR": {"seizure": "red"}}})
        # Act
        result = load_configs(IS_DEBUG=False, config_dir=config_dir)
        # Assert
        assert result.SEIZURE.STR2COLOR["SEIZURE"] == "red"

    def test_lowercase_contains_matches_upper_stored_key(
        self, config_dir, ci_env_unset
    ):
        # Arrange
        _write_configs(config_dir, {"SEIZURE": {"STR2COLOR": {"seizure": "red"}}})
        # Act
        result = load_configs(IS_DEBUG=False, config_dir=config_dir)
        # Assert
        assert "seizure" in result.SEIZURE.STR2COLOR


class TestCaseCollisionFailLoud:
    """A case collision is a user config error — fail loud at load time."""

    def test_filename_collision_raises_valueerror(self, config_dir, ci_env_unset):
        # Arrange — two stems folding to the same UPPER top-level key.
        _write_configs(
            config_dir, {"MODEL": {"HIDDEN_DIM": 256}, "model": {"OTHER": 1}}
        )
        # Act
        ctx = pytest.raises(ValueError)
        # Assert
        with ctx:
            load_configs(IS_DEBUG=False, config_dir=config_dir)

    def test_filename_collision_message_names_config_directory(
        self, config_dir, ci_env_unset
    ):
        # Arrange
        _write_configs(
            config_dir, {"MODEL": {"HIDDEN_DIM": 256}, "model": {"OTHER": 1}}
        )
        # Act
        ctx = pytest.raises(ValueError, match=r"config directory")
        # Assert
        with ctx:
            load_configs(IS_DEBUG=False, config_dir=config_dir)

    def test_filename_collision_message_names_both_stems(
        self, config_dir, ci_env_unset
    ):
        # Arrange
        _write_configs(
            config_dir, {"MODEL": {"HIDDEN_DIM": 256}, "model": {"OTHER": 1}}
        )
        # Act — both offending stems must appear (order-agnostic).
        ctx = pytest.raises(ValueError, match=r"'MODEL'.*'model'|'model'.*'MODEL'")
        # Assert
        with ctx:
            load_configs(IS_DEBUG=False, config_dir=config_dir)

    def test_nested_key_collision_raises_valueerror(self, config_dir, ci_env_unset):
        # Arrange — two keys inside one mapping fold to the same UPPER.
        _write_configs(config_dir, {"m": {"HIDDEN_DIM": 256, "hidden_dim": 999}})
        # Act
        ctx = pytest.raises(ValueError)
        # Assert
        with ctx:
            load_configs(IS_DEBUG=False, config_dir=config_dir)

    def test_nested_key_collision_message_names_source_file(
        self, config_dir, ci_env_unset
    ):
        # Arrange
        _write_configs(config_dir, {"m": {"HIDDEN_DIM": 256, "hidden_dim": 999}})
        # Act
        ctx = pytest.raises(ValueError, match=r"file 'm'")
        # Assert
        with ctx:
            load_configs(IS_DEBUG=False, config_dir=config_dir)

    def test_nested_key_collision_message_names_mapping_path(
        self, config_dir, ci_env_unset
    ):
        # Arrange
        _write_configs(config_dir, {"m": {"HIDDEN_DIM": 256, "hidden_dim": 999}})
        # Act
        ctx = pytest.raises(ValueError, match=r"CONFIG\.M")
        # Assert
        with ctx:
            load_configs(IS_DEBUG=False, config_dir=config_dir)

    def test_nested_key_collision_message_names_both_keys(
        self, config_dir, ci_env_unset
    ):
        # Arrange
        _write_configs(config_dir, {"m": {"HIDDEN_DIM": 256, "hidden_dim": 999}})
        # Act — both literal keys must appear (order-agnostic).
        ctx = pytest.raises(
            ValueError,
            match=r"'HIDDEN_DIM'.*'hidden_dim'|'hidden_dim'.*'HIDDEN_DIM'",
        )
        # Assert
        with ctx:
            load_configs(IS_DEBUG=False, config_dir=config_dir)

    def test_deep_string_mapping_collision_message_names_full_path(
        self, config_dir, ci_env_unset
    ):
        # Arrange — the neurovista reproduction: a deeply nested string
        # mapping (STR2COLOR) with two keys folding to one UPPER.
        _write_configs(
            config_dir,
            {"SEIZURE": {"STR2COLOR": {"seizure": "red", "SEIZURE": "blue"}}},
        )
        # Act
        ctx = pytest.raises(ValueError, match=r"CONFIG\.SEIZURE\.STR2COLOR")
        # Assert
        with ctx:
            load_configs(IS_DEBUG=False, config_dir=config_dir)


class TestNonStringKeysUntouched:
    """Non-string keys are matched exactly, never case-folded."""

    def test_integer_key_resolves_exactly(self):
        # Arrange — DotDict directly: int keys must stay exact.
        d = DotDict({1: "one", 2: "two"})
        # Act
        value = d[1]
        # Assert
        assert value == "one"

    def test_integer_key_membership_exact(self):
        # Arrange
        d = DotDict({42: "answer"})
        # Act
        present = 42 in d
        # Assert
        assert present is True

    def test_no_collision_between_int_and_string_keys(self):
        # Arrange — an int key and a string key never collide.
        d = DotDict({1: "int-one", "ONE": "str-one"})
        # Act
        # Assert
        assert d[1] == "int-one"


class TestDotDictDirectLookup:
    """DotDict case-insensitive lookup, exercised without load_configs."""

    def test_lowercase_getitem_on_upper_storage(self):
        # Arrange
        d = DotDict({"SEIZURE": "red"})
        # Act
        value = d["seizure"]
        # Assert
        assert value == "red"

    def test_upper_getitem_on_lower_storage(self):
        # Arrange — DotDict itself does not force UPPER storage.
        d = DotDict({"seizure": "red"})
        # Act
        value = d["SEIZURE"]
        # Assert
        assert value == "red"

    def test_lowercase_attribute_access_on_upper_storage(self):
        # Arrange
        d = DotDict({"SEIZURE": "red"})
        # Act
        value = d.seizure
        # Assert
        assert value == "red"

    def test_upper_attribute_access_on_lower_storage(self):
        # Arrange
        d = DotDict({"seizure": "red"})
        # Act
        value = d.SEIZURE
        # Assert
        assert value == "red"

    def test_lowercase_contains_on_upper_storage(self):
        # Arrange
        d = DotDict({"SEIZURE": "red"})
        # Act
        present = "seizure" in d
        # Assert
        assert present is True

    def test_upper_contains_on_lower_storage(self):
        # Arrange
        d = DotDict({"seizure": "red"})
        # Act
        present = "SEIZURE" in d
        # Assert
        assert present is True

    def test_get_lowercase_resolves_upper_storage(self):
        # Arrange
        d = DotDict({"SEIZURE": "red"})
        # Act
        value = d.get("seizure")
        # Assert
        assert value == "red"

    def test_get_missing_returns_default(self):
        # Arrange
        d = DotDict({"SEIZURE": "red"})
        # Act
        value = d.get("absent", "fallback")
        # Assert
        assert value == "fallback"

    def test_keys_return_stored_form_not_folded(self):
        # Arrange
        d = DotDict({"SEIZURE": "red", "unknown": "gray"})
        # Act
        stored = set(d.keys())
        # Assert
        assert stored == {"SEIZURE", "unknown"}

    def test_missing_string_key_raises_keyerror_with_original(self):
        # Arrange
        d = DotDict({"SEIZURE": "red"})
        # Act
        ctx = pytest.raises(KeyError)
        # Assert
        with ctx:
            d["absent"]

    def test_nested_dotdict_lookup_is_case_insensitive(self):
        # Arrange — recursion: nested dicts wrap into DotDict.
        d = DotDict({"OUTER": {"inner_key": "v"}})
        # Act
        value = d["outer"]["INNER_KEY"]
        # Assert
        assert value == "v"


class TestDebugPromotion:
    """DEBUG_<KEY> overrides <KEY> when IS_DEBUG is on."""

    def test_debug_replaces_normal_value(self, config_dir, ci_env_unset):
        # Arrange
        _write_configs(
            config_dir,
            {"config1": {"param1": "normal_value", "DEBUG_param1": "debug_value"}},
        )
        # Act
        result = load_configs(IS_DEBUG=True, config_dir=config_dir)
        # Assert
        assert result.CONFIG1.PARAM1 == "debug_value"

    def test_lowercase_debug_prefix_promotes(self, config_dir, ci_env_unset):
        # Arrange
        _write_configs(config_dir, {"config1": {"debug_param2": "another_debug_value"}})
        # Act
        result = load_configs(IS_DEBUG=True, config_dir=config_dir)
        # Assert
        assert result.CONFIG1.PARAM2 == "another_debug_value"

    def test_debug_promotion_in_nested_dict(self, config_dir, ci_env_unset):
        # Arrange
        _write_configs(
            config_dir,
            {"config1": {"top_level": {"DEBUG_special_key": "debug_special_value"}}},
        )
        # Act
        result = load_configs(IS_DEBUG=True, config_dir=config_dir)
        # Assert
        assert result.CONFIG1.TOP_LEVEL.SPECIAL_KEY == "debug_special_value"

    def test_ci_env_triggers_debug(self, config_dir, ci_env_true):
        # Arrange
        _write_configs(
            config_dir, {"config1": {"param": "normal", "DEBUG_param": "debug"}}
        )
        # Act
        result = load_configs(IS_DEBUG=None, config_dir=config_dir)
        # Assert
        assert result.CONFIG1.PARAM == "debug"

    def test_is_debug_yaml_triggers_debug(self, config_dir, ci_env_unset):
        # Arrange
        _write_configs(
            config_dir,
            {
                "IS_DEBUG": {"IS_DEBUG": True},
                "config1": {"param": "normal", "DEBUG_param": "debug"},
            },
        )
        # Act
        result = load_configs(IS_DEBUG=None, config_dir=config_dir)
        # Assert
        assert result.CONFIG1.PARAM == "debug"

    def test_show_prints_debug_substitution(self, config_dir, ci_env_unset, capsys):
        # Arrange
        _write_configs(config_dir, {"config1": {"DEBUG_param": "debug_value"}})
        # Act
        load_configs(IS_DEBUG=True, show=True, config_dir=config_dir)
        # Assert
        assert "DEBUG_param -> param" in capsys.readouterr().out

    def test_debug_mode_preserves_int_key_in_nested_mapping(
        self, config_dir, ci_env_unset
    ):
        """Regression: nested mappings with int keys must not crash the
        debug-promotion pass.

        ``apply_debug_values`` iterates ``config.items()`` and calls
        ``key.startswith(...)`` on each key. YAML lets a mapping carry
        non-string keys (a literal ``-1:`` or ``1:`` becomes an int);
        the prior implementation would raise
        ``AttributeError: 'int' object has no attribute 'startswith'``
        as soon as the recursion reached such a mapping with
        ``IS_DEBUG=True``. The outer ``try`` in ``load_configs`` swallows
        that as ``Error loading configs: ...`` and returns an empty
        ``DotDict``, surfacing in user code as a baffling
        ``'DotDict' object has no attribute 'X'`` (where ``X`` is the
        filename stem the user expected).

        With the guard in place we keep every key — including the int
        ones — and the surrounding ``DEBUG_<KEY>`` promotion still works
        on sibling string keys. This test asserts the int-keyed entry
        survives the load; the sibling debug-promotion behaviour is
        covered separately by
        ``test_debug_mode_still_promotes_sibling_string_key_alongside_int_keys``.
        """
        # Arrange
        _write_configs(
            config_dir,
            {
                "seizure": {
                    "INT2STR": {-1: "interictal", 1: "seizure", 2: "sle"},
                    "param": "normal_value",
                    "DEBUG_param": "debug_value",
                },
            },
        )
        # Act
        result = load_configs(IS_DEBUG=True, config_dir=config_dir)
        # Assert — the int key survived the load.
        assert result.SEIZURE.INT2STR[1] == "seizure"

    def test_debug_mode_still_promotes_sibling_string_key_alongside_int_keys(
        self, config_dir, ci_env_unset
    ):
        """The int-key guard must not regress the ``DEBUG_<KEY>``
        promotion on sibling string keys.

        Companion to
        ``test_debug_mode_preserves_int_key_in_nested_mapping``: when an
        int-keyed nested mapping and a string ``DEBUG_<KEY>`` live under
        the same parent, the int key is left alone *and* the debug
        promotion still fires.
        """
        # Arrange
        _write_configs(
            config_dir,
            {
                "seizure": {
                    "INT2STR": {-1: "interictal", 1: "seizure", 2: "sle"},
                    "param": "normal_value",
                    "DEBUG_param": "debug_value",
                },
            },
        )
        # Act
        result = load_configs(IS_DEBUG=True, config_dir=config_dir)
        # Assert — the sibling DEBUG_param promoted PARAM as expected.
        assert result.SEIZURE.PARAM == "debug_value"


class TestEdgeCases:
    def test_empty_file_returns_empty_dotdict(self, config_dir, ci_env_unset):
        # Arrange — an empty YAML file loads as None and is skipped.
        os.makedirs(config_dir, exist_ok=True)
        with open(os.path.join(config_dir, "empty.yaml"), "w") as f:
            f.write("")
        # Act
        result = load_configs(config_dir=config_dir)
        # Assert
        assert isinstance(result, DotDict) and len(result) == 0


class TestFailLoudOnLoadErrors:
    """``load_configs`` raises :class:`ConfigLoadError` instead of
    silently returning an empty ``DotDict`` when a YAML fails to load
    or process.

    The historical swallow turned every config bug — a malformed YAML,
    an int-keyed mapping crashing ``apply_debug_values``, a missing
    required file — into an empty ``DotDict({})``. Downstream code
    accessing ``CONFIG.PAC`` (or any expected stem) then crashed with
    a cryptic ``'DotDict' object has no attribute 'PAC'`` three frames
    away from the actual root error, which was only printed to stderr
    (often invisible in CI logs or pytest captures). These tests pin
    the fail-loud contract.
    """

    def test_malformed_yaml_raises_config_load_error(self, config_dir, ci_env_unset):
        # Arrange — invalid YAML used to be swallowed and return empty.
        os.makedirs(config_dir, exist_ok=True)
        broken_path = os.path.join(config_dir, "broken.yaml")
        with open(broken_path, "w") as f:
            f.write("key: [unclosed\n")
        # Act
        ctx = pytest.raises(ConfigLoadError)
        # Assert
        with ctx:
            load_configs(config_dir=config_dir)

    def test_malformed_yaml_error_names_offending_file(self, config_dir, ci_env_unset):
        # Arrange
        os.makedirs(config_dir, exist_ok=True)
        broken_path = os.path.join(config_dir, "broken.yaml")
        with open(broken_path, "w") as f:
            f.write("key: [unclosed\n")
        # Act — error message must name the path that failed so the
        # user knows WHICH file is bad without grepping stderr.
        ctx = pytest.raises(ConfigLoadError, match=r"broken\.yaml")
        # Assert
        with ctx:
            load_configs(config_dir=config_dir)

    def test_malformed_yaml_error_chains_original_exception(
        self, config_dir, ci_env_unset
    ):
        # Arrange
        os.makedirs(config_dir, exist_ok=True)
        broken_path = os.path.join(config_dir, "broken.yaml")
        with open(broken_path, "w") as f:
            f.write("key: [unclosed\n")
        # Act — capture the chained __cause__ from the raised
        # ``ConfigLoadError`` so we can pin that the original
        # exception is preserved in the traceback (rather than
        # discarded by ``from None`` or by a re-raise that drops the
        # cause). A single assertion satisfies STX-TQ007.
        cause = None
        try:
            load_configs(config_dir=config_dir)
        except ConfigLoadError as e:
            cause = e.__cause__
        # Assert
        assert cause is not None

    def test_no_swallow_returns_empty_dotdict_for_malformed_yaml(
        self, config_dir, ci_env_unset
    ):
        """Pin: the prior behaviour (return empty DotDict instead of
        raise) is gone. If a future regression restores the swallow,
        this test will catch it because ``ConfigLoadError`` will no
        longer be raised."""
        # Arrange
        os.makedirs(config_dir, exist_ok=True)
        with open(os.path.join(config_dir, "broken.yaml"), "w") as f:
            f.write("key: [unclosed\n")
        # Act — assert that we DID raise (no silent empty result).
        raised = False
        try:
            load_configs(config_dir=config_dir)
        except ConfigLoadError:
            raised = True
        # Assert
        assert raised, (
            "load_configs must fail loud on malformed YAML, not swallow "
            "and return DotDict({})."
        )


class TestConfigDirArgumentForms:
    """``config_dir`` accepts both ``str`` and ``pathlib.Path``."""

    def test_pathlib_path_config_dir_loads_same_as_str(self, tmp_path, ci_env_unset):
        # Arrange — pass a real ``Path`` (exercises the isinstance(Path)
        # → str(config_dir) normalisation branch).
        from pathlib import Path

        config_dir = Path(tmp_path) / "config"
        _write_configs(str(config_dir), {"config1": {"param1": "value1"}})
        # Act
        result = load_configs(IS_DEBUG=False, config_dir=config_dir)
        # Assert
        assert result.CONFIG1.PARAM1 == "value1"

    def test_default_config_dir_is_dot_config(self, tmp_path, ci_env_unset):
        # Arrange — with config_dir omitted it defaults to ``./config``;
        # run from a tmp cwd that has an empty ``config/`` so the default
        # resolves to a real (empty) dir and returns an empty DotDict.
        import os

        os.makedirs(os.path.join(str(tmp_path), "config"), exist_ok=True)
        old_cwd = os.getcwd()
        os.chdir(str(tmp_path))
        try:
            # Act
            result = load_configs(IS_DEBUG=False)
        finally:
            os.chdir(old_cwd)
        # Assert
        assert isinstance(result, DotDict)


class TestCategoriesSubdir:
    """YAML under ``<config_dir>/categories/`` is merged alongside the top."""

    def test_categories_yaml_is_loaded(self, config_dir, ci_env_unset):
        # Arrange — write one top-level file and one under categories/.
        import os

        _write_configs(config_dir, {"top": {"param": "top_value"}})
        cats = os.path.join(config_dir, "categories")
        _write_configs(cats, {"colors": {"primary": "blue"}})
        # Act
        result = load_configs(IS_DEBUG=False, config_dir=config_dir)
        # Assert — the categories file landed under its UPPER stem.
        assert result.COLORS.PRIMARY == "blue"

    def test_categories_and_top_level_merge_together(self, config_dir, ci_env_unset):
        # Arrange
        import os

        _write_configs(config_dir, {"top": {"param": "top_value"}})
        cats = os.path.join(config_dir, "categories")
        _write_configs(cats, {"colors": {"primary": "blue"}})
        # Act
        result = load_configs(IS_DEBUG=False, config_dir=config_dir)
        # Assert — both the top-level and categories stems are present.
        assert result.TOP.PARAM == "top_value"

    def test_malformed_categories_yaml_fails_loud(self, config_dir, ci_env_unset):
        # Arrange — a broken YAML under categories/ must surface as
        # ConfigLoadError naming the file, not a swallowed empty DotDict.
        import os

        os.makedirs(os.path.join(config_dir, "categories"), exist_ok=True)
        broken = os.path.join(config_dir, "categories", "bad.yaml")
        with open(broken, "w") as f:
            f.write("key: [unclosed\n")
        # Act
        ctx = pytest.raises(ConfigLoadError, match=r"bad\.yaml")
        # Assert
        with ctx:
            load_configs(config_dir=config_dir)


class TestIsDebugYamlFailLoud:
    """A broken ``IS_DEBUG.yaml`` fails loud while READING the debug flag.

    The IS_DEBUG flag is read before any other config (it gates debug
    promotion). A malformed ``IS_DEBUG.yaml`` used to poison every
    downstream load via the swallowed outer ``try``; now it raises
    ``ConfigLoadError`` naming that file, with the original YAML error
    chained as ``__cause__``.
    """

    def test_malformed_is_debug_yaml_raises_config_load_error(
        self, config_dir, ci_env_unset
    ):
        # Arrange — IS_DEBUG.yaml itself is invalid YAML. IS_DEBUG kwarg
        # left None so the file is actually consulted.
        import os

        os.makedirs(config_dir, exist_ok=True)
        with open(os.path.join(config_dir, "IS_DEBUG.yaml"), "w") as f:
            f.write("IS_DEBUG: [unclosed\n")
        # Act
        ctx = pytest.raises(ConfigLoadError)
        # Assert
        with ctx:
            load_configs(IS_DEBUG=None, config_dir=config_dir)

    def test_malformed_is_debug_yaml_error_names_is_debug_file(
        self, config_dir, ci_env_unset
    ):
        # Arrange
        import os

        os.makedirs(config_dir, exist_ok=True)
        with open(os.path.join(config_dir, "IS_DEBUG.yaml"), "w") as f:
            f.write("IS_DEBUG: [unclosed\n")
        # Act — the message must point at IS_DEBUG.yaml specifically.
        ctx = pytest.raises(ConfigLoadError, match=r"IS_DEBUG\.yaml")
        # Assert
        with ctx:
            load_configs(IS_DEBUG=None, config_dir=config_dir)

    def test_malformed_is_debug_yaml_chains_original_cause(
        self, config_dir, ci_env_unset
    ):
        # Arrange
        import os

        os.makedirs(config_dir, exist_ok=True)
        with open(os.path.join(config_dir, "IS_DEBUG.yaml"), "w") as f:
            f.write("IS_DEBUG: [unclosed\n")
        # Act — capture the chained cause so the original YAMLError stays
        # visible in the traceback.
        cause = None
        try:
            load_configs(IS_DEBUG=None, config_dir=config_dir)
        except ConfigLoadError as e:
            cause = e.__cause__
        # Assert
        assert cause is not None


class TestRealFilesystemRoundTrip:
    """End-to-end with real YAML files written to a tmp config dir."""

    @pytest.fixture
    def populated_config_dir(self, config_dir):
        _write_configs(
            config_dir,
            {
                "config1": {
                    "param1": "value1",
                    "param2": 123,
                    "nested": {"key1": "val1", "DEBUG_key2": "debug_val2"},
                },
                "config2": {
                    "param3": "value3",
                    "DEBUG_param4": "debug_value4",
                    "debug_param5": "debug_value5",
                },
                "IS_DEBUG": {"IS_DEBUG": False},
            },
        )
        return config_dir

    def test_production_mode_loads_normal_value(
        self, populated_config_dir, ci_env_unset
    ):
        # Arrange
        # Act
        result = load_configs(IS_DEBUG=False, config_dir=populated_config_dir)
        # Assert
        assert result.CONFIG1.PARAM1 == "value1"

    def test_production_mode_skips_debug_promotion(
        self, populated_config_dir, ci_env_unset
    ):
        # Arrange
        # Act
        result = load_configs(IS_DEBUG=False, config_dir=populated_config_dir)
        # Assert
        assert "PARAM4" not in result.CONFIG2

    def test_debug_mode_promotes_top_level(self, populated_config_dir, ci_env_unset):
        # Arrange
        # Act
        result = load_configs(IS_DEBUG=True, config_dir=populated_config_dir)
        # Assert
        assert result.CONFIG2.PARAM4 == "debug_value4"

    def test_debug_mode_promotes_nested(self, populated_config_dir, ci_env_unset):
        # Arrange
        # Act
        result = load_configs(IS_DEBUG=True, config_dir=populated_config_dir)
        # Assert
        assert result.CONFIG1.NESTED.KEY2 == "debug_val2"


def test_small_number_in_a_config_is_a_number(tmp_path):
    # Arrange
    (tmp_path / "MODEL.yaml").write_text("LR: 1e-05\n")
    # Act
    config = load_configs(IS_DEBUG=False, config_dir=tmp_path)
    # Assert
    assert config.MODEL.LR == 1e-05


@pytest.mark.parametrize("word", ["no", "yes"])
def test_is_debug_as_a_word_raises(tmp_path, word):
    # Arrange
    (tmp_path / "IS_DEBUG.yaml").write_text(f"IS_DEBUG: {word}\n")
    # Act
    # Assert
    with pytest.raises(ConfigLoadError, match="true or false"):
        load_configs(config_dir=tmp_path)


@pytest.mark.parametrize(
    "text",
    [
        "DEBUG_NET:\n  epochs: 1\nNET:\n  epochs: 500\n",
        "NET:\n  epochs: 500\nDEBUG_NET:\n  epochs: 1\n",
        "NET:\n  DEBUG_epochs: 1\n  epochs: 500\n",
        "DEBUG_NET:\n  DEBUG_epochs: 1\n  epochs: 5\nNET:\n  epochs: 500\n",
    ],
    ids=["debug first", "debug last", "inside", "both"],
)
def test_debug_values_do_not_depend_on_the_order(tmp_path, text):
    # Arrange
    (tmp_path / "M.yaml").write_text(text)
    # Act
    config = load_configs(IS_DEBUG=True, config_dir=tmp_path)
    # Assert
    assert config.M.NET.EPOCHS == 1


if __name__ == "__main__":
    pytest.main([os.path.abspath(__file__)])


@pytest.mark.parametrize("level, disabled", [("CRITICAL", False), ("INFO", True)])
def test_requested_display_survives_logging_threshold_and_disabled_logger(config_dir, ci_env_unset, capsys, level, disabled):
    # Arrange: actual module logger; neither global configuration nor INFO masking.
    import importlib

    module = importlib.import_module('scitex_io._loading._load_configs')
    previous = (module.log.level, module.log.disabled)
    _write_configs(config_dir, {"config1": {"DEBUG_param": "debug_value"}})
    capsys.readouterr()
    try:
        module.log.setLevel(level)
        module.log.disabled = disabled
        # Act
        load_configs(IS_DEBUG=True, show=True, config_dir=config_dir)
        actual = capsys.readouterr().out
    finally:
        module.log.setLevel(previous[0])
        module.log.disabled = previous[1]
    # Assert: exact requested stdout payload and newline, independent of logger.
    assert actual == "DEBUG_param -> param\n"


def _config_of(config_dir, text):
    """A config directory with one file, written as a person writes it."""
    os.makedirs(config_dir)
    with open(os.path.join(config_dir, "run.yaml"), "w") as f:
        f.write(text)
    return config_dir


@pytest.mark.parametrize("word", ["no", "NO", "off", "Off", "yes", "on"])
def test_unquoted_word_for_a_flag_is_refused(config_dir, word):
    # Arrange
    _config_of(config_dir, f"N: 3\nPLOT:\n  SAVE: {word}  # a comment\n")
    # Act
    load = load_configs
    # Assert
    with pytest.raises(ConfigLoadError, match=f"line 3, key 'PLOT.SAVE': {word}\\."):
        load(config_dir=config_dir)


def test_every_refused_word_of_a_file_is_named(config_dir):
    # Arrange
    _config_of(config_dir, "A: no\nB: [{C: on}]\n")
    # Act
    load = load_configs
    # Assert
    with pytest.raises(ConfigLoadError, match=r"key 'A': no; .*key 'B\[0\]\.C': on"):
        load(config_dir=config_dir)


@pytest.mark.parametrize(
    "written, value",
    [
        ("false", False),
        ("true", True),
        ('"no"', "no"),
        ("'NO'", "NO"),
        ("no smoking", "no smoking"),
        ("null", None),
        ('["NO", "SE"]', ["NO", "SE"]),
    ],
)
def test_value_that_says_what_it_is_is_loaded(config_dir, written, value):
    # Arrange
    _config_of(config_dir, f"X: {written}\n")
    # Act
    config = load_configs(config_dir=config_dir)
    # Assert
    assert config.RUN.X == value


def test_words_in_a_list_are_still_text_with_a_warning(config_dir):
    # Arrange
    _config_of(config_dir, "COUNTRIES: [NO, SE]\n")
    # Act
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        config = load_configs(config_dir=config_dir)
    said = any("Read as text now" in str(w.message) for w in caught)
    # Assert
    assert (config.RUN.COUNTRIES, said) == (["NO", "SE"], True)

