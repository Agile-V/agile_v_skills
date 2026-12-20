"""Executable contracts for the Agile-V normal delivery route.

Covers requirements v2 scope/non-goals, execution plans, Definition of Done,
stage-aware trace, workflow status, operational acceptance, cycle review,
workflow profiles, extensions and routing metadata. Structural fixture checks
live in test_schemas.py; this module exercises the semantic rules and the
deterministic CLI checkers.
"""
from __future__ import annotations

import json
from copy import deepcopy
from pathlib import Path
import subprocess
import sys

import pytest
import yaml

from contracts import workflow

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "tests" / "fixtures" / "schemas"
TRACE_FIXTURES = ROOT / "tests" / "fixtures" / "trace"
SCHEMAS = ROOT / "schemas"


def fx(name: str) -> dict:
    return json.loads((FIXTURES / f"{name}.json").read_text(encoding="utf-8"))


def trace_fx(name: str) -> dict:
    return json.loads((TRACE_FIXTURES / f"{name}.json").read_text(encoding="utf-8"))


def catalog() -> dict[str, dict]:
    return {entry["name"]: entry for entry in json.loads((ROOT / "catalog" / "skills.json").read_text())["skills"]}


def codes(findings: list[dict]) -> set[str]:
    return {item["code"] for item in findings}


def run_tool(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, *args], cwd=ROOT, text=True, capture_output=True, check=False,
    )


def template(name: str) -> dict:
    return yaml.safe_load((ROOT / "templates" / "agile-v" / name).read_text(encoding="utf-8"))


def test_adoption_templates_are_semantically_consistent() -> None:
    assert not [item for item in workflow.requirements_v2_findings(template("REQUIREMENTS.v2.example.yaml")) if item["severity"] == "error"]
    assert workflow.execution_plan_findings(template("EXECUTION_PLAN.example.yaml")) == []
    assert workflow.dod_policy_findings(template("DEFINITION_OF_DONE.python.yaml")) == []
    assert workflow.dod_policy_findings(template("DEFINITION_OF_DONE.js.yaml")) == []
    result = template("DEFINITION_OF_DONE_RESULT.example.yaml")
    assert workflow.dod_result_findings(
        template("DEFINITION_OF_DONE.python.yaml"), result,
        current_subject_digest=result["subject_digest"],
    ) == []
    assert workflow.operational_acceptance_findings(template("OPERATIONAL_ACCEPTANCE.example.yaml")) == []
    assert workflow.cycle_review_findings(template("CYCLE_REVIEW.example.yaml")) == []
    assert workflow.workflow_status_findings(template("WORKFLOW_STATUS.example.json")) == []


# ---------------------------------------------------------------------------
# Requirements v2
# ---------------------------------------------------------------------------

def test_requirements_v2_positive_fixture_lints_clean() -> None:
    result = workflow.lint_requirements(fx("requirements_v2.positive"))
    assert result["errors"] == 0
    assert result["warnings"] == 0
    assert result["status"] == "admitted"


def test_requirements_v2_missing_non_goals_and_placeholder_are_rejected() -> None:
    instance = fx("requirements_v2.positive")
    del instance["scope"]["non_goals"]
    assert "SCOPE_NON_GOALS_MISSING" in codes(workflow.requirements_v2_findings(instance))

    instance = fx("requirements_v2.positive")
    instance["requirements"][0]["statement"] = "slugify shall preserve TBD behavior."
    assert "STATEMENT_PLACEHOLDER" in codes(workflow.requirements_v2_findings(instance))


def test_requirements_v2_duplicate_ids_and_missing_acceptance_are_rejected() -> None:
    instance = fx("requirements_v2.positive")
    duplicate = deepcopy(instance["requirements"][0])
    duplicate["revision"] = "3"
    instance["requirements"].append(duplicate)
    assert "DUPLICATE_REQUIREMENT_ID" in codes(workflow.requirements_v2_findings(instance))

    instance = fx("requirements_v2.positive")
    instance["requirements"][0]["acceptance"] = []
    assert "ACCEPTANCE_MISSING" in codes(workflow.requirements_v2_findings(instance))


def test_requirements_v2_scope_digest_binds_the_exact_scope_object() -> None:
    instance = fx("requirements_v2.positive")
    instance["scope_digest"] = workflow.record_digest(instance["scope"])
    assert "SCOPE_DIGEST_MISMATCH" not in codes(workflow.requirements_v2_findings(instance))
    instance["scope"]["non_goals"] = ["changed after review"]
    assert "SCOPE_DIGEST_MISMATCH" in codes(workflow.requirements_v2_findings(instance))


def test_requirements_v1_remains_readable_but_scope_is_unknown() -> None:
    legacy = {
        "schema_version": "1.0",
        "compatibility": "Legacy v1 record",
        "migration": "Not migrated",
        "fixture_owner": "tests",
        "requirements": [{
            "id": "REQ-0001", "revision": "1", "baseline_id": "BASELINE-1",
            "source_ids": ["OBS-1"], "statement": "The system shall respond.",
            "rationale": "Legacy.", "quality_attributes": [], "acceptance": ["It responds."],
            "verification_method": "test", "status": "baselined",
        }],
    }
    findings = workflow.requirements_v1_findings(legacy)
    assert "SCOPE_NOT_DECLARED" in codes(findings)
    assert all(item["severity"] == "warning" for item in findings if item["code"] == "SCOPE_NOT_DECLARED")


# ---------------------------------------------------------------------------
# Execution plan
# ---------------------------------------------------------------------------

def test_execution_plan_positive_fixture_is_acyclic_and_ordered() -> None:
    plan = fx("execution_plan.positive")
    assert workflow.execution_plan_findings(plan) == []
    assert workflow.execution_plan_frontier(plan) == ["TASK-1"]
    assert workflow.execution_plan_frontier(plan, ["TASK-1"]) == ["TASK-2"]
    assert workflow.execution_plan_digest(plan) == workflow.execution_plan_digest(deepcopy(plan))


def test_execution_plan_rejects_cycles_and_missing_lineage() -> None:
    plan = fx("execution_plan.positive")
    plan["nodes"][0]["depends_on"] = ["TASK-2"]
    assert "TASK_CYCLE" in codes(workflow.execution_plan_findings(plan))

    plan = fx("execution_plan.positive")
    plan["nodes"][0]["requirements"] = []
    assert "REQUIREMENT_LINEAGE_MISSING" in codes(workflow.execution_plan_findings(plan))


def test_execution_plan_rejects_parallel_overlap_and_ambiguous_scope() -> None:
    plan = fx("execution_plan.positive")
    plan["nodes"].append({
        "id": "TASK-3", "requirements": ["REQ-0042@2"], "depends_on": [],
        "write_scope": ["src/slug.py"], "expected_evidence": ["test_execution", "observed_test_outcome"],
    })
    findings = workflow.execution_plan_findings(plan)
    assert "WRITE_SCOPE_OVERLAP" in codes(findings)

    plan = fx("execution_plan.positive")
    plan["nodes"].append({
        "id": "TASK-3", "requirements": ["REQ-0042@2"], "depends_on": [],
        "write_scope": ["src/other.py"], "expected_evidence": ["inspection"],
        "resources": ["db:migration-1"],
    })
    plan["nodes"][0]["resources"] = ["db:migration-1"]
    assert "RESOURCE_CONFLICT" in codes(workflow.execution_plan_findings(plan))

    plan = fx("execution_plan.positive")
    plan["nodes"][0]["write_scope"] = ["../escape"]
    assert "WRITE_SCOPE_INVALID" in codes(workflow.execution_plan_findings(plan))

    plan = fx("execution_plan.positive")
    plan["nodes"][0]["write_scope"] = ["**"]
    assert "WRITE_SCOPE_INVALID" in codes(workflow.execution_plan_findings(plan))


def test_execution_plan_allows_overlap_only_through_dependency() -> None:
    plan = fx("execution_plan.positive")
    plan["nodes"][1]["write_scope"] = ["src/slug.py"]
    assert "WRITE_SCOPE_OVERLAP" not in codes(workflow.execution_plan_findings(plan))
    plan["nodes"][1]["depends_on"] = []
    assert "WRITE_SCOPE_OVERLAP" in codes(workflow.execution_plan_findings(plan))


# ---------------------------------------------------------------------------
# Definition of Done
# ---------------------------------------------------------------------------

def test_definition_of_done_positive_policy_and_result_pass() -> None:
    policy = fx("definition_of_done.positive")
    result = fx("definition_of_done_result.positive")
    assert workflow.dod_policy_findings(policy) == []
    assert workflow.dod_result_findings(policy, result, current_subject_digest=result["subject_digest"]) == []


@pytest.mark.parametrize(
    "mutate, expected_code",
    [
        (lambda p, r: r["results"][0].update(executed_tests=0), "TEST_ZERO"),
        (lambda p, r: r["results"][0].update(exit_code=1), "FALSE_GREEN"),
        (lambda p, r: r["results"][0].update(subject_digest_after="sha256:" + "9" * 64), "SUBJECT_CHANGED"),
        (lambda p, r: r["results"][0].update(skipped_tests=2), "TEST_SELECTION_INCOMPLETE"),
        (lambda p, r: r["results"][0].update(status="skipped"), "REQUIRED_CHECK_NOT_EXECUTED"),
        (lambda p, r: r["results"][1].update(measurements=[]), "THRESHOLD_NOT_APPLIED"),
        (lambda p, r: r["results"][1]["measurements"][0].update(value=70), "THRESHOLD_FAILED"),
        (lambda p, r: r["results"].pop(), "MISSING_CHECK"),
        (lambda p, r: r["results"][0].pop("evidence_ref"), "EVIDENCE_MISSING"),
    ],
)
def test_definition_of_done_result_rejects_false_green(mutate, expected_code: str) -> None:
    policy = fx("definition_of_done.positive")
    result = deepcopy(fx("definition_of_done_result.positive"))
    mutate(policy, result)
    assert expected_code in codes(workflow.dod_result_findings(policy, result))


def test_definition_of_done_detects_stale_subject_and_weak_policy() -> None:
    policy = fx("definition_of_done.positive")
    result = fx("definition_of_done_result.positive")
    stale = workflow.dod_result_findings(policy, result, current_subject_digest="sha256:" + "8" * 64)
    assert "STALE_RESULT" in codes(stale)

    weak = fx("definition_of_done.positive")
    del weak["checks"][0]["expected"]["min_executed"]
    assert "DOD_MIN_EXECUTED_MISSING" in codes(workflow.dod_policy_findings(weak))

    shell = fx("definition_of_done.positive")
    shell["checks"][0]["command"]["shell"] = True
    assert "DOD_SHELL_DISALLOWED" in codes(workflow.dod_policy_findings(shell))


# ---------------------------------------------------------------------------
# Stage-aware trace
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("stage", workflow.TRACE_STAGES)
def test_release_ready_trace_passes_every_stage(stage: str) -> None:
    assert workflow.trace_graph_findings(trace_fx("release-ready"), stage) == []


def test_trace_rejects_missing_test_lineage_at_gate_2() -> None:
    assert "REQUIREMENT_NOT_TESTED" in codes(workflow.trace_graph_findings(trace_fx("missing-test-lineage"), "gate_2"))


def test_trace_rejects_orphan_artifact_at_gate_2() -> None:
    graph = trace_fx("release-ready")
    graph["nodes"].append({"id": "ART-2", "type": "artifact", "revision": "1", "state": "validated"})
    assert "ORPHAN_ARTIFACT" in codes(workflow.trace_graph_findings(graph, "gate_2"))


def test_trace_rejects_missing_baseline_inclusion_and_release_signal() -> None:
    graph = trace_fx("release-ready")
    graph["edges"] = [edge for edge in graph["edges"] if edge["relation"] != "includes"]
    assert "BASELINE_INCLUSION_MISSING" in codes(workflow.trace_graph_findings(graph, "build"))

    graph = trace_fx("release-ready")
    graph["edges"] = [edge for edge in graph["edges"] if edge["source"] != "REL-1" or edge["relation"] != "triggers"]
    assert "RELEASE_SIGNAL_MISSING" in codes(workflow.trace_graph_findings(graph, "release"))
    assert "OBSERVATION_MISSING" in codes(workflow.trace_graph_findings(graph, "operate"))


def test_trace_rejects_unfunded_requirement_and_untraced_incident() -> None:
    graph = trace_fx("release-ready")
    graph["edges"] = [edge for edge in graph["edges"] if edge["source"] != "REQ-1" or edge["relation"] != "derived_from"]
    assert "REQUIREMENT_SOURCE_MISSING" in codes(workflow.trace_graph_findings(graph, "gate_1"))

    graph = trace_fx("release-ready")
    graph["edges"] = [edge for edge in graph["edges"] if edge["source"] != "INC-1"]
    assert "INCIDENT_UNTRACED" in codes(workflow.trace_graph_findings(graph, "operate"))


def test_trace_rejects_unknown_stage() -> None:
    assert "TRACE_STAGE_INVALID" in codes(workflow.trace_graph_findings(trace_fx("release-ready"), "retire"))


# ---------------------------------------------------------------------------
# Workflow status
# ---------------------------------------------------------------------------

def test_workflow_status_positive_fixture_is_consistent() -> None:
    assert workflow.workflow_status_findings(fx("workflow_status.positive")) == []


def test_workflow_status_cannot_grant_authority_or_hide_blockers() -> None:
    instance = fx("workflow_status.positive")
    instance["authority_granted"] = True
    assert "STATUS_AUTHORITY_GRANT" in codes(workflow.workflow_status_findings(instance))

    instance = fx("workflow_status.positive")
    instance["status"] = "release_ready"
    instance["reason_codes"] = ["EVIDENCE_STALE"]
    assert "STATUS_READY_WITH_BLOCKER" in codes(workflow.workflow_status_findings(instance))

    instance = fx("workflow_status.positive")
    instance["status"] = "blocked"
    instance["reason_codes"] = []
    assert "STATUS_REASON_MISSING" in codes(workflow.workflow_status_findings(instance))


def test_workflow_status_limits_steps_and_declares_unknowns() -> None:
    instance = fx("workflow_status.positive")
    instance["next_steps"] = ["one", "two", "three", "four"]
    assert "STATUS_TOO_MANY_STEPS" in codes(workflow.workflow_status_findings(instance))

    instance = fx("workflow_status.positive")
    instance["reason_codes"] = ["UNKNOWN"]
    assert "STATUS_UNKNOWN_UNDECLARED" in codes(workflow.workflow_status_findings(instance))
    instance["unknowns"] = ["trusted provider configuration unavailable"]
    assert "STATUS_UNKNOWN_UNDECLARED" not in codes(workflow.workflow_status_findings(instance))


def test_manual_status_projection_cannot_claim_protected_effect() -> None:
    instance = fx("workflow_status.positive")
    instance["projection_source"] = "manual"
    assert "STATUS_MANUAL_ENFORCEMENT_OVERCLAIM" in codes(workflow.workflow_status_findings(instance))


# ---------------------------------------------------------------------------
# Operational acceptance and cycle review
# ---------------------------------------------------------------------------

def test_operational_acceptance_service_positive_fixture_passes() -> None:
    assert workflow.operational_acceptance_findings(fx("operational_acceptance.positive")) == []


def test_operational_acceptance_library_uses_publication_evidence() -> None:
    library = {
        "schema_version": "1.0",
        "requirement_ref": "REQ-0012@1",
        "artifact_kind": "library",
        "owner_role": "package-owner",
        "publication_integrity": "Sigstore attestation and SHA-256 for the published wheel",
        "install_compatibility": "Install matrix across supported Python versions",
        "deprecation_recovery": "Yank and re-publish the previous release; consumer notice",
    }
    assert workflow.operational_acceptance_findings(library) == []
    library["signal"] = "download_success_ratio"
    library["measurement_ref"] = "MET-9"
    assert "OPERATIONAL_LIBRARY_CANARY" in codes(workflow.operational_acceptance_findings(library))


def test_operational_acceptance_firmware_and_pcb_bind_exact_artifacts() -> None:
    firmware = {
        "schema_version": "1.0",
        "requirement_ref": "REQ-0020@3",
        "artifact_kind": "firmware",
        "signal": "boot_success_ratio",
        "measurement_ref": "MET-20",
        "observed_behavior": "Boots to the application within 4 seconds on the target board",
        "threshold": {"operator": "ge", "value": 0.99, "window": "1h"},
        "observation_window": "72h",
        "image_digest": "sha256:" + "a" * 64,
        "board_revision": "PCB-REV-C",
        "bootloader_revision": "BL-3",
        "target_hardware": "sensor-node-rev-C",
        "recovery_path": "Signed recovery image on the staging slot",
        "bench_or_hil_ref": "HIL-2026-11",
        "rollback_plan_ref": "RB-20",
        "rollback_verification_ref": "RBV-20",
        "owner_role": "firmware-owner",
    }
    assert workflow.operational_acceptance_findings(firmware) == []
    firmware["image_digest"] = "sha256:abc"
    assert "OPERATIONAL_IMAGE_DIGEST" in codes(workflow.operational_acceptance_findings(firmware))

    pcb = {
        "schema_version": "1.0",
        "requirement_ref": "REQ-0030@1",
        "artifact_kind": "pcb",
        "owner_role": "hardware-owner",
        "archive_digest": "sha256:" + "b" * 64,
        "revision": "PCB-REV-C",
        "bom_ref": "BOM-C",
        "fabrication_scope": "Two prototype boards, no production order",
        "fabrication_authorized": True,
        "fabrication_authorization_ref": "APPROVAL-77",
        "receiving_inspection": "Incoming visual and dimensional inspection",
        "bring_up_plan": "Current-limited bring-up and rail measurement",
        "containment_plan": "Quarantine suspect boards; no rework without disposition",
    }
    assert workflow.operational_acceptance_findings(pcb) == []
    pcb["fabrication_authorized"] = False
    assert "OPERATIONAL_PCB_AUTHORIZATION" in codes(workflow.operational_acceptance_findings(pcb))


def test_operational_acceptance_labels_synthetic_readings() -> None:
    instance = fx("operational_acceptance.positive")
    instance["synthetic"] = True
    assert "OPERATIONAL_SYNTHETIC_LABEL" in codes(workflow.operational_acceptance_findings(instance))
    instance["synthetic_label"] = "Replayed staging traffic; not a production reading"
    assert "OPERATIONAL_SYNTHETIC_LABEL" not in codes(workflow.operational_acceptance_findings(instance))


def test_cycle_review_positive_fixture_passes() -> None:
    assert workflow.cycle_review_findings(fx("cycle_review.positive")) == []


def test_cycle_review_requires_an_improvement_or_a_rationale() -> None:
    instance = fx("cycle_review.positive")
    instance["improvements"] = []
    assert "CYCLE_IMPROVEMENT_OR_RATIONALE" in codes(workflow.cycle_review_findings(instance))
    instance["no_material_improvement"] = {"proposed": False, "rationale": "No recurrent failure in this window."}
    assert "CYCLE_IMPROVEMENT_OR_RATIONALE" not in codes(workflow.cycle_review_findings(instance))


def test_cycle_review_cannot_change_its_own_baseline_controls() -> None:
    instance = fx("cycle_review.positive")
    improvement = instance["improvements"][0]
    improvement.update(
        changes_controls=True,
        governance_conversion_ref="GOVCONV-1",
        independent_approval_ref="APPROVAL-9",
        effective_for_future_baseline=False,
    )
    found = codes(workflow.cycle_review_findings(instance, current_baseline_ref="BASELINE-0042"))
    assert "CYCLE_CONTROL_CHANGE_CURRENT" in found

    improvement.pop("independent_approval_ref")
    assert "CYCLE_CONTROL_CHANGE_APPROVAL" in codes(workflow.cycle_review_findings(instance, current_baseline_ref="BASELINE-0042"))

    improvement.update(independent_approval_ref="APPROVAL-9", effective_for_future_baseline=True, effective_baseline_ref="BASELINE-0042")
    assert "SAME_TASK_CONTROL_CHANGE" in codes(workflow.cycle_review_findings(instance, current_baseline_ref="BASELINE-0042"))


def test_cycle_review_declares_missing_metric_data() -> None:
    instance = fx("cycle_review.positive")
    instance["metrics"][0]["value"] = None
    assert "CYCLE_METRIC_MISSING" in codes(workflow.cycle_review_findings(instance))
    instance["metrics"][0]["missing_data"] = True
    assert "CYCLE_METRIC_REASON" in codes(workflow.cycle_review_findings(instance))
    instance["metrics"][0]["missing_reason"] = "Collector unavailable"
    assert "CYCLE_METRIC_REASON" not in codes(workflow.cycle_review_findings(instance))


# ---------------------------------------------------------------------------
# Workflow profiles and extensions
# ---------------------------------------------------------------------------

def _profile() -> dict:
    return yaml.safe_load((ROOT / "profiles" / "workflows" / "production-software.yaml").read_text())


def _packaging() -> dict[str, dict]:
    data = yaml.safe_load((ROOT / "packaging" / "agent-plugins" / "profiles.yaml").read_text())
    return {entry["name"]: entry for entry in data["profiles"]}


def test_production_workflow_profile_is_closed() -> None:
    findings = workflow.workflow_profile_findings(_profile(), catalog(), packaging_profiles=_packaging())
    assert findings == []


def test_workflow_profile_rejects_unknown_and_unapproved_draft_skills() -> None:
    profile = _profile()
    profile["stages"]["specify"].append("no-such-skill")
    assert "PROFILE_UNKNOWN_SKILL" in codes(workflow.workflow_profile_findings(profile, catalog(), packaging_profiles=_packaging()))

    profile = _profile()
    profile["stages"]["specify"].append("agile-v-aibom")
    assert "PROFILE_DRAFT_SKILL" in codes(workflow.workflow_profile_findings(profile, catalog(), packaging_profiles=_packaging()))

    profile = _profile()
    profile["preview_skills"] = [{"skill": "agile-v-aibom", "approval_required": True}]
    findings = workflow.workflow_profile_findings(profile, catalog(), packaging_profiles=_packaging())
    assert "PROFILE_DRAFT_SKILL" not in codes(findings)
    assert "PROFILE_PREREQUISITE_MISSING" not in codes(findings)


def test_workflow_profile_requires_prerequisite_and_package_closure() -> None:
    profile = _profile()
    profile["stages"]["specify"].remove("logic-gatekeeper")
    assert "PROFILE_PREREQUISITE_MISSING" in codes(workflow.workflow_profile_findings(profile, catalog(), packaging_profiles=_packaging()))

    packaging = deepcopy(_packaging())
    packaging["agile-v-production-delivery"]["include"].remove("build-agent")
    assert "PROFILE_PACKAGE_CLOSURE" in codes(workflow.workflow_profile_findings(_profile(), catalog(), packaging_profiles=packaging))


def test_extension_example_is_valid_and_rejects_weakening() -> None:
    path = ROOT / "extensions" / "security-review-lens" / "extension.yaml"
    manifest = yaml.safe_load(path.read_text())
    base = path.parent

    def exists(relative: str) -> bool:
        return (base / relative).is_file()

    def digest(relative: str) -> str:
        import hashlib
        return "sha256:" + hashlib.sha256((base / relative).read_bytes()).hexdigest()

    assert workflow.extension_manifest_findings(manifest, skills=catalog(), file_exists=exists, file_digest=digest) == []

    for field, code in (
        ("grants_permissions", "EXT_PERMISSION_INCREASE"),
        ("weaken_core_controls", "EXT_WEAKENS_CONTROLS"),
        ("executes_on_load", "EXT_AUTO_EXECUTION"),
    ):
        broken = deepcopy(manifest)
        broken["extension"][field] = True
        assert code in codes(workflow.extension_manifest_findings(broken, skills=catalog(), file_exists=exists, file_digest=digest))

    broken = deepcopy(manifest)
    broken["extension"]["entry_path"] = "../escape.md"
    assert "EXT_PATH_ESCAPE" in codes(workflow.extension_manifest_findings(broken, skills=catalog(), file_exists=exists, file_digest=digest))

    broken = deepcopy(manifest)
    broken["extension"]["digest"] = "sha256:" + "0" * 64
    assert "EXT_DIGEST_MISMATCH" in codes(workflow.extension_manifest_findings(broken, skills=catalog(), file_exists=exists, file_digest=digest))

    broken = deepcopy(manifest)
    broken["extension"]["tests"] = []
    assert "EXT_TESTS_MISSING" in codes(workflow.extension_manifest_findings(broken, skills=catalog(), file_exists=exists, file_digest=digest))


# ---------------------------------------------------------------------------
# Routing metadata and corpus
# ---------------------------------------------------------------------------

def _routing_cases() -> list[dict]:
    return yaml.safe_load((ROOT / "tests" / "fixtures" / "routing" / "core_cases.yaml").read_text())["cases"]


def test_routing_metadata_is_consistent() -> None:
    assert workflow.routing_metadata_findings(catalog(), _routing_cases()) == []


@pytest.mark.parametrize("case", _routing_cases(), ids=lambda case: case["id"])
def test_routing_corpus_routes_through_deterministic_metadata(case: dict) -> None:
    result = workflow.route_prompt(case["prompt"], catalog())
    alternatives = case.get("acceptable_alternatives", [])
    if case["kind"] in {"positive", "hard_negative", "out_of_scope"}:
        assert result["skill"] in [case["expected_skill"], *alternatives]
    else:
        assert case["expected_skill"] in result["candidates"]
        assert set(alternatives) & set(result["candidates"])


def test_routing_targets_are_installed_in_a_stable_package() -> None:
    # The ten-entry default package absorbs role instructions as reference modules;
    # conditional/assurance roles remain installable through the regulated or
    # legacy compatibility package. Every routed target is installable from a
    # stable package, and the default package's own targets stay within ten entries.
    packaging = _packaging()
    stable = set()
    for profile in packaging.values():
        if profile["channel"] == "stable":
            stable.update(profile["include"])
            if profile.get("extends"):
                stable.update(packaging[profile["extends"]]["include"])
    default = set(packaging["agile-v-production-delivery"]["include"])
    assert len(default) <= 10
    for case in _routing_cases():
        for skill in [case["expected_skill"], *case.get("acceptable_alternatives", [])]:
            assert skill in stable, f"{case['id']}: {skill} is not installed by a stable package"


def test_live_routing_evaluation_is_not_claimed() -> None:
    text = (ROOT / "docs" / "ROUTING_EVALUATION.md").read_text()
    assert "NOT EXECUTED" in text
    assert "not a live" in text.casefold()


# ---------------------------------------------------------------------------
# CLI checkers
# ---------------------------------------------------------------------------

def test_checker_cli_happy_paths() -> None:
    commands = [
        ("tools/check_requirements.py", "--file", "tests/fixtures/schemas/requirements_v2.positive.json"),
        ("tools/check_execution_plan.py", "--file", "tests/fixtures/schemas/execution_plan.positive.json"),
        ("tools/check_definition_of_done.py", "--policy", "tests/fixtures/schemas/definition_of_done.positive.json",
         "--result", "tests/fixtures/schemas/definition_of_done_result.positive.json"),
        ("tools/check_trace.py", "--graph", "tests/fixtures/trace/release-ready.json", "--stage", "gate_2"),
        ("tools/check_workflow_records.py", "--kind", "status", "--file", "tests/fixtures/schemas/workflow_status.positive.json"),
        ("tools/check_workflow_records.py", "--kind", "operational", "--file", "tests/fixtures/schemas/operational_acceptance.positive.json"),
        ("tools/check_workflow_records.py", "--kind", "cycle-review", "--file", "tests/fixtures/schemas/cycle_review.positive.json"),
        ("tools/check_workflow_profiles.py",),
        ("tools/check_extensions.py",),
    ]
    for command in commands:
        result = run_tool(*command, "--json")
        assert result.returncode == 0, f"{command}: {result.stdout}\n{result.stderr}"


def test_checker_cli_rejects_negative_fixtures() -> None:
    commands = [
        ("tools/check_requirements.py", "--file", "tests/fixtures/schemas/requirements_v2.negative.json"),
        ("tools/check_execution_plan.py", "--file", "tests/fixtures/schemas/execution_plan.negative.json"),
        ("tools/check_definition_of_done.py", "--policy", "tests/fixtures/schemas/definition_of_done.positive.json",
         "--result", "tests/fixtures/schemas/definition_of_done_result.negative.json"),
        ("tools/check_trace.py", "--graph", "tests/fixtures/trace/missing-test-lineage.json", "--stage", "gate_2"),
        ("tools/check_workflow_records.py", "--kind", "status", "--file", "tests/fixtures/schemas/workflow_status.negative.json"),
        ("tools/check_workflow_records.py", "--kind", "operational", "--file", "tests/fixtures/schemas/operational_acceptance.negative.json"),
        ("tools/check_workflow_records.py", "--kind", "cycle-review", "--file", "tests/fixtures/schemas/cycle_review.negative.json"),
    ]
    for command in commands:
        result = run_tool(*command, "--json")
        assert result.returncode == 1, f"{command}: {result.stdout}\n{result.stderr}"
