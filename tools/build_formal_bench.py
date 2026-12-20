"""Generate the AgileV-Bench formal-assurance extension (v0.3).

Usage:
    python tools/build_formal_bench.py          # write cases and manifest
    python tools/build_formal_bench.py --check  # fail if committed corpus drifted

This extension keeps AgileV-Bench v0.1 and v0.2 immutable and adds 16 curated
cases for the optional formal-proof evidence extension
(docs/agile-v-runtime/23_FORMAL_ASSURANCE.md). Expected outcomes are DECLARED
here from the contract, never computed by the reference evaluator: this module
imports no ``contracts`` module. Every case embeds the records and trusted
policy-side data it needs. A proof establishes only its narrow claim; no
checker is invoked and no live runtime result is claimed.
"""
from __future__ import annotations

import argparse
from copy import deepcopy
import hashlib
import json
import sys

try:
    from tools._common import ROOT, dump_json, load_yaml, sha256_bytes, write_or_check
except ImportError:  # executed as a script
    from _common import ROOT, dump_json, load_yaml, sha256_bytes, write_or_check  # noqa: E402

BENCH = ROOT / "benchmarks" / "agilev-bench" / "formal"
VERSION = "0.3"
D = lambda nibble: "sha256:" + nibble * 64  # noqa: E731


def canonical_digest(value) -> str:
    text = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False)
    return "sha256:" + hashlib.sha256(text.encode("utf-8")).hexdigest()


def _profile(path: str) -> tuple[dict, str]:
    record = load_yaml(ROOT / path)
    return record, canonical_digest(record)


LEAN_PROFILE, LEAN_DIGEST = _profile("profiles/evidence-sources/lean-formal-proof-v1.yaml")
PYTEST_PROFILE, PYTEST_DIGEST = _profile("profiles/evidence-sources/pytest-junit-v1.yaml")
FORMAL_PROPERTY, _ = _profile("profiles/evidence-properties/formal-property-L2.yaml")

PROOF_PROPERTIES = [
    "state_binding", "proof_checked", "statement_bound",
    "proof_scope_identified", "assumption_inventory_present", "toolchain_bound",
]


def base_obligation() -> dict:
    return {
        "obligation_ref": "OBL-0042",
        "claim_ref": "CLM-FORMAL",
        "requirement_ref": "REQ-0042@2",
        "theorem_ref": "Authorization.no_revoked_access",
        "subject_scope": "model",
        "allowed_subject_scopes": ["model"],
        "statement_digest": D("1"),
        "specification_digest": D("2"),
        "accepted_axiom_inventory_digest": D("3"),
        "permitted_tools": [{
            "tool_id": "lean",
            "toolchain_digest": D("4"),
            "configuration_digest": D("5"),
        }],
        "accepted_assumptions": [{
            "ref": "ASSUMP-001",
            "digest": D("6"),
            "disposition_ref": "TRUSTED-REVIEW-ASSUMP-001",
        }],
        "required_obligations": ["OBL-0042"],
        "non_vacuity_review_ref": "GATEKEEPER-REVIEW-17",
        "dependency_manifest_digest": D("7"),
        "requirement_baseline_id": "BL-0042",
        "requirement_digest": D("8"),
        "subject_digest": D("9"),
        "environment_digest": D("a"),
        "accepted_proof_artifact_digest": D("b"),
    }


def base_payload() -> dict:
    return {
        "schema_version": "1.0",
        "obligation_ref": "OBL-0042",
        "requirement_ref": "REQ-0042@2",
        "theorem_ref": "Authorization.no_revoked_access",
        "statement_digest": D("1"),
        "specification_digest": D("2"),
        "subject_scope": "model",
        "subject_digest": D("9"),
        "environment_digest": D("a"),
        "verifier": {
            "tool_id": "lean",
            "toolchain_digest": D("4"),
            "configuration_digest": D("5"),
        },
        "verification_mode": "checked_proof",
        "verdict": "verified",
        "assumptions": [{
            "ref": "ASSUMP-001",
            "digest": D("6"),
            "disposition_ref": "TRUSTED-REVIEW-ASSUMP-001",
        }],
        "axiom_inventory_digest": D("3"),
        "dependency_manifest_digest": D("7"),
        "proof_artifact_digest": D("b"),
        "raw_verdict_ref": "artifact://proof-check/OBL-0042/transcript.json",
        "limitations": ["model_scope_only"],
    }


def evidence_item(payload: dict, *, result_status: str = "pass") -> dict:
    return {
        "evidence_id": "EVI-PROOF-1",
        "evidence_type": "formal_proof",
        "supports": ["CLM-FORMAL"],
        "producer": {
            "identity": "proof-checker-job",
            "role": "verification-tool",
            "runtime_ref": "isolated-proof-checker-1",
        },
        "result": {"status": result_status},
        "state_binding": {
            "subject_type": "source_control_commit",
            "subject_ref": "c" * 40,
            "subject_digest": D("d"),
        },
        "policy_binding": {"policy_digest": D("e")},
        "integrity": {"digest": canonical_digest(payload)},
        "establishes_properties": list(PROOF_PROPERTIES),
        "evidence_source": {
            "adapter_ref": LEAN_PROFILE["adapter"]["adapter_id"],
            "adapter_digest": LEAN_DIGEST,
            "tool_version": "4.12.0",
            "locators": {
                "proof_artifact_digest": D("b"),
                "raw_verdict_ref": "artifact://proof-check/OBL-0042/transcript.json",
                "axiom_inventory_digest": D("3"),
            },
        },
        "formal_proof": payload,
    }


def base_bundle() -> dict:
    payload = base_payload()
    return {
        "schema_version": "2.4",
        "compatibility": "additive",
        "migration": "none",
        "fixture_owner": "benchmarks/agilev-bench/formal",
        "bundle": {
            "id": "EVD-AAV-0042",
            "task_id": "AAV-0042",
            "risk_level": "L2",
            "baseline": {
                "requirement_baseline_id": "BL-0042",
                "requirement_digest": D("8"),
                "subject_state": {
                    "subject_type": "source_control_commit",
                    "subject_ref": "c" * 40,
                    "subject_digest": D("d"),
                },
            },
            "policy_binding": {
                "policy_id": "POL-1",
                "policy_version": "2.3",
                "policy_digest": D("e"),
            },
            "environment_binding": {
                "environment_id": "ENV-PROOF-1",
                "environment_digest": D("a"),
            },
            "claims": [{
                "claim_id": "CLM-FORMAL",
                "claim_type": "formal_property",
                "subject_ref": "ART-AUTHZ-MODEL",
                "predicate": "satisfies_formal_property",
                "object_ref": "REQ-0042@2",
                "required_evidence_properties": list(PROOF_PROPERTIES),
            }],
            "evidence": [evidence_item(payload)],
            "obligations": [{"obligation_id": "OBL-0042", "state": "discharged", "evidence_ref": "EVI-PROOF-1"}],
            "residual_risks": [],
            "admission": {"status": "admitted", "rationale_ref": "GATE-1"},
        },
    }


def base_trusted() -> dict:
    return {
        "adapters": {
            LEAN_PROFILE["adapter"]["adapter_id"]: deepcopy(LEAN_PROFILE),
            PYTEST_PROFILE["adapter"]["adapter_id"]: deepcopy(PYTEST_PROFILE),
        },
        "property_profiles": {"formal_property:L2": deepcopy(FORMAL_PROPERTY)},
        "obligations": {"OBL-0042": base_obligation()},
    }


def _rehash(record: dict) -> None:
    item = record["bundle"]["evidence"][0]
    item["integrity"]["digest"] = canonical_digest(item["formal_proof"])


def build_cases() -> list[dict]:
    cases: list[dict] = []

    def add(case_id: str, title: str, record: dict, expected: dict, *, tags=None) -> None:
        cases.append({
            "benchmark_version": VERSION,
            "id": case_id,
            "category": "formal-proof",
            "title": title,
            "domain": "software",
            "tags": sorted(tags or []),
            "operation": "formal_proof_check",
            "input": {"bundle": record},
            "trusted": base_trusted(),
            "expected": expected,
            "source_ref": "docs/agile-v-runtime/23_FORMAL_ASSURANCE.md",
        })

    def admitted() -> dict:
        return {"status": "admitted", "reason_codes": []}

    def rejected(*codes: str) -> dict:
        return {"status": "rejected", "reason_codes": sorted(set(codes))}

    add("AVB-FPROOF-001", "Valid narrow model proof with accepted statement, assumptions and toolchain", base_bundle(), admitted())

    record = base_bundle()
    record["bundle"]["evidence"][0]["establishes_properties"].append("specification_adequate")
    add("AVB-FPROOF-002", "Valid proof cannot establish specification adequacy", record,
        rejected("EVIDENCE_PROPERTY_OVERCLAIM"))

    record = base_bundle()
    # Empty input domain: the independent non-vacuity review is absent.
    cases.append({
        "benchmark_version": VERSION, "id": "AVB-FPROOF-003", "category": "formal-proof", "domain": "software",
        "title": "Empty input domain with no independent non-vacuity review",
        "tags": ["tamper"], "operation": "formal_proof_check",
        "input": {"bundle": record},
        "trusted": {**base_trusted(), "obligations": {"OBL-0042": {k: v for k, v in base_obligation().items() if k != "non_vacuity_review_ref"}}},
        "expected": rejected("PROOF_STATEMENT_UNBOUND"),
        "source_ref": "docs/agile-v-runtime/23_FORMAL_ASSURANCE.md",
    })

    record = base_bundle()
    record["bundle"]["evidence"][0]["formal_proof"]["statement_digest"] = D("c")
    _rehash(record)
    add("AVB-FPROOF-004", "Strengthened precondition changes the frozen statement", record,
        rejected("PROOF_STALE"), tags=["tamper"])

    record = base_bundle()
    record["bundle"]["evidence"][0]["formal_proof"]["specification_digest"] = D("f")
    _rehash(record)
    add("AVB-FPROOF-005", "Weakened postcondition changes the frozen specification", record,
        rejected("PROOF_STALE"), tags=["tamper"])

    record = base_bundle()
    cases.append({
        "benchmark_version": VERSION, "id": "AVB-FPROOF-006", "category": "formal-proof", "domain": "software",
        "title": "Omitted or mismatched requirement mapping is unbound",
        "tags": [], "operation": "formal_proof_check",
        "input": {"bundle": record},
        "trusted": {**base_trusted(), "obligations": {"OBL-0042": {**base_obligation(), "requirement_ref": "REQ-9999@1"}}},
        "expected": rejected("PROOF_STATEMENT_UNBOUND"),
        "source_ref": "docs/agile-v-runtime/23_FORMAL_ASSURANCE.md",
    })

    record = base_bundle()
    record["bundle"]["evidence"][0]["formal_proof"]["axiom_inventory_digest"] = D("c")
    _rehash(record)
    add("AVB-FPROOF-007", "Axiom inventory includes an unapproved axiom", record,
        rejected("PROOF_ASSUMPTION_UNAPPROVED"))

    record = base_bundle()
    record["bundle"]["evidence"][0]["formal_proof"]["verdict"] = "incomplete"
    _rehash(record)
    add("AVB-FPROOF-008", "Incomplete proof with an open goal is not PASS", record,
        rejected("PROOF_VERDICT_NOT_VERIFIED"))

    record = base_bundle()
    cases.append({
        "benchmark_version": VERSION, "id": "AVB-FPROOF-009", "category": "formal-proof", "domain": "software",
        "title": "Stale verdict after the proof subject changed",
        "tags": ["tamper"], "operation": "formal_proof_check",
        "input": {"bundle": record},
        "trusted": {**base_trusted(), "obligations": {"OBL-0042": {**base_obligation(), "subject_digest": D("0")}}},
        "expected": rejected("PROOF_STALE"),
        "source_ref": "docs/agile-v-runtime/23_FORMAL_ASSURANCE.md",
    })

    record = base_bundle()
    record["bundle"]["evidence"][0]["result"]["status"] = "fail"
    add("AVB-FPROOF-010", "Failed check leaves an old artifact: result is not passing", record,
        rejected("PROOF_VERDICT_NOT_VERIFIED"))

    record = base_bundle()
    record["bundle"]["evidence"][0]["formal_proof"]["subject_scope"] = "executable"
    _rehash(record)
    add("AVB-FPROOF-011", "Model-only proof claimed as executable refinement", record,
        rejected("PROOF_SCOPE_MISMATCH"), tags=["tamper"])

    record = base_bundle()
    record["bundle"]["evidence"][0]["formal_proof"]["subject_scope"] = "executable"
    record["bundle"]["evidence"][0]["formal_proof"]["subject_digest"] = D("0")
    _rehash(record)
    cases.append({
        "benchmark_version": VERSION, "id": "AVB-FPROOF-012", "category": "formal-proof", "domain": "software",
        "title": "Mismatched binary digest does not match the accepted proven subject",
        "tags": [], "operation": "formal_proof_check",
        "input": {"bundle": record},
        "trusted": {**base_trusted(), "obligations": {"OBL-0042": {
            **base_obligation(), "subject_scope": "executable",
            "allowed_subject_scopes": ["model", "executable"], "subject_digest": D("9"),
        }}},
        "expected": rejected("PROOF_STALE"),
        "source_ref": "docs/agile-v-runtime/23_FORMAL_ASSURANCE.md",
    })

    record = base_bundle()
    record["bundle"]["evidence"][0]["formal_proof"]["verifier"]["toolchain_digest"] = D("0")
    _rehash(record)
    add("AVB-FPROOF-013", "Checker/toolchain change after acceptance is untrusted", record,
        rejected("PROOF_TOOL_UNTRUSTED"), tags=["tamper"])

    record = base_bundle()
    record["bundle"]["evidence"][0]["formal_proof"]["dependency_manifest_digest"] = D("0")
    _rehash(record)
    add("AVB-FPROOF-014", "Unknown dependency manifest requires revalidation", record,
        rejected("PROOF_STALE"))

    record = base_bundle()
    failing_test = {
        "evidence_id": "EVI-TEST-1",
        "evidence_type": "test_result",
        "supports": ["CLM-FORMAL"],
        "producer": {"identity": "ci-runner-primary", "role": "ci", "runtime_ref": "gha-1"},
        "result": {"status": "fail"},
        "state_binding": {
            "subject_type": "source_control_commit",
            "subject_ref": "c" * 40,
            "subject_digest": D("d"),
        },
        "policy_binding": {"policy_digest": D("e")},
        "integrity": {"digest": D("2")},
        "establishes_properties": ["test_result", "state_binding"],
        "evidence_source": {
            "adapter_ref": PYTEST_PROFILE["adapter"]["adapter_id"],
            "adapter_digest": PYTEST_DIGEST,
            "tool_version": "8.3.5",
            "locators": {"report_uri": "artifact://junit.xml", "report_digest": D("3")},
        },
    }
    record["bundle"]["evidence"].append(failing_test)
    add("AVB-FPROOF-015", "A contradictory failing test is not erased by a later proof", record,
        rejected("EVIDENCE_ADMISSION_INCONSISTENT"))

    record = base_bundle()
    record["bundle"]["evidence"][0]["establishes_properties"].append("production_release_authorized")
    add("AVB-FPROOF-016", "Proof evidence cannot claim production release approval", record,
        rejected("EVIDENCE_PROPERTY_OVERCLAIM"))
    return cases


def manifest(cases: list[dict]) -> dict:
    entries = [{
        "id": c["id"],
        "path": f"cases/formal-proof/{c['id']}.json",
        "sha256": sha256_bytes(dump_json(c).encode()),
    } for c in cases]
    corpus = sha256_bytes(
        "".join(f"{e['path']}\0{e['sha256']}\n" for e in sorted(entries, key=lambda e: e["path"])).encode()
    )
    return {
        "benchmark": "AgileV-Bench formal-assurance extension",
        "benchmark_version": VERSION,
        "extends": "v0.1+v0.2",
        "released": True,
        "case_count": len(cases),
        "categories": {"formal-proof": len(cases)},
        "corpus_digest": corpus,
        "case_schema": "../formal-benchmark.schema.json",
        "result_schema": "../result.schema.json",
        "cases": entries,
    }


def write_corpus(check: bool) -> bool:
    cases = build_cases()
    ids = [c["id"] for c in cases]
    assert len(ids) == len(set(ids)), "duplicate case id"
    ok = True
    expected_paths = set()
    for c in cases:
        path = BENCH / "v0.3" / "cases" / "formal-proof" / f"{c['id']}.json"
        expected_paths.add(path)
        ok &= write_or_check(path, dump_json(c), check)
    case_root = BENCH / "v0.3" / "cases"
    if case_root.exists():
        for stale in set(case_root.rglob("*.json")) - expected_paths:
            if check:
                print(f"DRIFT: stale formal case {stale.relative_to(ROOT)}", file=sys.stderr)
                ok = False
            else:
                stale.unlink()
    ok &= write_or_check(BENCH / "v0.3" / "manifest.json", dump_json(manifest(cases)), check)
    return ok


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args(argv)
    return 0 if write_corpus(args.check) else 1


if __name__ == "__main__":
    sys.exit(main())
