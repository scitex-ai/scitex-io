"""Check that hosted releases preserve the publication gates."""

import re
import tomllib
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]
WORKFLOW = ROOT / ".github/workflows/pypi-publish-and-github-release-on-tag.yml"


@pytest.fixture
def workflow():
    return yaml.safe_load(WORKFLOW.read_text())


def test_release_jobs_use_github_hosted_runners(workflow):
    # Arrange
    jobs = workflow["jobs"]
    # Act
    runners = {job["runs-on"] for job in jobs.values()}
    # Assert
    assert runners == {"ubuntu-24.04"}


def test_release_jobs_have_no_default_permissions(workflow):
    # Arrange
    # Act
    permissions = workflow["permissions"]
    # Assert
    assert permissions == {}


@pytest.mark.parametrize(
    ("job", "required"),
    [
        ("build", {"prove"}),
        ("inspect", {"build"}),
        ("install", {"build", "inspect"}),
        ("publish", {"prove", "build", "inspect", "install"}),
        ("github-release", {"prove", "build", "inspect", "publish"}),
    ],
)
def test_release_jobs_require_successful_predecessors(workflow, job, required):
    # Arrange
    dependencies = workflow["jobs"][job]["needs"]
    # Act
    actual = {dependencies} if isinstance(dependencies, str) else set(dependencies)
    # Assert
    assert actual == required


def test_release_grants_oidc_only_to_the_two_jobs_that_talk_to_pypi(workflow):
    # Arrange
    jobs = workflow["jobs"]
    # Act
    grants = {
        name: job.get("environment", {}).get("name")
        for name, job in jobs.items()
        if job.get("permissions", {}).get("id-token") == "write"
    }
    # Assert
    assert grants == {"known-publisher": "pypi", "publish": "pypi"}


def test_release_uploads_to_pypi_only_in_the_publish_job(workflow):
    # Arrange
    jobs = workflow["jobs"]
    # Act
    uploaders = [
        name
        for name, job in jobs.items()
        for step in job["steps"]
        if step.get("uses", "").startswith("pypa/gh-action-pypi-publish@")
    ]
    # Assert
    assert uploaders == ["publish"]


def test_known_publisher_has_no_permission_but_oidc(workflow):
    # Arrange
    job = workflow["jobs"]["known-publisher"]
    # Act
    permissions = job["permissions"]
    # Assert
    assert permissions == {"id-token": "write"}


def test_known_publisher_runs_one_script_and_no_action(workflow):
    # Arrange
    steps = workflow["jobs"]["known-publisher"]["steps"]
    # Act
    kinds = [sorted(step) for step in steps]
    # Assert
    assert kinds == [["name", "run"]]


@pytest.mark.parametrize(
    ("job", "condition"),
    [
        (
            "known-publisher",
            "github.event_name == 'workflow_dispatch'"
            " && github.ref == 'refs/heads/main' && inputs.ask",
        ),
        (
            "prove",
            "github.event_name == 'push'"
            " || (github.ref == 'refs/heads/main' && !inputs.ask)",
        ),
    ],
)
def test_asking_pypi_and_releasing_exclude_each_other(workflow, job, condition):
    # Arrange
    jobs = workflow["jobs"]
    # Act
    actual = jobs[job]["if"]
    # Assert
    assert actual == condition


def test_only_the_first_jobs_have_a_condition_of_their_own(workflow):
    # Arrange
    jobs = workflow["jobs"]
    # Act
    conditional = {name for name, job in jobs.items() if "if" in job}
    # Assert
    assert conditional == {"known-publisher", "prove"}


@pytest.mark.parametrize("job", ["inspect", "install", "publish", "github-release"])
def test_release_consumers_download_the_build_artifact_by_id(workflow, job):
    # Arrange
    steps = workflow["jobs"][job]["steps"]
    # Act
    inputs = [
        step["with"]["artifact-ids"]
        for step in steps
        if step.get("uses", "").startswith("actions/download-artifact@")
        and "artifact-ids" in step["with"]
    ]
    # Assert
    assert inputs == ["${{ needs.build.outputs.artifact }}"]


def test_project_version_has_nonempty_release_notes():
    # Arrange
    version = tomllib.loads((ROOT / "pyproject.toml").read_text())["project"]["version"]
    changelog = (ROOT / "CHANGELOG.md").read_text()
    # Act
    match = re.search(
        rf"^## \[{re.escape(version)}\][^\n]*\n(.*?)(?=^## \[|\Z)",
        changelog,
        re.MULTILINE | re.DOTALL,
    )
    # Assert
    assert match and match[1].strip()
