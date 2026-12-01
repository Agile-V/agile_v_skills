"""Regression tests for the A2 review findings (requirements, status, operations,
cycle review, workflow profiles, extensions and routing semantics).

Each test names the finding it covers (``A2.<n>`` from the review, ``A2-ADD.<n>``
for the benchmark/mutation addendum). The reference semantics evaluate records
only; nothing here is runtime enforcement.
"""
from __future__ import annotations

import json
import re
from copy import deepcopy
from pathlib import Path

import pytest
import yaml
from jsonschema import Draft202012Validator, FormatChecker

from contracts import workflow

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "tests" / "fixtures" / "schemas"
SCHEMAS = ROOT / "schemas"
DOCS = ROOT / "docs" / "agile-v-runtime"
DOC19 = DOCS / "19_WORKFLOW_ROUTE_AND_STATUS.md"
DOC22 = DOCS / "22_OPERATIONAL_ACCEPTANCE_AND_CYCLE_REVIEW.md"


def fx(name: str) -> dict:
    return json.loads((FIXTURES / f"{name}.json").read_text(encoding="utf-8"))


def schema_errors(schema: str, instance: dict) -> list[str]:
    validator = Draft202012Validator(json.loads((SCHEMAS / f"{schema}.schema.json").read_text()), format_checker=FormatChecker())
    return [error.message for error in validator.iter_errors(instance)]


def catalog() -> dict[str, dict]:
    return {entry["name"]: entry for entry in json.loads((ROOT / "catalog" / "skills.json").read_text())["skills"]}


def codes(findings: list[dict]) -> set[str]:
    return {item["code"] for item in findings}


def errors(findings: list[dict]) -> set[str]:
    return {item["code"] for item in findings if item["severity"] == "error"}


def status(**changes) -> dict:
    instance = fx("workflow_status.positive")
    instance.update(changes)
    return instance


# ---------------------------------------------------------------------------
# Workflow status projection
# ---------------------------------------------------------------------------

READY_AT = {
    "baseline_frozen": "specify",
    "ready_to_build": "build",
    "release_ready": "release",
    "operating": "operate",
    "closed": "closed",
}


@pytest.mark.parametrize("ready, stage", sorted(READY_AT.items()))
def test_a2_1_every_ready_status_rejects_blocking_reasons(ready: str, stage: str) -> None:
    clean = status(stage=stage, status=ready, reason_codes=[])
    assert workflow.workflow_status_findings(clean) == []
    blocked = status(stage=stage, status=ready, reason_codes=["TASK_CYCLE", "APPROVAL_EXPIRED", "GATE_1_PENDING"])
    assert "STATUS_READY_WITH_BLOCKER" in errors(workflow.workflow_status_findings(blocked))


def test_a2_1_ready_with_blocker_fixture_is_rejected() -> None:
    instance = fx("workflow_status.ready_with_blocker")
    assert "STATUS_READY_WITH_BLOCKER" in errors(workflow.workflow_status_findings(instance))
    assert schema_errors("WORKFLOW_STATUS", instance) == []


def test_a2_1_ready_statuses_constant_matches_review() -> None:
    assert workflow.READY_STATUSES == frozenset(READY_AT)


@pytest.mark.parametrize("ready", ["release_ready", "operating", "closed"])
def test_a2_2_unknown_reason_blocks_ready_statuses(ready: str) -> None:
    instance = status(stage=READY_AT[ready], status=ready, reason_codes=["UNKNOWN"], unknowns=["trusted provider unavailable"])
    assert "STATUS_READY_WITH_BLOCKER" in errors(workflow.workflow_status_findings(instance))
    instance.pop("unknowns")  # the reason alone blocks, independent of the unknowns list
    assert {"STATUS_READY_WITH_BLOCKER", "STATUS_UNKNOWN_UNDECLARED"} <= errors(workflow.workflow_status_findings(instance))


def test_a2_2_unknown_is_allowed_on_a_non_ready_status() -> None:
    instance = status(reason_codes=["UNKNOWN"], unknowns=["trusted provider unavailable"])
    assert workflow.workflow_status_findings(instance) == []


@pytest.mark.parametrize("ready", sorted(READY_AT))
def test_a2_add_1_non_empty_unknowns_block_ready_statuses(ready: str) -> None:
    instance = status(stage=READY_AT[ready], status=ready, reason_codes=[], unknowns=["signal reading not yet available"])
    assert "STATUS_READY_WITH_BLOCKER" in errors(workflow.workflow_status_findings(instance))
    instance["unknowns"] = []
    assert workflow.workflow_status_findings(instance) == []


def test_a2_add_1_operating_with_unknowns_fixture_is_rejected() -> None:
    instance = fx("workflow_status.operating_with_unknowns")
    assert schema_errors("WORKFLOW_STATUS", instance) == []
    assert "STATUS_READY_WITH_BLOCKER" in errors(workflow.workflow_status_findings(instance))


def test_a2_add_2_pending_observation_is_not_a_passing_status() -> None:
    observing = status(stage="operate", status="in_progress", reason_codes=["OBSERVATION_PENDING"])
    assert workflow.workflow_status_findings(observing) == []
    assert workflow.workflow_status_findings(dict(observing, status="blocked")) == []

    operating = dict(observing, status="operating")
    found = errors(workflow.workflow_status_findings(operating))
    assert {"STATUS_READY_WITH_BLOCKER", "STATUS_OBSERVATION_PENDING_MISREPORTED"} <= found

    evolve = dict(observing, status="evolve_due")
    assert "STATUS_OBSERVATION_PENDING_MISREPORTED" in errors(workflow.workflow_status_findings(evolve))


def test_a2_add_2_pending_signal_reading_maps_to_observation_pending() -> None:
    graph_findings = [workflow.finding("SIGNAL_READING_PENDING", "pending", severity="warning")]
    assert workflow.status_reason_codes("trace", graph_findings) == ["OBSERVATION_PENDING"]
    review_findings = [workflow.finding("CYCLE_OBSERVATION_PENDING", "pending", severity="warning")]
    assert workflow.status_reason_codes("cycle_review", review_findings) == ["OBSERVATION_PENDING"]


@pytest.mark.parametrize("mode", ["local_guard", "runtime_checked", "isolated_execution", "protected_effect"])
@pytest.mark.parametrize("source", ["manual", "unknown"])
def test_a2_3_unverified_projection_cannot_claim_enforcement(source: str, mode: str) -> None:
    findings = workflow.workflow_status_findings(status(projection_source=source, enforcement_mode=mode))
    assert "STATUS_MANUAL_ENFORCEMENT_OVERCLAIM" in errors(findings)


@pytest.mark.parametrize("mode", ["advisory", "prompt_only"])
def test_a2_3_manual_projection_may_claim_advisory_modes(mode: str) -> None:
    assert workflow.workflow_status_findings(status(projection_source="manual", enforcement_mode=mode)) == []


def test_a2_3_doc_lists_the_same_overclaim_modes() -> None:
    text = DOC19.read_text()
    rule = next(line for line in text.split("\n- ") if "projection cannot claim" in line)
    for mode in workflow.RUNTIME_ONLY_ENFORCEMENT_MODES:
        assert f"`{mode}`" in rule
    for source in workflow.UNVERIFIED_PROJECTION_SOURCES:
        assert f"`{source}`" in rule
    assert "warning" in rule  # "(error, not a warning)"


def test_a2_4_status_must_fit_the_stage() -> None:
    found = errors(workflow.workflow_status_findings(status(stage="specify", status="release_ready", reason_codes=[])))
    assert "STATUS_STAGE_MISMATCH" in found
    assert workflow.workflow_status_findings(status(stage="classify", status="needs_classification", reason_codes=[])) == []
    assert workflow.workflow_status_findings(status(stage="closed", status="closed", reason_codes=[], next_steps=[])) == []


def test_a2_4_stage_status_table_matches_schema_and_doc() -> None:
    schema = json.loads((SCHEMAS / "WORKFLOW_STATUS.schema.json").read_text())
    assert set(workflow.STAGE_STATUSES) == set(schema["properties"]["stage"]["enum"]) == set(workflow.STATUS_STAGES)
    assert set(schema["properties"]["status"]["enum"]) == set(workflow.WORKFLOW_STATUSES)
    assert set().union(*workflow.STAGE_STATUSES.values()) == set(workflow.WORKFLOW_STATUSES)
    assert workflow.STATUS_STAGES == ("classify", *workflow.CANONICAL_STAGES, "closed")
    text = DOC19.read_text()
    section = text[text.index("### 4.1"):text.index("### 4.2")]
    rows = {
        match.group(1): set(re.findall(r"`([a-z_0-9]+)`", match.group(2)))
        for match in re.finditer(r"^\| `([a-z]+)` \| (.+) \|$", section, re.MULTILINE)
    }
    assert rows == {stage: set(allowed) for stage, allowed in workflow.STAGE_STATUSES.items()}


def test_a2_add_3_missing_authority_flag_is_not_false() -> None:
    instance = fx("workflow_status.positive")
    instance.pop("authority_granted")
    assert "STATUS_AUTHORITY_GRANT" in errors(workflow.workflow_status_findings(instance))
    assert "STATUS_AUTHORITY_GRANT" in errors(workflow.workflow_status_findings(status(authority_granted=None)))
    assert "STATUS_AUTHORITY_GRANT" in errors(workflow.workflow_status_findings(status(authority_granted="false")))


def test_a2_add_3_reason_required_and_ready_rules_are_live() -> None:
    assert "STATUS_REASON_MISSING" in errors(workflow.workflow_status_findings(status(reason_codes=[])))
    assert "STATUS_READY_WITH_BLOCKER" in errors(workflow.workflow_status_findings(
        status(stage="release", status="release_ready", reason_codes=["EVIDENCE_STALE"])
    ))


def test_a2_10_status_reason_codes_are_validated_not_crashing() -> None:
    for bad in ([{"code": "X"}], [["EVIDENCE_STALE"]], ["NOT_A_CODE"], [None]):
        found = workflow.workflow_status_findings(status(reason_codes=bad))
        assert "STATUS_REASON_INVALID" in errors(found)
    closed = status(stage="closed", status="closed", reason_codes=[["EVIDENCE_STALE"]], next_steps=[])
    assert "STATUS_REASON_INVALID" in errors(workflow.workflow_status_findings(closed))
    assert "STATUS_STAGE_INVALID" in errors(workflow.workflow_status_findings(status(stage=["prove"])))
    assert "STATUS_VALUE_INVALID" in errors(workflow.workflow_status_findings(status(status={"x": 1})))
    assert workflow.workflow_status_findings([]) == [workflow.finding("STATUS_TYPE", "workflow status must be an object")]


# ---------------------------------------------------------------------------
# Finding code -> status reason code mapping (A2-ADD.4)
# ---------------------------------------------------------------------------

def _source_codes() -> set[str]:
    source = (ROOT / "contracts" / "workflow.py").read_text()
    return set(re.findall(r'finding\(\s*"([A-Z][A-Z0-9_]*)"', source)) | {
        "SCOPE_IN_SCOPE_MISSING", "SCOPE_NON_GOALS_MISSING",  # built as f"SCOPE_{field.upper()}_MISSING"
    }


def test_a2_add_4_mapping_targets_the_status_reason_vocabulary() -> None:
    schema = json.loads((SCHEMAS / "WORKFLOW_STATUS.schema.json").read_text())
    vocabulary = set(schema["properties"]["reason_codes"]["items"]["enum"])
    assert vocabulary == set(workflow.STATUS_REASON_CODES)
    assert set(workflow.FINDING_REASON_CODES) == set(workflow.STATUS_REASON_DEFAULTS)
    for kind, table in workflow.FINDING_REASON_CODES.items():
        assert workflow.STATUS_REASON_DEFAULTS[kind] in vocabulary
        assert set(table.values()) <= vocabulary, kind


def test_a2_add_4_mapped_finding_codes_exist_in_the_semantics() -> None:
    known = _source_codes()
    for kind, table in workflow.FINDING_REASON_CODES.items():
        assert set(table) <= known, (kind, sorted(set(table) - known))


def test_a2_add_4_every_error_finding_maps_to_a_reason_code() -> None:
    vocabulary = set(workflow.STATUS_REASON_CODES)
    for kind in workflow.STATUS_REASON_DEFAULTS:
        for code in sorted(_source_codes()):
            reasons = workflow.status_reason_codes(kind, [workflow.finding(code, "x")])
            assert len(reasons) == 1 and reasons[0] in vocabulary, (kind, code)
        assert workflow.status_reason_codes(kind, [workflow.finding("ANY_WARNING", "x", severity="warning")]) == []


def test_a2_add_4_examples_from_the_review() -> None:
    assert workflow.status_reason_codes("requirements", [workflow.finding("SCOPE_NON_GOALS_MISSING", "x")]) == ["MISSING_NON_GOALS"]
    assert workflow.status_reason_codes("dod", [workflow.finding("STALE_RESULT", "x")]) == ["EVIDENCE_STALE"]
    findings = workflow.requirements_v2_findings(fx("requirements_v2.negative"))
    assert "MISSING_NON_GOALS" in workflow.status_reason_codes("requirements", findings)


def test_a2_add_4_doc_table_equals_the_code_mapping() -> None:
    text = DOC19.read_text()
    section = text[text.index("### 4.2"):text.index("## 5.")]
    explicit: dict[str, dict[str, str]] = {}
    defaults: dict[str, str] = {}
    for kind, code, reason in re.findall(r"^\| `([a-z_]+)` \| (.+?) \| `([A-Z0-9_]+)` \|$", section, re.MULTILINE):
        if code == "any other error":
            defaults[kind] = reason
        else:
            explicit.setdefault(kind, {})[re.match(r"`([A-Z_0-9]+)`", code).group(1)] = reason
    assert explicit == workflow.FINDING_REASON_CODES
    assert defaults == workflow.STATUS_REASON_DEFAULTS


# ---------------------------------------------------------------------------
# Requirements envelope v2
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("text", [
    "p95 latency < 200 ms when load > 100 rps.",
    "The todo list shows open items.",
    "Values a<b are compared with c>d.",
    "Use the tbd flag only in tests.",
])
def test_a2_6_placeholder_regex_has_no_false_positives(text: str) -> None:
    instance = fx("requirements_v2.positive")
    instance["requirements"][0]["statement"] = text
    instance["requirements"][0]["acceptance"] = [text]
    assert not {"STATEMENT_PLACEHOLDER", "ACCEPTANCE_PLACEHOLDER"} & codes(workflow.requirements_v2_findings(instance))


@pytest.mark.parametrize("text", [
    "slugify shall preserve TBD behavior.",
    "Return the TODO value.",
    "FIXME: define the separator.",
    "slugify shall return <expected value>.",
    "slugify shall return <value>.",
    "slugify shall handle [...] inputs.",
])
def test_a2_6_placeholder_regex_still_finds_real_placeholders(text: str) -> None:
    instance = fx("requirements_v2.positive")
    instance["requirements"][0]["statement"] = text
    assert "STATEMENT_PLACEHOLDER" in errors(workflow.requirements_v2_findings(instance))


def test_a2_11_legacy_statuses_require_a_declared_migration() -> None:
    instance = fx("requirements_v2.legacy_status")
    assert "LEGACY_STATUS_MIGRATION_MISSING" in errors(workflow.requirements_v2_findings(instance))
    assert any("migration" in message for message in schema_errors("REQUIREMENTS.v2", instance))
    instance["migration"] = "v1 validated -> independent_findings (docs/agile-v-runtime/03 Compatibility)"
    assert "LEGACY_STATUS_MIGRATION_MISSING" not in codes(workflow.requirements_v2_findings(instance))
    assert schema_errors("REQUIREMENTS.v2", instance) == []
    for legacy in ("draft", "validated"):
        changed = fx("requirements_v2.positive")
        changed["requirements"][0]["status"] = legacy
        assert "LEGACY_STATUS_MIGRATION_MISSING" in errors(workflow.requirements_v2_findings(changed))
    assert "LEGACY_STATUS_MIGRATION_MISSING" not in codes(workflow.requirements_v2_findings(fx("requirements_v2.positive")))


def test_a2_add_3_duplicate_requirement_revision_is_rejected() -> None:
    instance = fx("requirements_v2.positive")
    instance["requirements"].append(deepcopy(instance["requirements"][0]))
    assert {"DUPLICATE_REQUIREMENT_ID", "DUPLICATE_REQUIREMENT_REVISION"} <= errors(workflow.requirements_v2_findings(instance))


def test_a2_add_3_v1_duplicate_requirement_id_is_rejected() -> None:
    req = {"id": "REQ-0001", "acceptance": ["observable"], "source_ids": ["OBS-1"]}
    found = workflow.requirements_v1_findings({"requirements": [req, dict(req)]})
    assert "DUPLICATE_REQUIREMENT_ID" in errors(found)
    assert "DUPLICATE_REQUIREMENT_ID" not in codes(workflow.requirements_v1_findings({"requirements": [req]}))


def test_a2_add_3_requirement_baseline_mismatch_is_rejected() -> None:
    instance = fx("requirements_v2.positive")
    instance["requirements"][0]["baseline_id"] = "BASELINE-0043"
    assert "BASELINE_MISMATCH" in errors(workflow.requirements_v2_findings(instance))


def test_a2_10_requirements_functions_do_not_raise_on_non_objects() -> None:
    for bad in (None, [], "x", 5):
        assert "REQUIREMENTS_TYPE" in codes(workflow.requirements_v2_findings(bad))
        assert "REQUIREMENTS_TYPE" in codes(workflow.requirements_v1_findings(bad))
        assert workflow.lint_requirements(bad)["status"] == "rejected"


# ---------------------------------------------------------------------------
# Operational acceptance
# ---------------------------------------------------------------------------

def _pcb(**changes) -> dict:
    record = {
        "schema_version": "1.0", "requirement_ref": "REQ-0030@1", "artifact_kind": "pcb",
        "owner_role": "hardware-owner", "archive_digest": "sha256:" + "b" * 64, "revision": "PCB-REV-C",
        "bom_ref": "BOM-C", "fabrication_scope": "Two prototype boards, no production order",
        "fabrication_authorized": True, "fabrication_authorization_ref": "APPROVAL-77",
        "receiving_inspection": "Incoming visual and dimensional inspection",
        "bring_up_plan": "Current-limited bring-up and rail measurement",
        "containment_plan": "Quarantine suspect boards; no rework without disposition",
    }
    record.update(changes)
    return {key: value for key, value in record.items() if value is not ...}


def _firmware(**changes) -> dict:
    record = {
        "schema_version": "1.0", "requirement_ref": "REQ-0020@3", "artifact_kind": "firmware",
        "signal": "boot_success_ratio", "measurement_ref": "MET-20",
        "observed_behavior": "Boots to the application within 4 seconds on the target board",
        "threshold": {"operator": "ge", "value": 0.99, "window": "1h"}, "observation_window": "72h",
        "image_digest": "sha256:" + "a" * 64, "board_revision": "PCB-REV-C", "bootloader_revision": "BL-3",
        "target_hardware": "sensor-node-rev-C", "recovery_path": "Signed recovery image on the staging slot",
        "bench_or_hil_ref": "HIL-2026-11", "rollback_plan_ref": "RB-20", "rollback_verification_ref": "RBV-20",
        "owner_role": "firmware-owner",
    }
    record.update(changes)
    return {key: value for key, value in record.items() if value is not ...}


def test_a2_12_pcb_record_drafted_before_gate_1_needs_no_fabrication_authorization() -> None:
    draft = fx("operational_acceptance.pcb_draft")
    assert schema_errors("OPERATIONAL_ACCEPTANCE", draft) == []
    assert workflow.operational_acceptance_findings(draft) == []
    for stage in workflow.OPERATIONAL_DRAFT_STAGES:
        assert workflow.operational_acceptance_findings(dict(draft, stage=stage)) == []


def test_a2_12_pcb_release_requires_authorization() -> None:
    release = fx("operational_acceptance.pcb_release_unauthorized")
    assert schema_errors("OPERATIONAL_ACCEPTANCE", release)
    assert {"OPERATIONAL_PCB_AUTHORIZATION", "OPERATIONAL_PCB_AUTH_REF", "OPERATIONAL_ARCHIVE_DIGEST"} <= errors(
        workflow.operational_acceptance_findings(release)
    )
    assert workflow.operational_acceptance_findings(_pcb(stage="release")) == []
    assert workflow.operational_acceptance_findings(_pcb()) == []  # no stage = release record


def test_a2_add_3_pcb_authorization_must_be_explicitly_true_at_release() -> None:
    for value in (..., False, None):
        record = _pcb(fabrication_authorized=value)
        assert "OPERATIONAL_PCB_AUTHORIZATION" in errors(workflow.operational_acceptance_findings(record)), value
    assert "OPERATIONAL_PCB_AUTHORIZATION" in errors(workflow.operational_acceptance_findings(_pcb(fabrication_authorized="yes", stage="specify")))
    assert "OPERATIONAL_PCB_AUTH_REF" in errors(workflow.operational_acceptance_findings(_pcb(fabrication_authorization_ref=...)))
    draft = _pcb(stage="plan", fabrication_authorization_ref=...)
    assert "OPERATIONAL_PCB_AUTH_REF" in errors(workflow.operational_acceptance_findings(draft))  # true needs a ref
    assert schema_errors("OPERATIONAL_ACCEPTANCE", draft)


def test_a2_add_3_pcb_archive_digest_is_checked() -> None:
    for value in ("sha256:abc", ..., "BOM-C"):
        assert "OPERATIONAL_ARCHIVE_DIGEST" in errors(workflow.operational_acceptance_findings(_pcb(archive_digest=value)))
    # Present on a draft record, it is still checked.
    assert "OPERATIONAL_ARCHIVE_DIGEST" in errors(workflow.operational_acceptance_findings(_pcb(stage="specify", archive_digest="sha256:abc")))


def test_a2_add_3_firmware_image_digest_is_checked_at_release() -> None:
    assert workflow.operational_acceptance_findings(_firmware()) == []
    assert "OPERATIONAL_IMAGE_DIGEST" in errors(workflow.operational_acceptance_findings(_firmware(image_digest="sha256:abc")))
    assert "OPERATIONAL_IMAGE_DIGEST" in errors(workflow.operational_acceptance_findings(_firmware(image_digest=...)))
    draft = _firmware(stage="specify", image_digest=...)
    assert workflow.operational_acceptance_findings(draft) == []
    assert schema_errors("OPERATIONAL_ACCEPTANCE", draft) == []
    assert schema_errors("OPERATIONAL_ACCEPTANCE", _firmware(stage="release", image_digest=...))


def test_a2_add_3_library_canary_warning_is_live() -> None:
    library = {
        "schema_version": "1.0", "requirement_ref": "REQ-0012@1", "artifact_kind": "library",
        "owner_role": "package-owner", "publication_integrity": "attested wheel",
        "install_compatibility": "matrix", "deprecation_recovery": "yank",
        "signal": "download_success_ratio", "measurement_ref": "MET-9",
    }
    assert "OPERATIONAL_LIBRARY_CANARY" in codes(workflow.operational_acceptance_findings(library))


def test_a2_12_operational_stage_value_is_validated() -> None:
    found = errors(workflow.operational_acceptance_findings(_pcb(stage="gate_1", fabrication_authorized=False)))
    assert {"OPERATIONAL_STAGE_INVALID", "OPERATIONAL_PCB_AUTHORIZATION"} <= found  # invalid stage = release rules


def test_a2_10_operational_acceptance_does_not_raise() -> None:
    record = fx("operational_acceptance.positive")
    assert "OPERATIONAL_ARTIFACT_KIND" in errors(workflow.operational_acceptance_findings(dict(record, artifact_kind=["pcb"])))
    assert "OPERATIONAL_THRESHOLD_OPERATOR" in errors(workflow.operational_acceptance_findings(
        dict(record, threshold={"operator": ["ge"], "value": 1, "window": "1h"})
    ))
    assert "OPERATIONAL_TYPE" in codes(workflow.operational_acceptance_findings(None))


def test_a2_12_doc_22_firmware_fields_match_the_schema() -> None:
    text = DOC22.read_text()
    section = text[text.index("### 2.3 Firmware"):text.index("### 2.4 PCB")]
    schema = json.loads((SCHEMAS / "OPERATIONAL_ACCEPTANCE.schema.json").read_text())
    required = set()
    for rule in schema["allOf"]:
        if rule["if"]["properties"].get("artifact_kind", {}).get("const") == "firmware":
            required |= set(rule["then"]["required"])
    for field in required:
        assert f"`{field}`" in section, field
    assert {"signal", "measurement_ref"} <= required


def test_a2_12_doc_wording_and_runtime_boundary() -> None:
    doc22 = DOC22.read_text()
    assert "A conforming runtime moves a normal release to a pending Evolve review." in doc22
    assert "automatically reaches" not in doc22
    doc19 = DOC19.read_text()
    note = "Illustrative output of a runtime that has passed conformance; no runtime is\nverified today"
    assert note in doc19
    assert doc19.index(note) < doc19.index("enforcement_mode: runtime_checked")


def test_a2_12_doc_19_route_applies_d2_d4_d6() -> None:
    text = DOC19.read_text()
    table = text[text.index("## 2. Canonical"):text.index("`Gate 1` authorizes")]
    rows = {line.split("|")[1].strip(): line for line in table.splitlines() if line.startswith("| `")}
    assert "agile-v-control-matrix" not in rows["`classify`"]
    assert "agile-v-control-matrix" in rows["`plan`"]
    assert "observability-planner" in rows["`specify`"] and "release-manager" in rows["`specify`"]
    assert "test-designer" in rows["`build`"] and "test-designer" in rows["`prove`"]
    assert "observability-planner" in rows["`release`"]
    assert "`classify` is the entry step" in table


# ---------------------------------------------------------------------------
# Cycle review
# ---------------------------------------------------------------------------

def _control_change(review: dict, **changes) -> dict:
    review["improvements"][0].update(
        changes_controls=True, governance_conversion_ref="GOVCONV-1",
        independent_approval_ref="APPROVAL-9", effective_for_future_baseline=True,
    )
    review["improvements"][0].update(changes)
    return review


def test_a2_7_control_change_must_name_its_future_baseline() -> None:
    instance = fx("cycle_review.control_change_without_target")
    assert schema_errors("CYCLE_REVIEW", instance) == []
    assert "CYCLE_CONTROL_CHANGE_BASELINE_MISSING" in errors(workflow.cycle_review_findings(instance))
    assert "CYCLE_CONTROL_CHANGE_BASELINE_MISSING" in errors(workflow.cycle_review_findings(instance, current_baseline_ref="BASELINE-0042"))


def test_a2_7_same_baseline_guard_works_without_the_cli_flag() -> None:
    review = _control_change(fx("cycle_review.positive"), effective_baseline_ref="BASELINE-0042")
    review["baseline_ref"] = "BASELINE-0042"
    assert schema_errors("CYCLE_REVIEW", review) == []
    assert "SAME_TASK_CONTROL_CHANGE" in errors(workflow.cycle_review_findings(review))
    review.pop("baseline_ref")
    assert "SAME_TASK_CONTROL_CHANGE" in errors(workflow.cycle_review_findings(review, current_baseline_ref="BASELINE-0042"))
    review["improvements"][0]["effective_baseline_ref"] = "BASELINE-0043"
    review["baseline_ref"] = "BASELINE-0042"
    assert workflow.cycle_review_findings(review, current_baseline_ref="BASELINE-0042") == []


def test_a2_7_metric_with_value_and_missing_data_is_rejected() -> None:
    instance = fx("cycle_review.metric_value_with_missing_data")
    assert "CYCLE_METRIC_VALUE_WITH_MISSING_DATA" in errors(workflow.cycle_review_findings(instance))
    assert schema_errors("CYCLE_REVIEW", instance)
    instance["metrics"][1]["value"] = None
    assert workflow.cycle_review_findings(instance) == []
    assert schema_errors("CYCLE_REVIEW", instance) == []


def test_a2_7_missing_data_needs_a_reason_in_the_schema_too() -> None:
    instance = fx("cycle_review.positive")
    instance["metrics"][1].pop("missing_reason")
    assert schema_errors("CYCLE_REVIEW", instance)
    assert "CYCLE_METRIC_REASON" in errors(workflow.cycle_review_findings(instance))


def test_a2_7_empty_improvements_need_a_rationale_in_schema_and_semantics() -> None:
    instance = fx("cycle_review.no_rationale")
    assert any("no_material_improvement" in message for message in schema_errors("CYCLE_REVIEW", instance))
    assert "CYCLE_IMPROVEMENT_OR_RATIONALE" in errors(workflow.cycle_review_findings(instance))
    instance["no_material_improvement"] = {"proposed": False, "rationale": "No recurrent failure in this window."}
    assert schema_errors("CYCLE_REVIEW", instance) == []
    assert workflow.cycle_review_findings(instance) == []


def test_a2_7_negative_fixture_fails_for_review_kind_only_and_focused_fixture_exists() -> None:
    negative = fx("cycle_review.negative")
    assert "CYCLE_REVIEW_KIND" in errors(workflow.cycle_review_findings(negative))
    assert schema_errors("CYCLE_REVIEW", fx("cycle_review.no_rationale"))


def test_a2_add_3_no_material_improvement_must_say_proposed_false() -> None:
    instance = fx("cycle_review.positive")
    instance["improvements"] = []
    for proposal in ({"proposed": True, "rationale": "x"}, {"rationale": "x"}, {"proposed": None, "rationale": "x"}):
        instance["no_material_improvement"] = proposal
        assert "CYCLE_IMPROVEMENT_OR_RATIONALE" in errors(workflow.cycle_review_findings(instance)), proposal


def test_a2_10_cycle_review_does_not_raise() -> None:
    instance = fx("cycle_review.positive")
    assert "CYCLE_REVIEW_KIND" in errors(workflow.cycle_review_findings(dict(instance, review_kind=["release"])))
    instance["improvements"][0]["status"] = ["proposed"]
    assert "CYCLE_IMPROVEMENT_STATUS" in errors(workflow.cycle_review_findings(instance))
    instance = fx("cycle_review.positive")
    instance["metrics"][0]["value"] = "n/a"
    assert "CYCLE_METRIC_VALUE_TYPE" in errors(workflow.cycle_review_findings(instance))
    assert "CYCLE_TYPE" in codes(workflow.cycle_review_findings(None))


# ---------------------------------------------------------------------------
# Workflow profiles
# ---------------------------------------------------------------------------

def _profile() -> dict:
    return yaml.safe_load((ROOT / "profiles" / "workflows" / "production-software.yaml").read_text())


def _packaging() -> dict[str, dict]:
    data = yaml.safe_load((ROOT / "packaging" / "agent-plugins" / "profiles.yaml").read_text())
    return {entry["name"]: entry for entry in data["profiles"]}


def test_a2_8_draft_domain_build_skill_needs_preview_approval() -> None:
    skills = deepcopy(catalog())
    profile = _profile()
    domain = profile["domain_build"][0]
    skills[domain]["status"] = "draft"
    found = workflow.workflow_profile_findings(profile, skills, packaging_profiles=_packaging())
    assert any(item["code"] == "PROFILE_DRAFT_SKILL" and item.get("skill") == domain for item in found)
    profile["preview_skills"] = [{"skill": domain, "approval_required": True}]
    found = workflow.workflow_profile_findings(profile, skills, packaging_profiles=_packaging())
    assert not any(item["code"] == "PROFILE_DRAFT_SKILL" and item.get("skill") == domain for item in found)


def test_a2_8_domain_build_skills_are_not_part_of_package_closure() -> None:
    packaging = deepcopy(_packaging())
    profile = _profile()
    package = packaging[profile["packaging_profile"]]
    package["include"] = [skill for skill in package["include"] if skill not in profile["domain_build"]]
    assert "PROFILE_PACKAGE_CLOSURE" not in codes(workflow.workflow_profile_findings(profile, catalog(), packaging_profiles=packaging))


def test_a2_add_3_profile_requires_the_canonical_stage_set() -> None:
    profile = _profile()
    profile["stages"].pop("operate")
    assert "PROFILE_STAGES_INCOMPLETE" in errors(workflow.workflow_profile_findings(profile, catalog(), packaging_profiles=_packaging()))
    profile = _profile()
    profile["stages"]["classify"] = ["agile-v-core"]
    assert "PROFILE_STAGES_INCOMPLETE" in errors(workflow.workflow_profile_findings(profile, catalog(), packaging_profiles=_packaging()))


def test_a2_add_3_profile_rejects_unapproved_draft_skill() -> None:
    profile = _profile()
    profile["stages"]["specify"].append("agile-v-aibom")
    assert "PROFILE_DRAFT_SKILL" in errors(workflow.workflow_profile_findings(profile, catalog(), packaging_profiles=_packaging()))


def test_a2_10_profile_does_not_raise_on_malformed_entries() -> None:
    cases = [
        ("always_load", ["agile-v-core", {"x": 1}], "PROFILE_SKILL_TYPE"),
        ("domain_build", [["x"]], "PROFILE_DOMAIN_TYPE"),
        ("packaging_profile", ["agile-v-production-delivery"], "PROFILE_PACKAGE_MISSING"),
    ]
    for field, value, code in cases:
        profile = _profile()
        profile[field] = value
        assert code in errors(workflow.workflow_profile_findings(profile, catalog(), packaging_profiles=_packaging()))
    profile = _profile()
    profile["stages"]["plan"] = None
    assert "PROFILE_STAGE_EMPTY" in errors(workflow.workflow_profile_findings(profile, catalog(), packaging_profiles=_packaging()))


# ---------------------------------------------------------------------------
# Extension manifests
# ---------------------------------------------------------------------------

EXT_PATH = ROOT / "extensions" / "security-review-lens" / "extension.yaml"


def _manifest() -> dict:
    return yaml.safe_load(EXT_PATH.read_text())


def _ext_findings(manifest: dict, **options) -> list[dict]:
    base = EXT_PATH.parent

    def exists(relative: str) -> bool:
        return (base / relative).is_file()

    def digest(relative: str) -> str:
        import hashlib
        return "sha256:" + hashlib.sha256((base / relative).read_bytes()).hexdigest()

    return workflow.extension_manifest_findings(manifest, skills=options.pop("skills", catalog()), file_exists=exists, file_digest=digest, **options)


def _resolve_test(reference: str) -> bool:
    file_part, _, name = reference.partition("::")
    path = ROOT / file_part
    if not path.is_file():
        return False
    return not name or bool(re.search(rf"^def {re.escape(name)}\(", path.read_text(), re.MULTILINE))


def test_a2_9_example_extension_test_reference_resolves() -> None:
    manifest = _manifest()
    for reference in manifest["extension"]["tests"]:
        assert _resolve_test(reference), reference
    assert _ext_findings(manifest, test_exists=_resolve_test) == []


def test_a2_9_unresolved_test_reference_is_reported() -> None:
    manifest = _manifest()
    manifest["extension"]["tests"] = ["tests/test_workflow_contracts.py::test_extension_manifest_example_is_valid"]
    assert "EXT_TEST_MISSING" in errors(_ext_findings(manifest, test_exists=_resolve_test))
    # Without a resolver the semantics cannot check the reference.
    assert "EXT_TEST_MISSING" not in codes(_ext_findings(manifest))


@pytest.mark.parametrize("claim", sorted(workflow.EXTENSION_OVERCLAIM_MODES))
def test_a2_9_extension_cannot_claim_runtime_enforcement(claim: str) -> None:
    manifest = _manifest()
    manifest["extension"]["enforcement_claim"] = claim
    assert "EXT_ENFORCEMENT_OVERCLAIM" in errors(_ext_findings(manifest))
    assert schema_errors_ext(manifest) == []  # the schema allows the value; the semantics reject it


def schema_errors_ext(manifest: dict) -> list[str]:
    validator = Draft202012Validator(json.loads((ROOT / "extensions" / "manifest.schema.json").read_text()))
    return [error.message for error in validator.iter_errors(manifest)]


def test_a2_9_extension_enforcement_claim_values() -> None:
    assert workflow.EXTENSION_OVERCLAIM_MODES == {"runtime_checked", "isolated_execution", "protected_effect"}
    for claim in ("advisory", "prompt_only", "local_guard"):
        manifest = _manifest()
        manifest["extension"]["enforcement_claim"] = claim
        assert _ext_findings(manifest) == []
    for claim in (..., "enforced", ["advisory"]):
        manifest = _manifest()
        if claim is ...:
            manifest["extension"].pop("enforcement_claim")
        else:
            manifest["extension"]["enforcement_claim"] = claim
        assert "EXT_ENFORCEMENT_INVALID" in errors(_ext_findings(manifest))


@pytest.mark.parametrize("value", [">=1.0 <2.0", "1.0", ">=1", "==1.2.3", ">1.0 <=1.9"])
def test_a2_9_valid_interface_ranges(value: str) -> None:
    manifest = _manifest()
    manifest["extension"]["interface_range"] = value
    assert "EXT_INTERFACE_RANGE_INVALID" not in codes(_ext_findings(manifest))


@pytest.mark.parametrize("value", ["any", ">=1.0 and <2.0", ">=one", "1.0.0.0", ">=", "~>1"])
def test_a2_9_invalid_interface_ranges(value: str) -> None:
    manifest = _manifest()
    manifest["extension"]["interface_range"] = value
    assert "EXT_INTERFACE_RANGE_INVALID" in errors(_ext_findings(manifest))


def test_a2_8_draft_dependency_warning_only_for_draft_skills() -> None:
    manifest = _manifest()
    manifest["extension"]["draft_dependencies"] = ["agile-v-core"]
    found = _ext_findings(manifest)
    assert "EXT_DRAFT_DEPENDENCY" not in codes(found)
    assert "EXT_DRAFT_DEPENDENCY_NOT_DRAFT" in codes(found)
    assert not errors(found)
    manifest["extension"]["draft_dependencies"] = ["agile-v-aibom"]
    found = _ext_findings(manifest)
    assert "EXT_DRAFT_DEPENDENCY" in codes(found) and not errors(found)


def test_a2_add_3_unknown_draft_dependency_is_an_error() -> None:
    manifest = _manifest()
    manifest["extension"]["draft_dependencies"] = ["no-such-skill"]
    found = _ext_findings(manifest)
    assert "EXT_DRAFT_DEPENDENCY_UNKNOWN" in errors(found)
    assert "EXT_DRAFT_DEPENDENCY" not in codes(found)


def test_a2_add_3_activation_requires_trusted_configuration() -> None:
    manifest = _manifest()
    manifest["extension"]["activation"].pop("trusted_config_ref")
    assert "EXT_ACTIVATION_TRUST" in errors(_ext_findings(manifest))
    manifest["extension"]["activation"]["trusted_config_ref"] = "  "
    assert "EXT_ACTIVATION_TRUST" in errors(_ext_findings(manifest))


def test_a2_add_3_extension_cannot_grant_permissions() -> None:
    manifest = _manifest()
    manifest["extension"]["grants_permissions"] = True
    assert "EXT_PERMISSION_INCREASE" in errors(_ext_findings(manifest))


def test_a2_10_extension_does_not_raise_on_malformed_entries() -> None:
    for field, value, code in (
        ("supported_domains", [["software"]], "EXT_DOMAIN_INVALID"),
        ("supported_risk_levels", [["L1"]], "EXT_RISK_INVALID"),
        ("kind", ["review_lens"], "EXT_KIND_INVALID"),
        ("tests", [None], "EXT_TESTS_MISSING"),
    ):
        manifest = _manifest()
        manifest["extension"][field] = value
        assert code in errors(_ext_findings(manifest, test_exists=_resolve_test)), field
    assert "EXT_TYPE" in codes(workflow.extension_manifest_findings(None, skills=catalog()))


# ---------------------------------------------------------------------------
# Deterministic routing
# ---------------------------------------------------------------------------

def _routing_cases() -> list[dict]:
    return yaml.safe_load((ROOT / "tests" / "fixtures" / "routing" / "core_cases.yaml").read_text())["cases"]


def test_a2_5_negative_score_never_routes() -> None:
    result = workflow.route_prompt("please never ever design the tests", catalog())
    assert result["skill"] is None
    skills = catalog()
    for name, entry in skills.items():
        for negative in entry.get("routing", {}).get("negative_triggers", []):
            routed = workflow.route_prompt(negative, skills)
            if routed["skill"] is not None:
                assert routed["score"] > 0


def test_a2_5_only_negative_matches_route_nowhere() -> None:
    skills = {
        "alpha": {"routing": {"triggers": ["build this"], "negative_triggers": ["write docs"]}},
        "beta": {"routing": {"triggers": ["publish"], "negative_triggers": []}},
    }
    assert workflow.route_prompt("write docs now", skills) == {"skill": None, "score": 0, "candidates": []}
    penalised = workflow.route_prompt("build this and write docs", skills)
    assert penalised["skill"] is None and penalised["candidates"] == ["alpha"]
    assert workflow.route_prompt("build this", skills)["skill"] == "alpha"


def test_a2_5_all_25_routing_cases_still_route() -> None:
    cases = _routing_cases()
    assert len(cases) == 25
    skills = catalog()
    for case in cases:
        result = workflow.route_prompt(case["prompt"], skills)
        alternatives = case.get("acceptable_alternatives", [])
        if case["kind"] in {"positive", "hard_negative", "out_of_scope"}:
            assert result["skill"] in [case["expected_skill"], *alternatives], case["id"]
            assert result["score"] > 0, case["id"]
        else:
            assert case["expected_skill"] in result["candidates"], case["id"]
            assert set(alternatives) & set(result["candidates"]), case["id"]


def test_a2_add_3_negated_trigger_does_not_route_to_test_designer() -> None:
    result = workflow.route_prompt("do not design the tests, implement REQ-0042", catalog())
    assert result["skill"] == "build-agent"
    assert "test-designer" not in result["candidates"]


def test_a2_10_routing_does_not_raise_on_malformed_cases() -> None:
    skills = catalog()
    found = workflow.routing_metadata_findings(skills, [
        {"id": "X", "kind": ["positive"], "expected_skill": ["build-agent"], "acceptable_alternatives": [["x"]], "prompt": 5},
        3,
    ])
    assert {"ROUTE_CASE_KIND", "ROUTE_CASE_SKILL", "ROUTE_CASE_ALTERNATIVE", "ROUTE_CASE_TYPE"} <= codes(found)
    assert "ROUTE_CASES_TYPE" in codes(workflow.routing_metadata_findings(skills, None))
    assert workflow.route_prompt(None, skills)["skill"] is None


# ---------------------------------------------------------------------------
# Templates and crash hardening sweep
# ---------------------------------------------------------------------------

def test_a2_13_status_template_follows_d2() -> None:
    template = json.loads((ROOT / "templates" / "agile-v" / "WORKFLOW_STATUS.example.json").read_text())
    assert "Confirm the operational acceptance drafted with the requirement revision still matches the frozen baseline." in template["next_steps"]
    assert not any("before build starts" in step for step in template["next_steps"])
    assert workflow.workflow_status_findings(template) == []


def test_a2_templates_remain_valid() -> None:
    def load(name: str) -> dict:
        return yaml.safe_load((ROOT / "templates" / "agile-v" / name).read_text())

    assert workflow.operational_acceptance_findings(load("OPERATIONAL_ACCEPTANCE.example.yaml")) == []
    assert schema_errors("OPERATIONAL_ACCEPTANCE", load("OPERATIONAL_ACCEPTANCE.example.yaml")) == []
    review = load("CYCLE_REVIEW.example.yaml")
    assert workflow.cycle_review_findings(review, current_baseline_ref="BASELINE-0042") == []
    assert schema_errors("CYCLE_REVIEW", review) == []
    assert not errors(workflow.requirements_v2_findings(load("REQUIREMENTS.v2.example.yaml")))


_SWEEP_VALUES = [None, [], [[1]], {"a": 1}, 5, 1.5, "x", True, [{"a": 1}], [None]]


def _paths(value, prefix=()):
    if isinstance(value, dict):
        for key, item in value.items():
            yield prefix + (key,)
            yield from _paths(item, prefix + (key,))
    elif isinstance(value, list):
        for index, item in enumerate(value):
            yield prefix + (index,)
            yield from _paths(item, prefix + (index,))


def _sweep(base: dict, function) -> None:
    for value in _SWEEP_VALUES:
        function(value)
    for path in list(_paths(base)):
        for value in _SWEEP_VALUES:
            candidate = deepcopy(base)
            cursor = candidate
            for key in path[:-1]:
                cursor = cursor[key]
            cursor[path[-1]] = value
            result = function(candidate)
            assert isinstance(result, (list, dict)), path


def test_a2_10_record_semantics_never_raise_on_malformed_input() -> None:
    skills = catalog()
    packaging = _packaging()
    _sweep(fx("requirements_v2.positive"), workflow.requirements_v2_findings)
    _sweep(fx("requirements_v2.positive"), workflow.lint_requirements)
    _sweep(fx("workflow_status.positive"), workflow.workflow_status_findings)
    _sweep(fx("operational_acceptance.positive"), workflow.operational_acceptance_findings)
    _sweep(_pcb(), workflow.operational_acceptance_findings)
    _sweep(fx("cycle_review.positive"), lambda item: workflow.cycle_review_findings(item, current_baseline_ref="BASELINE-0042"))
    _sweep(_profile(), lambda item: workflow.workflow_profile_findings(item, skills, packaging_profiles=packaging))
    _sweep(_manifest(), lambda item: workflow.extension_manifest_findings(
        item, skills=skills, file_exists=lambda _: True, file_digest=lambda _: None, test_exists=lambda _: True,
    ))
