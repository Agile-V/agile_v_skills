"""Formal assurance extension (contract 23): schema, profiles and admission semantics.

Reference-semantics tests with synthetic trusted providers. They do not invoke
Lean or Rattle, do not establish runtime conformance, and do not claim that a
proof makes an implementation correct.
"""
from __future__ import annotations

from copy import deepcopy
import hashlib
import json
from pathlib import Path

import pytest
import yaml
from jsonschema import Draft202012Validator, FormatChecker

from contracts import semantics as s
from contracts.semantics import EvidenceAdapterRegistry, evaluate_evidence_bundle, evaluate_evidence_bundle_against_registry
from registry_support import REGISTRY
from tools._common import load_json

ROOT = Path(__file__).resolve().parents[1]
SCHEMA = ROOT / "schemas" / "FORMAL_PROOF_EVIDENCE.schema.json"
FIXTURE = ROOT / "tests" / "fixtures" / "formal"
LEAN = "EAD-lean-formal-proof-v1"
RATTLE = "EAD-rattle-experimental-v1"
D = lambda ch: "sha256:" + ch * 64  # noqa: E731


def digest(value) -> str:
    text = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False)
    return "sha256:" + hashlib.sha256(text.encode("utf-8")).hexdigest()


def fixture(name: str) -> dict:
    return load_json(FIXTURE / f"{name}.json")


def validator():
    schema = load_json(SCHEMA)
    Draft202012Validator.check_schema(schema)
    return Draft202012Validator(schema, format_checker=FormatChecker())


def profile(ref: str) -> dict:
    entry = next(e for e in REGISTRY.catalog["adapters"] if e["adapter_id"] == ref and not e["historical"])
    return REGISTRY.resolve_snapshot(ref, entry["profile_digest"])


def adapter(ref):
    return profile(ref) if ref == LEAN else None


def property_profile(claim_type, risk_level):
    return REGISTRY.resolve_property_profile(claim_type, risk_level)


def obligation(ref):
    data = fixture("obligation.positive")
    return data if ref == "OBL-0042" else None


def evaluate(instance, **overrides):
    args = dict(resolve_adapter=adapter, resolve_property_profile=property_profile,
                resolve_formal_obligation=obligation)
    args.update(overrides)
    return evaluate_evidence_bundle(instance, **args)


def codes(result):
    return {f["code"] for f in result["findings"]}


def test_formal_schema_is_valid_draft_2020_12() -> None:
    validator()


def test_formal_payload_fixture_is_schema_valid() -> None:
    instance = fixture("payload.positive")
    assert not list(validator().iter_errors(instance))


@pytest.mark.parametrize("mutate", [
    pytest.param(lambda p: p.pop("statement_digest"), id="missing-statement-digest"),
    pytest.param(lambda p: p.update(subject_scope="binary"), id="unknown-scope"),
    pytest.param(lambda p: p.update(verdx="verified"), id="typo-extra-field"),
    pytest.param(lambda p: p["verifier"].update(tool_id=""), id="empty-tool"),
    pytest.param(lambda p: p["assumptions"][0].pop("disposition_ref"), id="assumption-without-disposition"),
    pytest.param(lambda p: p.update(verification_mode="guess"), id="invalid-mode"),
])
def test_formal_payload_schema_rejects_malformed(mutate) -> None:
    payload = deepcopy(fixture("payload.positive"))
    mutate(payload)
    assert list(validator().iter_errors(payload))


def test_registry_exposes_formal_profiles_and_never_admits_rattle_by_id() -> None:
    active = {a["adapter_id"]: a for a in REGISTRY.catalog["adapters"] if not a["historical"]}
    assert active[LEAN]["status"] == "candidate"
    assert active[RATTLE]["status"] == "experimental"
    assert REGISTRY.resolve_adapter(LEAN)["adapter"]["evidence_type"] == "formal_proof"
    assert REGISTRY.resolve_adapter(RATTLE) is None
    assert REGISTRY.resolve_adapter(LEAN)["adapter"]["may_not_establish"]
    for level in ("L2", "L3", "L4"):
        found = REGISTRY.resolve_property_profile("formal_property", level)
        assert found and found["profile"]["risk_level"] == level
        assert s.FORMAL_PROOF_PROPERTIES <= set(found["profile"]["required_properties"])


@pytest.mark.parametrize("ref", [LEAN, RATTLE])
def test_proof_source_profile_never_establishes_authority_or_semantic_correctness(ref) -> None:
    adapter_profile = profile(ref)["adapter"]
    forbidden = {"human_authority", "organizational_independence", "intended_use_validation",
                 "regulatory_compliance", "independent_verification", "semantic_correctness",
                 "specification_adequate", "assumptions_accepted", "physical_safety",
                 "production_release_authorized", "executable_refinement", "model_correctness"}
    assert forbidden <= set(adapter_profile["may_not_establish"])
    assert not forbidden & set(adapter_profile["may_establish"])


def test_valid_narrow_proof_is_admitted() -> None:
    result = evaluate(fixture("bundle.positive"))
    assert result == {"status": "admitted", "findings": []}


def test_valid_proof_admitted_through_registry_entrypoint() -> None:
    result = evaluate_evidence_bundle_against_registry(
        fixture("bundle.positive"), REGISTRY, resolve_formal_obligation=obligation,
    )
    assert result == {"status": "admitted", "findings": []}


def test_missing_obligation_resolver_fails_closed() -> None:
    result = evaluate(fixture("bundle.positive"), resolve_formal_obligation=None)
    assert result["status"] == "rejected"
    assert "PROOF_STATEMENT_UNBOUND" in codes(result)


def test_unknown_obligation_is_unbound() -> None:
    result = evaluate(fixture("bundle.positive"), resolve_formal_obligation=lambda ref: None)
    assert "PROOF_STATEMENT_UNBOUND" in codes(result)


def test_payload_integrity_is_recomputed() -> None:
    bundle = fixture("bundle.positive")
    bundle["bundle"]["evidence"][0]["integrity"]["digest"] = D("0")
    result = evaluate(bundle)
    assert result["status"] == "rejected"
    assert "PROOF_INTEGRITY_MISMATCH" in codes(result)


def test_unsupported_mode_and_non_verified_verdict_are_rejected() -> None:
    for change, code in (
        ({"verification_mode": "unproved"}, "PROOF_MODE_UNSUPPORTED"),
        ({"verification_mode": "dev"}, "PROOF_MODE_UNSUPPORTED"),
        ({"verification_mode": "solver"}, "PROOF_MODE_UNSUPPORTED"),
        ({"verdict": "incomplete"}, "PROOF_VERDICT_NOT_VERIFIED"),
        ({"verdict": "failed"}, "PROOF_VERDICT_NOT_VERIFIED"),
        ({"verdict": "error"}, "PROOF_VERDICT_NOT_VERIFIED"),
        ({"verdict": "unknown"}, "PROOF_VERDICT_NOT_VERIFIED"),
    ):
        bundle = fixture("bundle.positive")
        item = bundle["bundle"]["evidence"][0]
        item["formal_proof"].update(change)
        item["integrity"]["digest"] = digest(item["formal_proof"])
        result = evaluate(bundle)
        assert result["status"] == "rejected" and code in codes(result), change


def test_non_pass_result_status_is_rejected() -> None:
    bundle = fixture("bundle.positive")
    bundle["bundle"]["evidence"][0]["result"]["status"] = "fail"
    assert "PROOF_VERDICT_NOT_VERIFIED" in codes(evaluate(bundle))


def test_rattle_research_tool_is_never_admitted_even_with_green_verdict() -> None:
    bundle = fixture("bundle.positive")
    item = bundle["bundle"]["evidence"][0]
    item["evidence_source"]["adapter_ref"] = RATTLE
    item["evidence_source"]["adapter_digest"] = next(
        e["profile_digest"] for e in REGISTRY.catalog["adapters"] if e["adapter_id"] == RATTLE)
    item["evidence_source"]["locators"]["proof_artifact_digest"] = item["formal_proof"]["proof_artifact_digest"]
    item["formal_proof"]["verifier"]["tool_id"] = "rattle"
    item["integrity"]["digest"] = digest(item["formal_proof"])
    accepted = fixture("obligation.positive")
    accepted["permitted_tools"].append({**accepted["permitted_tools"][0], "tool_id": "rattle"})
    result = evaluate(bundle, resolve_formal_obligation=lambda ref: accepted)
    assert result["status"] == "rejected"
    assert "PROOF_TOOL_UNTRUSTED" in codes(result)
    assert "EVIDENCE_SOURCE_UNRESOLVED" in codes(result)


def test_experimental_profile_never_admitted_via_registry_snapshot_resolver() -> None:
    snapshot = profile(RATTLE)
    bundle = fixture("bundle.positive")
    item = bundle["bundle"]["evidence"][0]
    item["evidence_source"]["adapter_ref"] = RATTLE
    item["evidence_source"]["adapter_digest"] = next(
        e["profile_digest"] for e in REGISTRY.catalog["adapters"] if e["adapter_id"] == RATTLE)
    item["formal_proof"]["verifier"]["tool_id"] = "rattle"
    item["integrity"]["digest"] = digest(item["formal_proof"])
    accepted = fixture("obligation.positive")
    accepted["permitted_tools"].append({**accepted["permitted_tools"][0], "tool_id": "rattle"})
    result = evaluate(bundle, resolve_adapter=lambda ref: snapshot if ref == RATTLE else None,
                      resolve_formal_obligation=lambda ref: accepted)
    assert "PROOF_TOOL_UNTRUSTED" in codes(result)


@pytest.mark.parametrize("change, code", [
    ({"statement_digest": D("c")}, "PROOF_STALE"),
    ({"specification_digest": D("f")}, "PROOF_STALE"),
    ({"subject_digest": D("0")}, "PROOF_STALE"),
    ({"environment_digest": D("0")}, "PROOF_STALE"),
    ({"dependency_manifest_digest": D("0")}, "PROOF_STALE"),
    ({"subject_scope": "source"}, "PROOF_SCOPE_MISMATCH"),
    ({"proof_artifact_digest": D("0")}, "PROOF_STALE"),
])
def test_drifted_bindings_and_scope_overclaim_are_rejected(change, code) -> None:
    bundle = fixture("bundle.positive")
    item = bundle["bundle"]["evidence"][0]
    item["formal_proof"].update(change)
    item["integrity"]["digest"] = digest(item["formal_proof"])
    if "proof_artifact_digest" in change:
        item["evidence_source"]["locators"]["proof_artifact_digest"] = change["proof_artifact_digest"]
    result = evaluate(bundle)
    assert result["status"] == "rejected" and code in codes(result), (change, result)


def test_obligation_mapping_mismatch_is_unbound() -> None:
    accepted = fixture("obligation.positive")
    accepted["requirement_ref"] = "REQ-9999@1"
    result = evaluate(fixture("bundle.positive"), resolve_formal_obligation=lambda ref: accepted)
    assert "PROOF_STATEMENT_UNBOUND" in codes(result)


@pytest.mark.parametrize("mutate, code", [
    (lambda o: o.pop("non_vacuity_review_ref"), "PROOF_STATEMENT_UNBOUND"),
    (lambda o: o.update(claim_ref="CLM-OTHER"), "PROOF_STATEMENT_UNBOUND"),
    (lambda o: o.update(theorem_ref="Other.theorem"), "PROOF_STATEMENT_UNBOUND"),
    (lambda o: o.update(required_obligations=["OBL-0042", "OBL-0099"]), "PROOF_OPEN_OBLIGATIONS"),
    (lambda o: o.update(accepted_axiom_inventory_digest=D("0")), "PROOF_ASSUMPTION_UNAPPROVED"),
    (lambda o: o.update(accepted_assumptions=[]), "PROOF_ASSUMPTION_UNAPPROVED"),
    (lambda o: o.update(permitted_tools=[]), "PROOF_STATEMENT_UNBOUND"),
])
def test_obligation_and_assumption_failures_are_rejected(mutate, code) -> None:
    accepted = fixture("obligation.positive")
    mutate(accepted)
    result = evaluate(fixture("bundle.positive"), resolve_formal_obligation=lambda ref: accepted)
    assert result["status"] == "rejected" and code in codes(result), (accepted, result)


def test_unapproved_assumption_disposition_is_rejected() -> None:
    bundle = fixture("bundle.positive")
    item = bundle["bundle"]["evidence"][0]
    item["formal_proof"]["assumptions"][0]["disposition_ref"] = "UNREVIEWED-ASSUMPTION"
    item["integrity"]["digest"] = digest(item["formal_proof"])
    assert "PROOF_ASSUMPTION_UNAPPROVED" in codes(evaluate(bundle))


def test_toolchain_or_configuration_change_is_untrusted() -> None:
    for field in ("toolchain_digest", "configuration_digest"):
        bundle = fixture("bundle.positive")
        item = bundle["bundle"]["evidence"][0]
        item["formal_proof"]["verifier"][field] = D("0")
        item["integrity"]["digest"] = digest(item["formal_proof"])
        result = evaluate(bundle)
        assert "PROOF_TOOL_UNTRUSTED" in codes(result)
    bundle = fixture("bundle.positive")
    item = bundle["bundle"]["evidence"][0]
    item["formal_proof"]["verifier"]["tool_id"] = "untrusted-checker"
    item["integrity"]["digest"] = digest(item["formal_proof"])
    assert "PROOF_TOOL_UNTRUSTED" in codes(evaluate(bundle))


def test_claim_explicit_formal_obligation_metadata_is_checked() -> None:
    bundle = fixture("bundle.positive")
    bundle["bundle"]["claims"][0]["formal_obligation"] = {
        "obligation_ref": "OBL-9999", "required_subject_scopes": ["model"],
    }
    assert "PROOF_STATEMENT_UNBOUND" in codes(evaluate(bundle))
    bundle = fixture("bundle.positive")
    bundle["bundle"]["claims"][0]["formal_obligation"] = {
        "obligation_ref": "OBL-0042", "required_subject_scopes": ["executable"],
    }
    assert "PROOF_SCOPE_MISMATCH" in codes(evaluate(bundle))


def test_unrelated_claim_support_is_a_scope_mismatch() -> None:
    bundle = fixture("bundle.positive")
    bundle["bundle"]["claims"].append({
        **bundle["bundle"]["claims"][0], "claim_id": "CLM-OTHER", "claim_type": "requirement_satisfaction",
        "object_ref": "REQ-9999@1", "required_evidence_properties": ["test_result"],
    })
    bundle["bundle"]["evidence"][0]["supports"].append("CLM-OTHER")
    result = evaluate(bundle)
    assert "PROOF_SCOPE_MISMATCH" in codes(result)


def test_open_obligation_blocks_proof_evidence() -> None:
    bundle = fixture("bundle.positive")
    bundle["bundle"]["obligations"][0]["state"] = "pending"
    result = evaluate(bundle)
    assert "PROOF_OPEN_OBLIGATIONS" in codes(result)


@pytest.mark.parametrize("property_name", sorted(s.FORMAL_PROOF_FORBIDDEN_PROPERTIES))
def test_forbidden_proof_properties_are_overclaims(property_name) -> None:
    bundle = fixture("bundle.positive")
    bundle["bundle"]["evidence"][0]["establishes_properties"].append(property_name)
    result = evaluate(bundle)
    assert "EVIDENCE_PROPERTY_OVERCLAIM" in codes(result)


@pytest.mark.parametrize("claim_type, level", [("formal_property", "L2"), ("formal_property", "L3"), ("formal_property", "L4")])
def test_formal_property_profiles_cover_all_proof_properties(claim_type, level) -> None:
    bundle = fixture("bundle.positive")
    bundle["bundle"]["risk_level"] = level
    result = evaluate(bundle)
    assert result == {"status": "admitted", "findings": []}


def test_proof_does_not_mask_contradictory_test_failure() -> None:
    bundle = fixture("bundle.positive")
    failing = deepcopy(fixture("bundle.positive")["bundle"]["evidence"][0])
    failing.update(evidence_id="EVI-TEST-1", evidence_type="test_result", result={"status": "fail"},
                   establishes_properties=["test_result", "state_binding"])
    del failing["formal_proof"]
    failing["integrity"]["digest"] = D("2")
    failing["evidence_source"] = {
        "adapter_ref": "EAD-pytest-junit-v1",
        "adapter_digest": next(e["profile_digest"] for e in REGISTRY.catalog["adapters"]
                               if e["adapter_id"] == "EAD-pytest-junit-v1"),
        "tool_version": "8.3.5",
        "locators": {"report_uri": "artifact://junit.xml", "report_digest": D("3")},
    }
    bundle["bundle"]["evidence"].append(failing)

    def with_pytest(ref):
        if ref == LEAN:
            return profile(LEAN)
        if ref == "EAD-pytest-junit-v1":
            return profile("EAD-pytest-junit-v1")
        return None
    result = evaluate(bundle, resolve_adapter=with_pytest)
    assert result["status"] == "rejected"
    assert "EVIDENCE_ADMISSION_INCONSISTENT" in codes(result)


def test_authorize_gate_transition_passes_formal_obligation_resolver() -> None:
    gate = load_json(ROOT / "tests" / "fixtures" / "schemas" / "gate_receipt.positive.json")
    bundle = fixture("bundle.positive")
    result = s.authorize_gate_transition(
        gate, bundle,
        resolve_exception=lambda ref: None,
        resolve_approval=lambda ref: None,
        now=None,
        resolve_adapter=adapter,
        resolve_property_profile=property_profile,
        resolve_formal_obligation=obligation,
    )
    assert "PROOF_STATEMENT_UNBOUND" not in codes(result)
    assert "PROOF_STALE" not in codes(result)


def test_contract_document_states_scope_and_non_claims() -> None:
    text = (ROOT / "docs" / "agile-v-runtime" / "23_FORMAL_ASSURANCE.md").read_text(encoding="utf-8")
    assert "**Contract version: 1.0.**" in text
    for code in ("PROOF_SCOPE_MISMATCH", "PROOF_STALE", "PROOF_ASSUMPTION_UNAPPROVED",
                 "PROOF_STATEMENT_UNBOUND", "PROOF_TOOL_UNTRUSTED", "PROOF_OPEN_OBLIGATIONS"):
        assert code in text
    assert "does not ship a Lean or Rattle checker adapter" in text
    assert "No\nclaim is made that Python is verified" in text or "No claim is made that Python is verified" in text


def test_requirement_record_carries_optional_formal_reference_as_profile_metadata():
    requirement = load_json(ROOT / "tests" / "fixtures" / "schemas" / "requirements_v2.positive.json")
    requirement["requirements"][0]["profile_specific"] = {
        "formal_obligation": {
            "obligation_ref": "OBL-0042",
            "theorem_ref": "Authorization.no_revoked_access",
            "specification_digest": D("2"),
        }
    }
    schema = load_json(ROOT / "schemas" / "REQUIREMENTS.v2.schema.json")
    assert not list(Draft202012Validator(schema).iter_errors(requirement))


def test_formal_revalidation_triggers_and_aibom_boundary_are_documented():
    policy = yaml.safe_load((ROOT / "templates" / "AI_BOM_POLICY.yaml").read_text(encoding="utf-8"))
    for trigger in ("proof_checker_changed", "proof_statement_changed",
                    "proof_assumption_changed", "proof_dependency_changed"):
        assert trigger in policy["revalidation_triggers"]
    triggers = (ROOT / "docs" / "ai-bom-revalidation-triggers.md").read_text(encoding="utf-8")
    assert "proof_checker_changed" in triggers
    assert "does **not** trigger revalidation" in triggers
    aibom = (ROOT / "skills" / "agile-v-aibom" / "SKILL.md").read_text(encoding="utf-8")
    assert "proof-generator and checker identity" in aibom
    text = (ROOT / "docs" / "agile-v-runtime" / "23_FORMAL_ASSURANCE.md").read_text(encoding="utf-8")
    assert "Adapter **not implemented here**" in text
    assert "not yet checked or published" in text
    assert "INV-1" in text and "INV-6" in text


def test_changing_proof_checker_is_a_tool_revalidation_change():
    baseline = yaml.safe_load((ROOT / "tests" / "aibom" / "valid_ai_run_manifest_v02.yaml").read_text(encoding="utf-8"))
    current = deepcopy(baseline)
    baseline["tools"] = [{"name": "proof-checker", "type": "other", "version": "1.0", "allowed": True,
                          "used": True, "confidence": "declared"}]
    current["tools"] = [{"name": "proof-checker", "type": "other", "version": "1.1", "allowed": True,
                         "used": True, "confidence": "declared"}]
    changes = s.ai_bom_diff(baseline, current)
    assert changes == [{"kind": "tool", "ref": "tool:proof-checker", "change": "modified",
                        "ai_component": "tool"}]
