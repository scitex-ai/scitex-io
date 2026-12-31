"""Tests for scitex_io._cli._main: root group, deprecations, recursive help."""

from __future__ import annotations

import os
import subprocess
import sys

import pytest
from click.testing import CliRunner

from scitex_io._cli._main import main


@pytest.fixture
def runner() -> CliRunner:
    return CliRunner()


class TestMainHelp:
    def test_help_flag_short_res_exit_code_equals_n_0(self, runner):
        # Arrange
        # Arrange
        # Act
        res = runner.invoke(main, ["-h"])
        # Act
        # Assert
        # Assert
        assert res.exit_code == 0

    def test_help_flag_short_usage_in_res_output(self, runner):
        # Arrange
        # Arrange
        # Act
        res = runner.invoke(main, ["-h"])
        # Act
        # Assert
        # Assert
        assert "Usage:" in res.output

    def test_help_flag_short_scitex_io_in_res_output(self, runner):
        # Arrange
        # Arrange
        # Act
        res = runner.invoke(main, ["-h"])
        # Act
        # Assert
        # Assert
        assert "scitex-io" in res.output

    def test_help_flag_long_res_exit_code_equals_n_0(self, runner):
        # Arrange
        # Arrange
        # Act
        res = runner.invoke(main, ["--help"])
        # Act
        # Assert
        # Assert
        assert res.exit_code == 0

    def test_help_flag_long_any_cat_in_res_output_for_cat_in_core_i_o_integration_utilit(
        self, runner
    ):
        # Arrange
        # Arrange
        # Act
        res = runner.invoke(main, ["--help"])
        # Act
        # Assert
        # Assert
        assert any(
            cat in res.output for cat in ("Core I/O", "Integration", "Utility", "Other")
        )

    def test_no_subcommand_prints_help_res_exit_code_equals_n_0(self, runner):
        # Arrange
        # Arrange
        # Act
        res = runner.invoke(main, [])
        # Act
        # Assert
        # Assert
        assert res.exit_code == 0

    def test_no_subcommand_prints_help_usage_in_res_output(self, runner):
        # Arrange
        # Arrange
        # Act
        res = runner.invoke(main, [])
        # Act
        # Assert
        # Assert
        assert "Usage:" in res.output

    def test_version_long_res_exit_code_equals_n_0(self, runner):
        # Arrange
        # Arrange
        # Act
        res = runner.invoke(main, ["--version"])
        # Act
        # Assert
        # Assert
        assert res.exit_code == 0

    def test_version_long_main_in_res_output_or_version_in_res_output_lower(
        self, runner
    ):
        # Arrange
        # Arrange
        # Act
        res = runner.invoke(main, ["--version"])
        # Act
        # Assert
        # Assert
        assert "main" in res.output or "version" in res.output.lower()

    def test_version_short_res_exit_code_equals_n_0(self, runner):
        # Arrange
        # Act
        # Arrange
        # Act
        res = runner.invoke(main, ["-V"])
        # Assert
        # Assert
        assert res.exit_code == 0

    def test_help_recursive_res_exit_code_equals_n_0(self, runner):
        # Arrange
        # Arrange
        # Act
        res = runner.invoke(main, ["--help-recursive"])
        # Act
        # Assert
        # Assert
        assert res.exit_code == 0

    def test_help_recursive_scitex_io_in_res_output(self, runner):
        # Arrange
        # Arrange
        # Act
        res = runner.invoke(main, ["--help-recursive"])
        # Act
        # Assert
        # Assert
        assert "scitex-io" in res.output

    def test_help_recursive_show_info_in_res_output_or_load_configs_in_res_output(
        self, runner
    ):
        # Arrange
        # Arrange
        # Act
        res = runner.invoke(main, ["--help-recursive"])
        # Act
        # Assert
        # Assert
        assert "show-info" in res.output or "load-configs" in res.output

    def test_json_flag_propagates(self, runner):
        # --json on root just sets ctx.obj["as_json"], should not crash with no subcommand
        # Arrange
        # Act
        # Arrange
        # Act
        res = runner.invoke(main, ["--json"])
        # Assert
        # Assert
        assert res.exit_code == 0


class TestMainCategorization:
    def test_help_includes_known_commands(self, runner):
        # Arrange
        # Act
        # Assert
        # Arrange
        res = runner.invoke(main, ["--help"])
        # Act
        out = res.output
        # Assert
        for command in ("show-info", "load-configs", "list-python-apis", "mcp"):
            assert command in out, f"{command} missing from --help"

    def test_unknown_command_errors_res_exit_code_0(self, runner):
        # Arrange
        # Arrange
        # Act
        res = runner.invoke(main, ["this-command-does-not-exist"])
        # Act
        # Assert
        # Assert
        assert res.exit_code != 0

    def test_unknown_command_errors_no_such_command_in_res_output_or_error_in_res_output(
        self, runner
    ):
        # Arrange
        # Arrange
        # Act
        res = runner.invoke(main, ["this-command-does-not-exist"])
        # Act
        # Assert
        # Assert
        assert "No such command" in res.output or "Error" in res.output


class TestDeprecatedShellCompletion:
    def test_shell_completion_deprecated_emits_error_res_exit_code_equals_n_2(
        self, runner
    ):
        # Arrange
        # Arrange
        # Act
        res = runner.invoke(main, ["shell-completion"])
        # Act
        # Assert
        # Assert
        assert res.exit_code == 2

    def test_shell_completion_deprecated_emits_error_install_shell_completion_in_res_output_or_split_into_in_res_(
        self, runner
    ):
        # Arrange
        # Arrange
        # Act
        res = runner.invoke(main, ["shell-completion"])
        # Act
        # Assert
        # Assert
        assert "install-shell-completion" in res.output or "split into" in res.output


@pytest.mark.parametrize(
    "command", [["show-info"], ["list-python-apis"], ["mcp", "install"]]
)
def test_top_level_json_flag_reaches_the_subcommand(runner, command):
    # Arrange
    expected = runner.invoke(main, [*command, "--json"]).output
    # Act
    result = runner.invoke(main, ["--json", *command])
    # Assert
    assert result.output == expected


def test_without_json_flag_the_subcommand_prints_text(runner):
    # Arrange
    command = ["show-info"]
    # Act
    result = runner.invoke(main, command)
    # Assert
    assert "Format Registry" in result.output


@pytest.mark.parametrize(
    "name", ["docs", "install-shell-completion", "print-shell-completion"]
)
def test_command_from_scitex_dev_is_there(name):
    # Arrange
    commands = main.commands
    # Act
    found = name in commands
    # Assert
    assert found


def test_missing_name_in_scitex_dev_is_an_error(tmp_path):
    # Arrange: a scitex_dev.cli without the names, as after a rename there
    package = tmp_path / "scitex_dev"
    package.mkdir()
    (package / "__init__.py").write_text("")
    (package / "cli.py").write_text("")
    path = os.pathsep.join([str(tmp_path), *filter(None, sys.path)])
    # Act
    done = subprocess.run(
        [sys.executable, "-c", "import scitex_io._cli._main"],
        env={**os.environ, "PYTHONPATH": path},
        capture_output=True,
        text=True,
    )
    # Assert
    assert "cannot import name 'attach_shell_completion'" in done.stderr


@pytest.mark.parametrize(
    ("args", "expected"),
    [
        (["--help-recursive"], ("show-info", "mcp start", "docs get")),
        (["mcp", "--help-recursive"], ("mcp start", "mcp doctor")),
    ],
)
def test_recursive_help_only_shows_public_commands(runner, args, expected):
    # Arrange
    hidden = {
        "completion",
        "configs",
        "info",
        "version",
        "mcp installation",
        "mcp show-installation",
    }
    # Act
    result = runner.invoke(main, args, prog_name="scitex-io")
    headings = {
        line.removeprefix("━━━ scitex-io ").removesuffix(" ━━━")
        for line in result.output.splitlines()
        if line.startswith("━━━ scitex-io ")
    }
    # Assert
    assert (result.exit_code, set(expected) - headings, headings & hidden) == (
        0,
        set(),
        set(),
    )
