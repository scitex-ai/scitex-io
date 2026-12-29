"""The leaf keeps approvals and publication outside shared qualification."""

from pathlib import Path

import pytest
import yaml

WORKFLOW = (
    Path(__file__).resolve().parents[2]
    / ".github/workflows/pypi-publish-and-github-release-on-tag.yml"
)


def workflow():
    return yaml.safe_load(WORKFLOW.read_text())


def test_the_existing_release_triggers_and_dry_run_default_are_kept():
    data = workflow()
    triggers = data.get("on", data.get(True))
    assert triggers["push"]["tags"] == ["v*"]
    assert triggers["workflow_dispatch"]["inputs"]["publish"]["default"] is False


def test_qualified_hosted_source_and_admitted_native_fallback_are_distinct():
    jobs = workflow()["jobs"]
    hosted = jobs["hosted-qualify"]
    assert "scitex-ai/.github/.github/workflows/release-qualify.yml@" in hosted["uses"]
    assert hosted["with"]["source_commit"] == "${{ needs.preflight.outputs.commit }}"
    assert hosted["with"]["tag"] == "${{ needs.preflight.outputs.tag }}"
    assert "needs.preflight.outputs.runner == 'github'" in hosted["if"]
    assert jobs["admission"]["with"]["runs_on"] == "${{ vars.CI_RUNS_ON }}"
    assert jobs["admission"]["permissions"] == {}
    assert "needs.preflight.outputs.runner == 'organization'" in jobs["build-native"]["if"]
    assert "test-native" in jobs["build-native"]["needs"]


def test_failed_or_skipped_selected_build_cannot_feed_publication():
    jobs = workflow()["jobs"]
    verify = jobs["verify"]
    assert set(verify["needs"]) == {"preflight", "route", "hosted-qualify", "build-native"}
    assert "!cancelled()" in verify["if"]
    for name in ("hosted-qualify", "build-native"):
        assert f"needs.{name}.result == 'success'" in verify["if"]
        assert f"needs.{name}.result == 'skipped'" in verify["if"]
    assert set(jobs["publish"]["needs"]) == {"preflight", "verify"}
    assert "needs.preflight.outputs.publish == 'true'" in jobs["publish"]["if"]
    assert "publish" in jobs["release"]["needs"]


def test_only_approved_leaf_receives_oidc_and_its_input_is_the_verified_artifact():
    data = workflow()
    jobs = data["jobs"]
    publish = jobs["publish"]
    assert data["permissions"] == {"contents": "read"}
    assert [name for name, job in jobs.items()
            if job.get("permissions", {}).get("id-token") == "write"] == ["publish"]
    assert publish["environment"]["name"] == "pypi"
    assert publish["runs-on"] == "ubuntu-24.04"
    approved, download, identity, upload = publish["steps"]
    assert approved["with"]["operation"] == "approved"
    assert download["with"]["artifact-ids"] == "${{ needs.verify.outputs.artifact_id }}"
    assert identity["with"]["operation"] == "verify"
    assert upload["uses"].startswith("pypa/gh-action-pypi-publish@")
    assert upload["with"] == {"packages-dir": "release-bundle/dist/", "skip-existing": False}

WORKFLOWS = WORKFLOW.parent
RELEASE = WORKFLOW.name


def _jobs(name=RELEASE):
    return yaml.safe_load((WORKFLOWS / name).read_text())["jobs"]


def _suite():
    return _jobs("release-tests.yml")["suite"]


def _uses(job):
    return [step.get("uses", "").split("@")[0] for step in job["steps"]]


# --- the same tests as in the sealed job --------------------------------------


def test_the_release_tests_run_the_unchanged_release_driver():
    # Arrange
    command = _suite()["steps"][-1]["run"]
    # Act
    last_line = command.strip().splitlines()[-1].strip()
    # Assert
    assert last_line == 'bash .github/ci/run-in-sif.sh "$PYTHON_VERSION"'


def test_the_release_tests_cover_every_released_python_on_a_hosted_machine():
    # Arrange
    suite = _suite()
    # Act
    versions = suite["strategy"]["matrix"]["python-version"]
    # Assert
    assert (versions, suite["runs-on"]) == (["3.11", "3.12", "3.13"], "ubuntu-24.04")


def test_the_release_tests_check_out_the_commit_of_the_tag():
    # Arrange
    called = _jobs()["hosted-qualify"]["with"]["source_commit"]
    # Act
    checkout, verify = _suite()["steps"][:2]
    # Assert
    assert (called, checkout["with"]["ref"], verify["run"]) == (
        "${{ needs.preflight.outputs.commit }}",
        "${{ inputs.source_commit }}",
        'test "$(git rev-parse HEAD)" = "$RELEASE_COMMIT"',
    )


def test_every_skipped_test_is_listed_with_its_reason():
    # Arrange
    command = _suite()["steps"][-1]["run"]
    # Act
    listed = "PYTEST_ADDOPTS=-rs" in command
    # Assert
    assert listed


# --- 1. no secret, read only ---------------------------------------------------


def test_the_test_job_is_called_with_read_permission_and_without_secrets():
    # Arrange
    job = _jobs()["hosted-qualify"]
    # Act
    assert job["uses"].split("@")[0] == "scitex-ai/.github/.github/workflows/release-qualify.yml"
    assert "secrets" not in job
    assert workflow()["permissions"] == {"contents": "read"}


def test_the_test_workflow_can_only_read_and_names_no_secret():
    # Arrange
    text = (WORKFLOWS / "release-tests.yml").read_text()
    # Act
    workflow = yaml.safe_load(text)
    # Assert
    assert (
        workflow["permissions"],
        "permissions" in workflow["jobs"]["suite"],
        "secrets." in text or "github.token" in text,
    ) == ({"contents": "read"}, False, False)


def test_the_checkout_leaves_no_credential_for_the_tests():
    # Arrange
    checkout = _suite()["steps"][0]
    # Act
    persisted = checkout["with"]["persist-credentials"]
    # Assert
    assert persisted is False


# --- 2. nothing flows into the publication -------------------------------------


def test_the_test_workflow_hands_out_no_output():
    # Arrange
    workflow = yaml.safe_load((WORKFLOWS / "release-tests.yml").read_text())
    # Act
    call = workflow.get("on", workflow.get(True))["workflow_call"]
    # Assert
    assert ("outputs" in call, "outputs" in workflow["jobs"]["suite"]) == (False, False)


def test_the_test_workflow_uses_only_actions_that_keep_nothing():
    # Arrange
    suite = _suite()
    # Act
    actions = set(_uses(suite)) - {""}
    # Assert
    assert actions == {
        "actions/checkout",
        "actions/setup-python",
        "astral-sh/setup-uv",
    }


@pytest.mark.parametrize("name", ["verify", "publish", "release"])
def test_no_later_job_reads_an_output_of_the_tests(name):
    # Arrange
    job = _jobs()[name]
    # Act
    reads = "needs.test-native.outputs" in yaml.safe_dump(job, width=10_000)
    # Assert
    assert not reads


# --- 3. no publication without a build, no build without a passed test ----------


def test_a_failed_test_step_cannot_be_ignored():
    # Arrange
    suite = _suite()
    # Act
    ignoring = [
        part
        for part in [suite, *suite["steps"]]
        if "continue-on-error" in part or "if" in part
    ]
    # Assert
    assert ignoring == []


# --- 4. no build or publication from a cache -----------------------------------


@pytest.mark.parametrize("name", ["preflight", "publish", "release"])
def test_no_job_around_the_publication_restores_a_cache(name):
    # Arrange
    steps = _jobs()[name]["steps"]
    # Act
    cached = [
        step
        for step in steps
        if step.get("uses", "").startswith("actions/cache")
        or "cache" in step.get("with", {})
        or (
            step.get("uses", "").startswith("astral-sh/setup-uv")
            and step.get("with", {}).get("enable-cache") is not False
        )
    ]
    # Assert
    assert cached == []


def test_the_tests_write_no_cache():
    # Arrange
    (uv,) = [s for s in _suite()["steps"] if "setup-uv" in s.get("uses", "")]
    # Act
    enabled = uv["with"]["enable-cache"]
    # Assert
    assert enabled is False


def test_fallback_keeps_both_operations_on_the_pinned_native_executor():
    jobs = workflow()["jobs"]
    for name, mode in (("test-native", "test"), ("build-native", "build")):
        job = jobs[name]
        assert job["uses"] == "scitex-ai/.github/.github/workflows/leaf-release-sif.yml@103621f4449a39079d66216b01191e581aad53d7"
        assert job["with"]["operation"] == mode
        assert job["with"]["source_commit"] == "${{ needs.preflight.outputs.commit }}"
        assert job["with"]["release_tag"] == "${{ needs.preflight.outputs.tag }}"


def test_artifact_proof_is_verified_without_publishing_credentials():
    job = workflow()["jobs"]["verify"]
    verify = next(s for s in job["steps"] if s.get("name") == "Verify the existing archive identity proof")
    assert ".github/ci/release-identity.py verify-proof" in verify["run"]
    assert "--dist incoming" in verify["run"]
    assert "permissions" not in job

def test_route_consumers_require_success_without_inherited_skips():
    jobs = workflow()["jobs"]
    for name in ("hosted-qualify", "publish", "release"):
        job = jobs[name]
        assert "!cancelled()" in job["if"]
        for predecessor in job["needs"]:
            assert f"needs.{predecessor}.result == 'success'" in job["if"]


def test_immutable_artifact_ids_extract_into_the_consumers_exact_path():
    jobs = workflow()["jobs"]
    for name, path in (
        ("verify", "incoming"),
        ("publish", "release-bundle"),
        ("release", "release-bundle"),
    ):
        steps = [
            step for step in jobs[name]["steps"]
            if "artifact-ids" in step.get("with", {})
        ]
        assert len(steps) == 1
        assert steps[0]["uses"] == (
            "actions/download-artifact@634f93cb2916e3fdff6788551b99b062d0335ce0"
        )
        assert steps[0]["with"]["path"] == path


def test_only_operator_owns_release_configuration():
    codeowners = WORKFLOW.parent.parent / "CODEOWNERS"
    effective = [
        line.split() for line in codeowners.read_text().splitlines()
        if line.strip() and not line.lstrip().startswith("#")
    ]
    assert effective == [
        ["/.github/", "@ywatanabe1989"],
        ["/CODEOWNERS", "@ywatanabe1989"],
        ["/docs/CODEOWNERS", "@ywatanabe1989"],
    ]
