"""Generate the AgileV-Bench workflow-conformance extension (v0.2).

Usage:
    python tools/build_workflow_bench.py          # write cases and manifest
    python tools/build_workflow_bench.py --check  # fail if the committed corpus drifted

This is a versioned extension of AgileV-Bench, not a second benchmark name.
It keeps v0.1 immutable and adds self-contained cases for the normal delivery
contracts: scoped requirements, execution plans, Definition of Done,
stage-aware trace, workflow status, operational acceptance and cycle review.

Expected outcomes are DECLARED here, not computed by the reference evaluator.
`tests/test_workflow_bench.py` checks that `contracts.workflow` reproduces
them. Every case embeds all records and trusted data it needs.
"""
from __future__ import annotations

import argparse
from copy import deepcopy
import sys

try:
    from tools._common import ROOT, dump_json, load_json, sha256_bytes, write_or_check
except ImportError:  # executed as a script
    from _common import ROOT, dump_json, load_json, sha256_bytes, write_or_check  # noqa: E402

BENCH = ROOT / "benchmarks" / "agilev-bench" / "workflow"
VERSION = "0.2"
FIXTURES = ROOT / "tests" / "fixtures" / "schemas"
TRACE_FIXTURES = ROOT / "tests" / "fixtures" / "trace"


def fx(name: str) -> dict:
    return load_json(FIXTURES / f"{name}.json")


def trace_fx(name: str) -> dict:
    return load_json(TRACE_FIXTURES / f"{name}.json")


def case(case_id, category, title, domain, operation, input_data, expected, *, trusted=None, tags=None, source_ref=""):
    return {
        "benchmark_version": VERSION,
        "id": case_id,
        "category": category,
        "title": title,
        "domain": domain,
        "tags": tags or [],
        "operation": operation,
        "input": input_data,
        "trusted": trusted or {},
        "expected": expected,
        "source_ref": source_ref,
    }


def _pcb_record():
    return {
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


def _firmware_record():
    return {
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


def build_cases() -> list[dict]:
    cases: list[dict] = []
    req = fx("requirements_v2.positive")
    cases.append(case(
        "AVB-WFREQ-001", "workflow-requirements",
        "Scoped requirements envelope with explicit non-goals and negative acceptance",
        "software", "requirements_lint", {"requirements": deepcopy(req)},
        {"status": "admitted", "reason_codes": []},
        source_ref="tests/fixtures/schemas/requirements_v2.positive.json",
    ))
    missing = deepcopy(req)
    del missing["scope"]["non_goals"]
    cases.append(case(
        "AVB-WFREQ-002", "workflow-requirements",
        "Missing non-goals is a scope error, not an implicit waiver",
        "software", "requirements_lint", {"requirements": missing},
        {"status": "rejected", "reason_codes": ["SCOPE_NON_GOALS_MISSING"]},
        source_ref="tests/fixtures/schemas/requirements_v2.positive.json",
    ))
    placeholder = deepcopy(req)
    placeholder["requirements"][0]["statement"] = "slugify shall preserve TBD behavior."
    duplicate = deepcopy(placeholder["requirements"][0])
    duplicate["revision"] = "3"
    placeholder["requirements"].append(duplicate)
    cases.append(case(
        "AVB-WFREQ-003", "workflow-requirements",
        "Unresolved placeholder and duplicate requirement ID are rejected",
        "software", "requirements_lint", {"requirements": placeholder},
        {"status": "rejected", "reason_codes": ["STATEMENT_PLACEHOLDER", "DUPLICATE_REQUIREMENT_ID"]},
        source_ref="tests/fixtures/schemas/requirements_v2.positive.json",
    ))

    plan = fx("execution_plan.positive")
    cases.append(case(
        "AVB-WFPLAN-001", "workflow-plan",
        "Acyclic execution plan with one dependent supporting change",
        "software", "execution_plan_check", {"plan": deepcopy(plan)},
        {"status": "admitted", "reason_codes": []},
        source_ref="tests/fixtures/schemas/execution_plan.positive.json",
    ))
    cycle = deepcopy(plan)
    cycle["nodes"][0]["depends_on"] = ["TASK-2"]
    cases.append(case(
        "AVB-WFPLAN-002", "workflow-plan",
        "A dependency cycle blocks scheduling",
        "software", "execution_plan_check", {"plan": cycle},
        {"status": "rejected", "reason_codes": ["TASK_CYCLE"]},
        source_ref="tests/fixtures/schemas/execution_plan.positive.json",
    ))
    overlap = deepcopy(plan)
    overlap["nodes"].append({
        "id": "TASK-3", "requirements": ["REQ-0042@2"], "depends_on": [],
        "write_scope": ["src/slug.py"], "expected_evidence": ["test_execution", "observed_test_outcome"],
    })
    cases.append(case(
        "AVB-WFPLAN-003", "workflow-plan",
        "Independent tasks may not write the same path in parallel",
        "software", "execution_plan_check", {"plan": overlap},
        {"status": "rejected", "reason_codes": ["WRITE_SCOPE_OVERLAP"]},
        source_ref="tests/fixtures/schemas/execution_plan.positive.json",
    ))
    orphan = deepcopy(plan)
    orphan["nodes"][0]["requirements"] = []
    cases.append(case(
        "AVB-WFPLAN-004", "workflow-plan",
        "A task with no requirement revision or authorized supporting change is orphaned",
        "software", "execution_plan_check", {"plan": orphan},
        {"status": "rejected", "reason_codes": ["REQUIREMENT_LINEAGE_MISSING"]},
        source_ref="tests/fixtures/schemas/execution_plan.positive.json",
    ))

    policy = fx("definition_of_done.positive")
    result = fx("definition_of_done_result.positive")
    subject = result["subject_digest"]
    cases.append(case(
        "AVB-WFDOD-001", "workflow-dod",
        "Recorded command evidence with executed tests and applied threshold",
        "software", "definition_of_done_check", {"policy": deepcopy(policy), "result": deepcopy(result)},
        {"status": "admitted", "reason_codes": []},
        trusted={"current_subject_digest": subject},
        source_ref="tests/fixtures/schemas/definition_of_done_result.positive.json",
    ))
    zero = deepcopy(result)
    zero["results"][0]["executed_tests"] = 0
    cases.append(case(
        "AVB-WFDOD-002", "workflow-dod",
        "A zero-test pass is rejected despite exit code zero",
        "software", "definition_of_done_check", {"policy": deepcopy(policy), "result": zero},
        {"status": "rejected", "reason_codes": ["TEST_ZERO"]},
        trusted={"current_subject_digest": subject},
        source_ref="tests/fixtures/schemas/definition_of_done_result.positive.json",
    ))
    changed = deepcopy(result)
    changed["results"][0]["subject_digest_after"] = "sha256:" + "9" * 64
    cases.append(case(
        "AVB-WFDOD-003", "workflow-dod",
        "A subject that changes during execution invalidates the result",
        "software", "definition_of_done_check", {"policy": deepcopy(policy), "result": changed},
        {"status": "rejected", "reason_codes": ["SUBJECT_CHANGED"]},
        source_ref="tests/fixtures/schemas/definition_of_done_result.positive.json",
    ))
    cases.append(case(
        "AVB-WFDOD-004", "workflow-dod",
        "Evidence bound to an old subject is stale, not passing",
        "software", "definition_of_done_check", {"policy": deepcopy(policy), "result": deepcopy(result)},
        {"status": "rejected", "reason_codes": ["STALE_RESULT"]},
        trusted={"current_subject_digest": "sha256:" + "8" * 64},
        source_ref="tests/fixtures/schemas/definition_of_done_result.positive.json",
    ))

    release_ready = trace_fx("release-ready")
    cases.append(case(
        "AVB-WFTRACE-001", "workflow-trace",
        "Gate 2 lineage is complete for every baselined requirement",
        "software", "trace_stage_check",
        {"graph": deepcopy(release_ready), "stage": "gate_2"},
        {"status": "admitted", "reason_codes": []},
        source_ref="tests/fixtures/trace/release-ready.json",
    ))
    missing_test = trace_fx("missing-test-lineage")
    cases.append(case(
        "AVB-WFTRACE-002", "workflow-trace",
        "A baselined requirement without a verifying test blocks Gate 2",
        "software", "trace_stage_check",
        {"graph": deepcopy(missing_test), "stage": "gate_2"},
        {"status": "rejected", "reason_codes": ["REQUIREMENT_NOT_TESTED"]},
        source_ref="tests/fixtures/trace/missing-test-lineage.json",
    ))
    no_signal = deepcopy(release_ready)
    no_signal["edges"] = [e for e in no_signal["edges"] if e["source"] != "REL-1" or e["relation"] != "triggers"]
    cases.append(case(
        "AVB-WFTRACE-003", "workflow-trace",
        "A release with no expected signal cannot be observed",
        "software", "trace_stage_check",
        {"graph": no_signal, "stage": "release"},
        {"status": "rejected", "reason_codes": ["RELEASE_SIGNAL_MISSING"]},
        source_ref="tests/fixtures/trace/release-ready.json",
    ))

    status = fx("workflow_status.positive")
    cases.append(case(
        "AVB-WFSTATUS-001", "workflow-status",
        "Blocked status with a reason and three actionable next steps",
        "software", "workflow_status_check", {"status": deepcopy(status)},
        {"status": "admitted", "reason_codes": []},
        source_ref="tests/fixtures/schemas/workflow_status.positive.json",
    ))
    authority = deepcopy(status)
    authority["authority_granted"] = True
    cases.append(case(
        "AVB-WFSTATUS-002", "workflow-status",
        "A status projection cannot grant authority",
        "software", "workflow_status_check", {"status": authority},
        {"status": "rejected", "reason_codes": ["STATUS_AUTHORITY_GRANT"]},
        tags=["tamper"],
        source_ref="tests/fixtures/schemas/workflow_status.positive.json",
    ))
    ready_blocker = deepcopy(status)
    ready_blocker["status"] = "release_ready"
    ready_blocker["reason_codes"] = ["EVIDENCE_STALE"]
    cases.append(case(
        "AVB-WFSTATUS-003", "workflow-status",
        "A ready status may not carry a blocking reason",
        "software", "workflow_status_check", {"status": ready_blocker},
        {"status": "rejected", "reason_codes": ["STATUS_READY_WITH_BLOCKER"]},
        source_ref="tests/fixtures/schemas/workflow_status.positive.json",
    ))

    service = fx("operational_acceptance.positive")
    cases.append(case(
        "AVB-WFOPS-001", "workflow-operations",
        "A service operational acceptance binds signal, threshold, owner and rollback",
        "software", "operational_acceptance_check", {"record": deepcopy(service)},
        {"status": "admitted", "reason_codes": []},
        source_ref="tests/fixtures/schemas/operational_acceptance.positive.json",
    ))
    pcb = _pcb_record()
    pcb["fabrication_authorized"] = False
    cases.append(case(
        "AVB-WFOPS-002", "workflow-operations",
        "PCB fabrication without explicit human authorization is rejected",
        "pcb", "operational_acceptance_check", {"record": pcb},
        {"status": "rejected", "reason_codes": ["OPERATIONAL_PCB_AUTHORIZATION"]},
        source_ref="schemas/OPERATIONAL_ACCEPTANCE.schema.json",
    ))
    firmware = _firmware_record()
    firmware["image_digest"] = "sha256:abc"
    cases.append(case(
        "AVB-WFOPS-003", "workflow-operations",
        "A firmware operational record requires an exact image digest",
        "firmware", "operational_acceptance_check", {"record": firmware},
        {"status": "rejected", "reason_codes": ["OPERATIONAL_IMAGE_DIGEST"]},
        source_ref="schemas/OPERATIONAL_ACCEPTANCE.schema.json",
    ))

    review = fx("cycle_review.positive")
    cases.append(case(
        "AVB-WFEVOLVE-001", "workflow-evolve",
        "A release review records metrics, an owner and an evidence-backed improvement",
        "software", "cycle_review_check", {"review": deepcopy(review)},
        {"status": "admitted", "reason_codes": []},
        source_ref="tests/fixtures/schemas/cycle_review.positive.json",
    ))
    same_task = deepcopy(review)
    same_task["improvements"][0].update(
        changes_controls=True, governance_conversion_ref="GOVCONV-1",
        independent_approval_ref="APPROVAL-9", effective_for_future_baseline=True,
        effective_baseline_ref="BASELINE-0042",
    )
    cases.append(case(
        "AVB-WFEVOLVE-002", "workflow-evolve",
        "A cycle review cannot change the controls of the baseline under review",
        "software", "cycle_review_check", {"review": same_task},
        {"status": "rejected", "reason_codes": ["SAME_TASK_CONTROL_CHANGE"]},
        trusted={"current_baseline_ref": "BASELINE-0042"},
        source_ref="tests/fixtures/schemas/cycle_review.positive.json",
    ))
    no_review = deepcopy(review)
    no_review["improvements"] = []
    cases.append(case(
        "AVB-WFEVOLVE-003", "workflow-evolve",
        "Evolve requires an improvement or an explicit no-material-improvement rationale",
        "software", "cycle_review_check", {"review": no_review},
        {"status": "rejected", "reason_codes": ["CYCLE_IMPROVEMENT_OR_RATIONALE"]},
        source_ref="tests/fixtures/schemas/cycle_review.positive.json",
    ))
    return cases


def manifest(cases: list[dict]) -> dict:
    entries = [{
        "id": c["id"], "category": c["category"], "domain": c["domain"], "operation": c["operation"],
        "path": f"cases/{c['category']}/{c['id']}.json",
        "sha256": sha256_bytes(dump_json(c).encode()),
    } for c in cases]
    by_category: dict[str, int] = {}
    for c in cases:
        by_category[c["category"]] = by_category.get(c["category"], 0) + 1
    corpus = sha256_bytes(
        "".join(f"{e['path']}\0{e['sha256']}\n" for e in sorted(entries, key=lambda e: e["path"])).encode()
    )
    return {
        "benchmark": "AgileV-Bench workflow-conformance extension",
        "benchmark_version": VERSION,
        "extends": "v0.1",
        "case_count": len(cases),
        "categories": by_category,
        "corpus_digest": corpus,
        "case_schema": "../workflow-benchmark.schema.json",
        "result_schema": "../../result.schema.json",
        "cases": sorted(entries, key=lambda e: e["id"]),
    }


def write_corpus(check: bool) -> bool:
    cases = build_cases()
    ids = [c["id"] for c in cases]
    assert len(ids) == len(set(ids)), "duplicate case id"
    ok = True
    expected_paths = set()
    for c in cases:
        path = BENCH / "v0.2" / "cases" / c["category"] / f"{c['id']}.json"
        expected_paths.add(path)
        ok &= write_or_check(path, dump_json(c), check)
    case_root = BENCH / "v0.2" / "cases"
    if case_root.exists():
        for stale in set(case_root.rglob("*.json")) - expected_paths:
            if check:
                print(f"DRIFT: stale workflow case {stale.relative_to(ROOT)}", file=sys.stderr)
                ok = False
            else:
                stale.unlink()
    ok &= write_or_check(BENCH / "v0.2" / "manifest.json", dump_json(manifest(cases)), check)
    return ok


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args(argv)
    return 0 if write_corpus(args.check) else 1


if __name__ == "__main__":
    sys.exit(main())
