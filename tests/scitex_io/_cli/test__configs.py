"""Tests for scitex_io._cli._configs: load-configs and deprecated configs."""

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest
from click.testing import CliRunner

from scitex_io._cli._configs import configs_deprecated, load_configs_cmd


@pytest.fixture
def runner():
    return CliRunner()


@pytest.fixture
def config_dir(tmp_path: Path) -> Path:
    cfg = tmp_path / "config"
    cfg.mkdir()
    (cfg / "PATH.yaml").write_text("DATA_DIR: ./data\n")
    (cfg / "PARAMS.yaml").write_text("ALPHA: 0.05\nBETA: 0.2\n")
    return cfg


@pytest.fixture
def debug_config_dir(config_dir):
    (config_dir / "IS_DEBUG.yaml").write_text("IS_DEBUG: true\n", encoding="utf-8")
    (config_dir / "MODEL.yaml").write_text(
        "SIZE: 100\nDEBUG_SIZE: 5\n", encoding="utf-8"
    )
    return config_dir


class TestLoadConfigs:
    @pytest.fixture
    def help_res(self, runner):
        return runner.invoke(load_configs_cmd, ["--help"])

    @pytest.fixture
    def pretty_res(self, runner, config_dir):
        return runner.invoke(load_configs_cmd, ["-d", str(config_dir)])

    @pytest.fixture
    def json_res(self, runner, config_dir):
        return runner.invoke(load_configs_cmd, ["-d", str(config_dir), "--json"])

    @pytest.fixture
    def json_payload(self, json_res):
        return json.loads(json_res.output)

    def test_help_flag_exits_with_zero_status(self, help_res):
        # Arrange
        # Act
        # Assert
        assert help_res.exit_code == 0

    def test_help_flag_output_has_usage_line(self, help_res):
        # Arrange
        # Act
        # Assert
        assert "Usage:" in help_res.output

    def test_help_flag_mentions_yaml_or_configuration(self, help_res):
        # Arrange
        # Act
        # Assert
        assert "YAML" in help_res.output or "configuration" in help_res.output

    def test_pretty_run_exits_with_zero_status(self, pretty_res):
        # Arrange
        # Act
        # Assert
        assert pretty_res.exit_code == 0, pretty_res.output

    def test_pretty_run_shows_config_dir_label(self, pretty_res):
        # Arrange
        # Act
        # Assert
        assert "Config dir:" in pretty_res.output

    def test_pretty_run_shows_namespaces_label(self, pretty_res):
        # Arrange
        # Act
        # Assert
        assert "Namespaces:" in pretty_res.output

    def test_pretty_run_mentions_at_least_one_known_namespace(self, pretty_res):
        # Arrange
        # Act
        # Assert
        assert "PATH" in pretty_res.output or "PARAMS" in pretty_res.output

    def test_json_run_exits_with_zero_status(self, json_res):
        # Arrange
        # Act
        # Assert
        assert json_res.exit_code == 0, json_res.output

    def test_json_payload_is_dict_type(self, json_payload):
        # Arrange
        # Act
        # Assert
        assert isinstance(json_payload, dict)

    def test_json_payload_has_at_least_one_known_namespace(self, json_payload):
        # Arrange
        # Act
        # Assert
        assert "PATH" in json_payload or "PARAMS" in json_payload

    def test_verbose_debug_run_exits_with_zero_status(self, runner, config_dir):
        # Arrange
        # Act
        res = runner.invoke(load_configs_cmd, ["-d", str(config_dir), "--debug", "-v"])
        # Assert
        assert res.exit_code == 0, res.output

    def test_no_debug_flag_run_exits_with_zero_status(self, runner, config_dir):
        # Arrange
        # Act
        res = runner.invoke(load_configs_cmd, ["-d", str(config_dir), "--no-debug"])
        # Assert
        assert res.exit_code == 0, res.output

    @pytest.mark.parametrize("ci", ["False", "True"])
    def test_no_debug_keeps_production_value(self, runner, debug_config_dir, ci):
        # Arrange
        args = ["-d", str(debug_config_dir), "--no-debug", "--json"]
        # Act
        res = runner.invoke(load_configs_cmd, args, env={"CI": ci})
        # Assert
        assert json.loads(res.output)["MODEL"]["SIZE"] == 100

    @pytest.fixture
    def verbose_debug_json(self, debug_config_dir):
        command = [sys.executable, "-B", "-m", "scitex_io", "load-configs"]
        command.extend(["-d", str(debug_config_dir), "--debug", "--json", "--verbose"])
        return subprocess.run(
            command, capture_output=True, text=True, check=True, timeout=20
        )

    def test_verbose_debug_stdout_contains_only_json(self, verbose_debug_json):
        # Arrange
        stdout = verbose_debug_json.stdout
        # Act
        payload = json.loads(stdout)
        # Assert
        assert payload["MODEL"]["SIZE"] == 5

    def test_verbose_debug_reports_promotions_on_stderr(self, verbose_debug_json):
        # Arrange
        # Act
        # Assert
        assert "DEBUG_SIZE -> SIZE" in verbose_debug_json.stderr

    def test_missing_dir_does_not_crash(self, runner, tmp_path):
        # Arrange
        missing = tmp_path / "nope"
        # Act
        res = runner.invoke(load_configs_cmd, ["-d", str(missing)])
        # Assert
        # Either succeeds with empty namespaces, or surfaces error — both acceptable.
        assert res.exit_code in (0, 1, 2)


class TestConfigsDeprecated:
    @pytest.fixture
    def deprecated_res(self, runner):
        return runner.invoke(configs_deprecated, [])

    def test_deprecated_invoke_exits_with_status_2(self, deprecated_res):
        # Arrange
        # Act
        # Assert
        assert deprecated_res.exit_code == 2

    def test_deprecated_invoke_redirects_to_load_configs(self, deprecated_res):
        # Arrange
        # Act
        # Assert
        assert "load-configs" in deprecated_res.output


@pytest.fixture
def not_a_directory(request, tmp_path):
    (tmp_path / "file").write_text("VALUE: 1\n", encoding="utf-8")
    # An absolute name such as os.devnull replaces tmp_path.
    return tmp_path / request.param


@pytest.mark.parametrize(
    "not_a_directory", ["missing", "file", os.devnull], indirect=True
)
def test_explicit_config_directory_must_be_a_directory(runner, not_a_directory):
    # Arrange
    path = not_a_directory
    # Act
    result = runner.invoke(load_configs_cmd, ["--config-dir", str(path), "--json"])
    # Assert
    assert (
        result.exit_code,
        "Invalid value for '-d' / '--config-dir'" in result.output,
    ) == (
        2,
        True,
    )


def test_missing_default_config_directory_remains_optional(runner, chdir_tmp):
    # Arrange
    # Act
    result = runner.invoke(load_configs_cmd, ["--json"])
    # Assert
    assert (result.exit_code, json.loads(result.output)) == (0, {})


@pytest.mark.parametrize(
    ("contents", "details"),
    [
        ("values: [1, 2\n", ("settings.yaml", "line 2, column 1")),
        ("value: 1\nvalue: 2\n", ("settings.yaml", 'duplicate key "value"')),
        ("VALUE: 1\nvalue: 2\n", ("case collision", "'VALUE'", "'value'")),
    ],
)
@pytest.mark.parametrize("output", [[], ["--json"]])
def test_invalid_config_reports_details_on_stderr(tmp_path, contents, details, output):
    # Arrange
    (tmp_path / "settings.yaml").write_text(contents, encoding="utf-8")

    # Act
    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "scitex_io",
            "load-configs",
            "-d",
            str(tmp_path),
            *output,
        ],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        timeout=30,
    )
    reported = (
        result.returncode,
        result.stdout,
        any(line.startswith("Error:") for line in result.stderr.splitlines()),
        all(detail in result.stderr for detail in details),
        "Traceback" in result.stderr,
    )

    # Assert
    assert reported == (1, "", True, True, False), result.stderr
