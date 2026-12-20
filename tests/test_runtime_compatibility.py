"""Contract tests for the skills<->runtime compatibility registry (PR-S09).

The version registry must not silently drift from the schemas it describes,
and the compatibility declaration must not overclaim runtime support that
has not actually been verified.
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCHEMAS = ROOT / "schemas"
VERSIONS = ROOT / "contracts" / "versions.yaml"
COMPAT = ROOT / "contracts" / "AGILE_V_RUNTIME_COMPATIBILITY.yaml"

# Registry key -> schema file name whose schema_version const must match.
SCHEMA_KEY_MAP = {
    "requirements": "REQUIREMENTS",
    "trace_graph": "TRACE_GRAPH",
    "approval": "APPROVAL",
    "approval_v2": "APPROVAL.v2",
    "evidence_bundle": "EVIDENCE_BUNDLE",
    "evidence_bundle_v2": "EVIDENCE_BUNDLE.v2",
    "gate_receipt": "GATE_RECEIPT",
    "exception_decision": "EXCEPTION_DECISION",
    "revalidation_assessment": "REVALIDATION_ASSESSMENT",
    "risk_assessment": "RISK_ASSESSMENT",
    "governance_conversion": "GOVERNANCE_CONVERSION",
    "evidence_source_profile": "EVIDENCE_SOURCE_PROFILE",
    "evidence_property_profile": "EVIDENCE_PROPERTY_PROFILE",
    "agent_delegation_record_v2": "AGENT_DELEGATION_RECORD.v2",
    "context_source_profile": "CONTEXT_SOURCE_PROFILE",
    "runtime_compatibility": "RUNTIME_COMPATIBILITY",
    "agile_v_telemetry_event": "AGILE_V_TELEMETRY_EVENT",
    "requirements_v2": "REQUIREMENTS.v2",
    "execution_plan": "EXECUTION_PLAN",
    "workflow_status": "WORKFLOW_STATUS",
    "definition_of_done": "DEFINITION_OF_DONE",
    "definition_of_done_result": "DEFINITION_OF_DONE_RESULT",
    "operational_acceptance": "OPERATIONAL_ACCEPTANCE",
    "cycle_review": "CYCLE_REVIEW",
    "formal_proof_evidence": "FORMAL_PROOF_EVIDENCE",
}


def _yaml(path: Path) -> dict:
    yaml = pytest.importorskip("yaml")
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def _schema_version_const(schema_name: str) -> str:
    schema = json.loads((SCHEMAS / f"{schema_name}.schema.json").read_text(encoding="utf-8"))
    return schema["properties"]["schema_version"]["const"]


def test_versions_registry_exists_and_parses() -> None:
    registry = _yaml(VERSIONS)
    assert "contracts" in registry


@pytest.mark.parametrize("registry_key, schema_name", list(SCHEMA_KEY_MAP.items()))
def test_registry_version_matches_schema_const(registry_key: str, schema_name: str) -> None:
    registry = _yaml(VERSIONS)
    assert registry["contracts"][registry_key] == _schema_version_const(schema_name), (
        f"contracts/versions.yaml '{registry_key}' has drifted from "
        f"schemas/{schema_name}.schema.json schema_version"
    )


def test_compatibility_file_exists_and_parses() -> None:
    compat = _yaml(COMPAT)
    assert "skills_contract" in compat
    assert "compatible_runtimes" in compat


def test_compatibility_file_references_versions_yaml_instead_of_duplicating_literals() -> None:
    """Item 10 fix: a prior revision duplicated contract version literals in
    both contracts/versions.yaml and this file, and they drifted out of
    sync with each other within the same PR that introduced them. The fix
    is structural: this file must point at versions.yaml as the single
    source of truth and must NOT re-declare any of the per-contract
    version keys that live there."""
    compat = _yaml(COMPAT)
    contract = compat["skills_contract"]
    assert contract.get("contract_versions_ref") == "contracts/versions.yaml"
    duplicated_keys = set(SCHEMA_KEY_MAP) & set(contract)
    assert not duplicated_keys, f"skills_contract must not duplicate versions.yaml keys: {duplicated_keys}"
    # The referenced file must actually exist and parse.
    referenced = ROOT / contract["contract_versions_ref"]
    assert referenced.exists()
    _yaml(referenced)


def test_unverified_runtime_capability_is_not_reported_as_confirmed() -> None:
    """A runtime with verification_status != 'verified' must not claim a
    minimum_version, and every required_capability must be understood as
    unconfirmed rather than silently treated as supported."""
    compat = _yaml(COMPAT)
    for name, runtime in compat["compatible_runtimes"].items():
        if runtime.get("verification_status") != "verified":
            assert runtime.get("minimum_version") is None, (
                f"{name}: unverified runtime must not declare a minimum_version"
            )


def test_generated_copy_provenance_fields_declared() -> None:
    compat = _yaml(COMPAT)
    fields = compat["generated_copy_provenance_fields"]
    assert {"source_repository", "source_commit", "skill_contract_version"} <= set(fields)


def test_repository_version_is_referenced_not_duplicated():
    contract = _yaml(COMPAT)["skills_contract"]
    assert contract["repository_version_ref"] == "package.json#/version"
    assert "repository_version_line" not in contract
    assert json.loads((ROOT / "package.json").read_text())["version"]


# --- Runtime compatibility release verification (AVS-03) -------------------------

def _compat_validator():
    jsonschema = pytest.importorskip("jsonschema")
    schema = json.loads((SCHEMAS / "RUNTIME_COMPATIBILITY.schema.json").read_text(encoding="utf-8"))
    return jsonschema.Draft202012Validator(schema)


def _verified_runtime():
    return {"repository": "Agile-V/agentic_agile_v", "minimum_version": "1.2.3", "verification_status": "verified",
            "required_capabilities": ["fail_closed_gate_engine"], "notes": "x",
            "release_verification": {
                "runtime": {"id": "agentic_agile_v", "repository": "Agile-V/agentic_agile_v", "release": "v1.2.3",
                            "artifact_digest": "sha256:" + "a" * 64,
                            "compatibility_manifest_digest": "sha256:" + "b" * 64},
                "verified_against": {"contracts_commit": "c" * 40, "contract_versions_digest": "sha256:" + "d" * 64,
                                     "conformance_corpus_digest": "sha256:" + "e" * 64},
                "results": {"positive": 3, "rejected_as_expected": 20, "mismatches": 0, "skipped": 0},
                "status": "verified"}}


def _compat_with(runtime):
    compat = _yaml(COMPAT)
    compat["compatible_runtimes"]["agentic_agile_v"] = runtime
    return compat


def test_compatibility_file_validates_against_schema():
    assert not list(_compat_validator().iter_errors(_yaml(COMPAT)))


def test_verified_requires_immutable_release_identity():
    validator = _compat_validator()
    assert not list(validator.iter_errors(_compat_with(_verified_runtime())))
    branch = _verified_runtime()
    branch["release_verification"]["runtime"]["release"] = "feature/hardening"
    assert list(validator.iter_errors(_compat_with(branch)))
    no_record = _verified_runtime()
    del no_record["release_verification"]
    assert list(validator.iter_errors(_compat_with(no_record)))


@pytest.mark.parametrize("field, value", [("skipped", 1), ("mismatches", 1), ("positive", 0)])
def test_verified_cannot_have_skips_mismatches_or_no_positive(field, value):
    runtime = _verified_runtime()
    runtime["release_verification"]["results"][field] = value
    assert list(_compat_validator().iter_errors(_compat_with(runtime)))


def test_unverified_cannot_declare_minimum_version_schema():
    runtime = _verified_runtime()
    runtime["verification_status"] = "partial"
    assert list(_compat_validator().iter_errors(_compat_with(runtime)))


def _junit(tmp_path, cases):
    body = "".join(f'<testcase name="test_runtime_matches_reference[{name}]">{extra}</testcase>'
                   for name, extra in cases)
    path = tmp_path / "r.xml"
    path.write_text(f"<testsuites><testsuite>{body}</testsuite></testsuites>")
    return path


IDENTITY = {"id": "agentic_agile_v", "repository": "Agile-V/agentic_agile_v", "release": "v1.2.3",
            "artifact_digest": "sha256:" + "a" * 64, "compatibility_manifest_digest": "sha256:" + "b" * 64}


@pytest.mark.parametrize("cases, identity, expected", [
    ([("positive", ""), ("state", "")], IDENTITY, "verified"),
    ([("positive", ""), ("state", "<failure/>")], IDENTITY, "failed"),
    ([("positive", ""), ("state", "<skipped/>")], IDENTITY, "partial"),
    ([("positive", "<skipped/>"), ("state", "<skipped/>")], IDENTITY, "unverified"),
    ([("positive", ""), ("state", "")], dict(IDENTITY, release="main"), "unverified"),
    ([("positive", ""), ("state", "")], dict(IDENTITY, artifact_digest="abc"), "unverified"),
])
def test_record_status_is_conservative(tmp_path, cases, identity, expected):
    from tools.record_runtime_compatibility import build_record, validate_record
    record = build_record(junit=_junit(tmp_path, cases), runtime=identity, contracts_commit="c" * 40)
    assert record["status"] == expected
    if expected == "verified":
        assert validate_record(record) == []


def test_skipped_runs_are_reported_as_not_executed_in_ci_workflow():
    text = (ROOT / ".github/workflows/runtime-conformance.yml").read_text()
    assert "external runtime conformance: NOT EXECUTED" in text
    assert "workflow_dispatch" in text and "Verify artifact digest" in text
