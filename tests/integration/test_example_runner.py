"""Run the numbered examples from a different working directory."""

import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from scitex_io import load

EXAMPLES = Path(__file__).resolve().parents[2] / "examples"


@pytest.fixture
def example_run(tmp_path):
    pytest.importorskip("PIL")
    examples = tmp_path / "examples"
    examples.mkdir()
    for source in [EXAMPLES / "00_run_all.sh", *sorted(EXAMPLES.glob("0[1-5]_*.py"))]:
        shutil.copy2(source, examples)
    shutil.copytree(EXAMPLES / "config-examples", examples / "config-examples")
    legacy_config = examples / "03_load_configs_config"
    legacy_config.mkdir()
    (legacy_config / "user.yaml").write_text("VALUE: keep\n", encoding="utf-8")
    shipped_snapshot = examples / "03_load_configs_out" / "merged_config.json"
    shipped_snapshot.parent.mkdir()
    shipped_snapshot.write_text('{"shipped": true}\n', encoding="utf-8")
    launch_dir = tmp_path / "unrelated"
    launch_dir.mkdir()
    launch_config = launch_dir / "merged_config.json"
    launch_config.write_text('{"launch": true}\n', encoding="utf-8")
    env = {
        **os.environ,
        "PATH": f"{Path(sys.executable).parent}{os.pathsep}{os.environ['PATH']}",
        "SCITEX_DIR": str(tmp_path / "state"),
        "TMPDIR": str(tmp_path),
        "SCITEX_CLEW_CAPTURE": "0",
    }
    completed = subprocess.run(
        ["bash", str(examples / "00_run_all.sh")],
        cwd=launch_dir,
        env=env,
        text=True,
        capture_output=True,
        timeout=40,
    )
    if completed.returncode:
        pytest.fail(completed.stdout + completed.stderr, pytrace=False)
    run_dir_line = completed.stdout.splitlines()[0]
    assert run_dir_line.startswith("Run directory: "), completed.stdout
    run_dir = Path(run_dir_line.removeprefix("Run directory: "))
    return examples, run_dir, completed.stdout, launch_config


def test_runner_reports_all_five_examples_passing(example_run):
    # Arrange
    _, run_dir, output, _ = example_run
    expected = "Passed: 5  Failed: 0"
    # Act
    summary = [line for line in output.splitlines() if line.startswith("Passed:")]
    log = (run_dir / "00_run_all.sh.log").read_text(encoding="utf-8")
    # Assert
    assert (summary, expected in log) == ([expected], True)


def test_config_example_preserves_preexisting_config_and_exports_production(
    example_run,
):
    # Arrange
    examples, run_dir, _, launch_config = example_run
    previous = examples / "03_load_configs_config" / "user.yaml"
    shipped_snapshot = examples / "03_load_configs_out" / "merged_config.json"
    exported = run_dir / "03_load_configs_out" / "merged_config.json"
    # Act
    config = load(exported)
    previous_text = previous.read_text(encoding="utf-8")
    shipped_content = load(shipped_snapshot)
    launch_content = load(launch_config)
    # Assert
    assert (
        previous_text,
        config["MODEL"]["BATCH_SIZE"],
        shipped_content,
        launch_content,
    ) == (
        "VALUE: keep\n",
        64,
        {"shipped": True},
        {"launch": True},
    )
