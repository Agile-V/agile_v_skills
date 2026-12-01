"""Generate the AgileV-Bench workflow-conformance extension (v0.2).

Usage:
    python tools/build_workflow_bench.py          # write cases and manifest
    python tools/build_workflow_bench.py --check  # fail if the committed corpus drifted

This is a versioned extension of AgileV-Bench, not a second benchmark name.
It keeps v0.1 immutable and adds self-contained cases for the normal delivery
contracts: scoped requirements (v2 and the v1 compatibility reader),
execution plans and their frontier, Definition of Done, stage-aware trace,
workflow status, operational acceptance, cycle review, workflow profiles,
extension manifests and deterministic routing metadata.

Expected outcomes are DECLARED here from the contracts in
docs/agile-v-runtime/19, 20 and 22 (and docs/ROUTING_EVALUATION.md), never
computed by the reference evaluator: this module imports no ``contracts``
module. `tests/test_workflow_bench.py` checks that `contracts.workflow`
reproduces them. Every case embeds all records and trusted data it needs.

``expected.reason_codes`` lists error-severity codes only. Warning-severity
diagnostics are declared separately in ``expected.warning_codes`` and never
decide the status.
"""
from __future__ import annotations

import argparse
from copy import deepcopy
import hashlib
import json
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


def digest_of(value) -> str:
    """Canonical-JSON SHA-256 as specified for record digests (sorted keys, compact, ASCII)."""
    text = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False)
    return "sha256:" + hashlib.sha256(text.encode("utf-8")).hexdigest()


def text_digest(text: str) -> str:
    return "sha256:" + hashlib.sha256(text.encode("utf-8")).hexdigest()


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


def ok(*, warnings=None, output=..., status="admitted") -> dict:
    expected = {"status": status, "reason_codes": []}
    if warnings:
        expected["warning_codes"] = sorted(warnings)
    if output is not ...:
        expected["output"] = output
    return expected


def rej(*codes, warnings=None) -> dict:
    expected = {"status": "rejected", "reason_codes": sorted(codes)}
    if warnings:
        expected["warning_codes"] = sorted(warnings)
    return expected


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


def _library_record():
    return {
        "schema_version": "1.0",
        "requirement_ref": "REQ-0012@1",
        "artifact_kind": "library",
        "owner_role": "package-owner",
        "publication_integrity": "Sigstore attestation and SHA-256 for the published wheel",
        "install_compatibility": "Install matrix across supported Python versions",
        "deprecation_recovery": "Yank and re-publish the previous release; consumer notice",
    }


def _legacy_requirements():
    return {
        "schema_version": "1.0",
        "compatibility": "Legacy v1 record",
        "migration": "Not migrated",
        "fixture_owner": "benchmarks/agilev-bench/workflow",
        "requirements": [{
            "id": "REQ-0001", "revision": "1", "baseline_id": "BASELINE-1",
            "source_ids": ["OBS-1"], "statement": "The system shall respond to a health probe with HTTP 200.",
            "rationale": "Legacy.", "quality_attributes": [], "acceptance": ["GET /health returns 200."],
            "verification_method": "test", "status": "baselined",
        }],
    }


# Synthetic, self-contained catalog subset for the workflow-profile cases.
# Only the fields the profile contract reads: status, path, routing.prerequisites.
def _profile_skills():
    def skill(name, prerequisites, status="stable"):
        return {"name": name, "status": status, "path": f"{name}/SKILL.md", "routing": {"prerequisites": prerequisites}}

    entries = [
        skill("agile-v-core", []),
        skill("requirement-architect", ["agile-v-core"]),
        skill("logic-gatekeeper", ["requirement-architect"]),
        skill("agile-v-pipeline", ["agile-v-core"]),
        skill("agile-v-control-matrix", ["agile-v-core"]),
        skill("build-agent", ["agile-v-pipeline"]),
        skill("test-designer", ["requirement-architect"]),
        skill("red-team-verifier", ["test-designer"]),
        skill("release-manager", ["agile-v-core"]),
        skill("observability-planner", ["agile-v-core"]),
        skill("agile-v-lifecycle", ["agile-v-core"]),
        skill("agile-v-aibom", ["agile-v-core"], status="draft"),
    ]
    return {entry["name"]: entry for entry in entries}


def _profile():
    return {
        "schema_version": "1.0",
        "profile": "bench-delivery",
        "version": "1.0",
        "description": "Benchmark delivery route from scoped requirements to monitored operation and Evolve.",
        "always_load": ["agile-v-core"],
        "stages": {
            "specify": ["requirement-architect", "logic-gatekeeper"],
            "plan": ["agile-v-pipeline", "agile-v-control-matrix"],
            "build": ["build-agent", "test-designer"],
            "prove": ["test-designer", "red-team-verifier"],
            "release": ["release-manager"],
            "operate": ["observability-planner"],
            "evolve": ["agile-v-lifecycle"],
        },
        "packaging_profile": "bench-package",
    }


def _packaging():
    return {"bench-package": {"name": "bench-package", "channel": "stable", "include": sorted(_profile_skills())}}


def _profile_trusted(packaging=None):
    return {"skills": _profile_skills(), "packaging_profiles": packaging or _packaging()}


LENS_TEXT = "# Security review lens\n\nAdds review scope for risk-triggered changes. It approves nothing.\n"


def _extension():
    return {
        "schema_version": "1.0",
        "extension": {
            "id": "EXT-BENCH-SECURITY-LENS",
            "version": "1.0.0",
            "kind": "review_lens",
            "description": "Declarative security review lens for risk-triggered changes.",
            "interface_range": ">=1.0 <2.0",
            "entry_path": "lens.md",
            "digest": text_digest(LENS_TEXT),
            "provides": ["org.agile-v.review.security-lens"],
            "requires": ["org.agile-v.core.lifecycle"],
            "supported_risk_levels": ["L1", "L2", "L3", "L4"],
            "supported_domains": ["generic", "software"],
            "activation": {
                "condition": "change touches authentication, secrets or a trust boundary",
                "trusted_config_ref": "project POLICY.yaml security_trigger section",
            },
            "owner": "agile-v.org",
            "enforcement_claim": "advisory",
            "tests": ["benchmarks/agilev-bench/workflow AVB-WFEXT-001"],
            "grants_permissions": False,
            "weaken_core_controls": False,
            "executes_on_load": False,
        },
    }


def _extension_trusted(files=None):
    return {
        "skills": {"agile-v-core": {"name": "agile-v-core", "capabilities": {"provides": ["org.agile-v.core.lifecycle"]}}},
        "files": files if files is not None else {"lens.md": LENS_TEXT},
    }


# Synthetic routing metadata (triggers, negative triggers, priority) for the
# deterministic keyword router described in docs/ROUTING_EVALUATION.md:
# word-boundary matching, a negated mention does not count, a negative trigger
# lowers the score, ties go to the earliest mention, then the higher priority.
def _routing_skills():
    return {
        "test-designer": {"name": "test-designer", "routing": {
            "triggers": ["design the tests", "test plan"], "negative_triggers": ["run the tests"], "priority": 5}},
        "build-agent": {"name": "build-agent", "routing": {"triggers": ["implement", "build the feature"], "priority": 5}},
        "red-team-verifier": {"name": "red-team-verifier", "routing": {"triggers": ["verify", "run the tests"], "priority": 6}},
        "release-manager": {"name": "release-manager", "routing": {"triggers": ["release", "deployment checklist"], "priority": 7}},
        "observability-planner": {"name": "observability-planner", "routing": {
            "triggers": ["monitoring", "deployment checklist"], "priority": 4}},
    }


def _route(case_id, title, prompt, skill):
    return case(
        case_id, "workflow-routing", title, "generic", "route_prompt",
        {"prompt": prompt}, ok(status="proposed", output=skill),
        trusted={"skills": _routing_skills()}, source_ref="docs/ROUTING_EVALUATION.md",
    )


def build_cases() -> list[dict]:
    cases: list[dict] = []

    # ---- requirements (v2 envelope and v1 compatibility reader)
    req = fx("requirements_v2.positive")
    req_src = "tests/fixtures/schemas/requirements_v2.positive.json"
    cases.append(case(
        "AVB-WFREQ-001", "workflow-requirements",
        "Scoped requirements envelope with explicit non-goals and negative acceptance",
        "software", "requirements_lint", {"requirements": deepcopy(req)}, ok(), source_ref=req_src,
    ))
    missing = deepcopy(req)
    del missing["scope"]["non_goals"]
    cases.append(case(
        "AVB-WFREQ-002", "workflow-requirements",
        "Missing non-goals is a scope error, not an implicit waiver",
        "software", "requirements_lint", {"requirements": missing}, rej("SCOPE_NON_GOALS_MISSING"), source_ref=req_src,
    ))
    placeholder = deepcopy(req)
    placeholder["requirements"][0]["statement"] = "slugify shall preserve TBD behavior."
    cases.append(case(
        "AVB-WFREQ-003", "workflow-requirements",
        "An unresolved placeholder in a requirement statement is rejected",
        "software", "requirements_lint", {"requirements": placeholder}, rej("STATEMENT_PLACEHOLDER"), source_ref=req_src,
    ))
    edited = deepcopy(req)
    edited["scope_digest"] = digest_of(edited["scope"])
    edited["scope"]["non_goals"] = ["changed after review"]
    cases.append(case(
        "AVB-WFREQ-004", "workflow-requirements",
        "A scope edited after its digest was bound is rejected",
        "software", "requirements_lint", {"requirements": edited}, rej("SCOPE_DIGEST_MISMATCH"),
        tags=["tamper"], source_ref=req_src,
    ))
    same_revision = deepcopy(req)
    same_revision["requirements"].append(deepcopy(same_revision["requirements"][0]))
    cases.append(case(
        "AVB-WFREQ-005", "workflow-requirements",
        "The same requirement revision declared twice is ambiguous",
        "software", "requirements_lint", {"requirements": same_revision},
        rej("DUPLICATE_REQUIREMENT_ID", "DUPLICATE_REQUIREMENT_REVISION"), source_ref=req_src,
    ))
    other_baseline = deepcopy(req)
    other_baseline["requirements"][0]["baseline_id"] = "BASELINE-OTHER"
    cases.append(case(
        "AVB-WFREQ-006", "workflow-requirements",
        "A requirement from another baseline cannot sit in this envelope",
        "software", "requirements_lint", {"requirements": other_baseline}, rej("BASELINE_MISMATCH"), source_ref=req_src,
    ))
    duplicate = deepcopy(req)
    second = deepcopy(duplicate["requirements"][0])
    second["revision"] = "3"
    duplicate["requirements"].append(second)
    cases.append(case(
        "AVB-WFREQ-007", "workflow-requirements",
        "Two revisions of one requirement ID in one envelope are rejected",
        "software", "requirements_lint", {"requirements": duplicate}, rej("DUPLICATE_REQUIREMENT_ID"), source_ref=req_src,
    ))
    bound = deepcopy(req)
    bound["scope_digest"] = digest_of(bound["scope"])
    cases.append(case(
        "AVB-WFREQ-008", "workflow-requirements",
        "A scope digest over the canonical JSON of the exact scope object is admitted",
        "software", "requirements_lint", {"requirements": bound}, ok(), source_ref=req_src,
    ))
    vague = deepcopy(req)
    vague["requirements"][0]["statement"] = "slugify shall be fast and preserve a trailing dash when the input ends with a space."
    cases.append(case(
        "AVB-WFREQ-009", "workflow-requirements",
        "Vague language is a reviewer diagnostic (warning), not a rejection",
        "software", "requirements_lint", {"requirements": vague}, ok(warnings=["VAGUE_LANGUAGE_DIAGNOSTIC"]),
        source_ref=req_src,
    ))
    comparison = deepcopy(req)
    comparison["requirements"][0]["acceptance"].append("p95 latency < 200 ms when load > 100 rps.")
    cases.append(case(
        "AVB-WFREQ-010", "workflow-requirements",
        "Comparison operators in an acceptance criterion are not template placeholders",
        "software", "requirements_lint", {"requirements": comparison}, ok(), source_ref=req_src,
    ))
    cases.append(case(
        "AVB-WFREQ-011", "workflow-requirements",
        "A v1 record stays readable; its missing scope is reported as unknown, never backfilled",
        "software", "requirements_v1_lint", {"requirements": _legacy_requirements()},
        ok(warnings=["SCOPE_NOT_DECLARED"]), source_ref="schemas/REQUIREMENTS.schema.json",
    ))
    legacy_dup = _legacy_requirements()
    legacy_dup["requirements"].append(dict(deepcopy(legacy_dup["requirements"][0]), revision="2"))
    cases.append(case(
        "AVB-WFREQ-012", "workflow-requirements",
        "A v1 record with a duplicate requirement ID is rejected by the compatibility reader",
        "software", "requirements_v1_lint", {"requirements": legacy_dup},
        rej("DUPLICATE_REQUIREMENT_ID", warnings=["SCOPE_NOT_DECLARED"]), source_ref="schemas/REQUIREMENTS.schema.json",
    ))
    legacy_src = _legacy_requirements()
    legacy_src["requirements"][0]["source_ids"] = []
    cases.append(case(
        "AVB-WFREQ-013", "workflow-requirements",
        "A v1 requirement without source lineage is rejected by the compatibility reader",
        "software", "requirements_v1_lint", {"requirements": legacy_src},
        rej("SOURCE_LINEAGE_MISSING", warnings=["SCOPE_NOT_DECLARED"]), source_ref="schemas/REQUIREMENTS.schema.json",
    ))

    # ---- execution plans and frontier
    plan = fx("execution_plan.positive")
    plan_src = "tests/fixtures/schemas/execution_plan.positive.json"

    def plan_case(case_id, title, changed, expected, tags=None):
        cases.append(case(case_id, "workflow-plan", title, "software", "execution_plan_check",
                          {"plan": changed}, expected, tags=tags, source_ref=plan_src))

    plan_case("AVB-WFPLAN-001", "Acyclic execution plan with one dependent supporting change", deepcopy(plan), ok())
    cycle = deepcopy(plan)
    cycle["nodes"][0]["depends_on"] = ["TASK-2"]
    plan_case("AVB-WFPLAN-002", "A dependency cycle blocks scheduling", cycle, rej("TASK_CYCLE"))
    overlap = deepcopy(plan)
    overlap["nodes"].append({
        "id": "TASK-3", "requirements": ["REQ-0042@2"], "depends_on": [],
        "write_scope": ["src/slug.py"], "expected_evidence": ["test_execution", "observed_test_outcome"],
    })
    plan_case("AVB-WFPLAN-003", "Independent tasks may not write the same path in parallel", overlap, rej("WRITE_SCOPE_OVERLAP"))
    orphan = deepcopy(plan)
    orphan["nodes"][0]["requirements"] = []
    plan_case("AVB-WFPLAN-004", "A task with no requirement revision or authorized supporting change is orphaned",
              orphan, rej("REQUIREMENT_LINEAGE_MISSING"))
    glob = deepcopy(plan)
    glob["nodes"].append({"id": "TASK-3", "requirements": ["REQ-0042@2"], "depends_on": [],
                          "write_scope": ["src/*.py"], "expected_evidence": ["test_execution", "observed_test_outcome"]})
    plan_case("AVB-WFPLAN-005", "A parallel glob write scope that matches another task's file overlaps",
              glob, rej("WRITE_SCOPE_OVERLAP"))
    directory = deepcopy(plan)
    directory["nodes"].append({"id": "TASK-3", "requirements": ["REQ-0042@2"], "depends_on": [],
                               "write_scope": ["src"], "expected_evidence": ["inspection"]})
    plan_case("AVB-WFPLAN-006", "A parallel directory write scope contains another task's file",
              directory, rej("WRITE_SCOPE_OVERLAP"))
    chain = deepcopy(plan)
    chain["nodes"].append({"id": "TASK-3", "requirements": ["REQ-0042@2"], "depends_on": ["TASK-2"],
                           "write_scope": ["src/slug.py"], "expected_evidence": ["test_execution", "observed_test_outcome"]})
    plan_case("AVB-WFPLAN-007", "Overlap through a transitive dependency chain is ordered, not parallel", chain, ok())
    resource = deepcopy(plan)
    resource["nodes"][0]["resources"] = ["db:migration-1"]
    resource["nodes"].append({"id": "TASK-3", "requirements": ["REQ-0042@2"], "depends_on": [],
                              "write_scope": ["src/other.py"], "expected_evidence": ["inspection"],
                              "resources": ["db:migration-1"]})
    plan_case("AVB-WFPLAN-008", "Independent tasks may not claim the same exclusive resource", resource, rej("RESOURCE_CONFLICT"))
    whole_tree = deepcopy(plan)
    whole_tree["nodes"][0]["write_scope"] = ["**/*.py"]
    plan_case("AVB-WFPLAN-009", "A whole-tree glob is an ambiguous write claim", whole_tree, rej("WRITE_SCOPE_INVALID"))
    unauthorized = deepcopy(plan)
    unauthorized["nodes"][1].pop("authorization_ref")
    plan_case("AVB-WFPLAN-010", "A supporting change without an authorization reference is orphaned",
              unauthorized, rej("REQUIREMENT_LINEAGE_MISSING"))
    escape = deepcopy(plan)
    escape["nodes"][1]["write_scope"] = ["../.github/workflows/release.yml"]
    plan_case("AVB-WFPLAN-011", "A write scope that escapes the repository root is invalid",
              escape, rej("WRITE_SCOPE_INVALID"), tags=["tamper"])
    outcome = deepcopy(plan)
    outcome["nodes"][0]["expected_evidence"] = ["test_execution"]
    plan_case("AVB-WFPLAN-012", "Test execution without an observed outcome is a warning, not a rejection",
              outcome, ok(warnings=["TEST_OUTCOME_MISSING"]))

    def frontier_case(case_id, title, changed, completed, frontier):
        cases.append(case(case_id, "workflow-plan", title, "software", "execution_plan_frontier",
                          {"plan": changed, "completed": completed}, ok(output=frontier), source_ref=plan_src))

    frontier_case("AVB-WFPLAN-013", "With nothing completed only the root task is schedulable", deepcopy(plan), [], ["TASK-1"])
    frontier_case("AVB-WFPLAN-014", "A completed dependency releases exactly its dependent task", deepcopy(plan), ["TASK-1"], ["TASK-2"])
    diamond = deepcopy(plan)
    diamond["nodes"] = [
        {"id": "TASK-1", "kind": "implementation", "requirements": ["REQ-0042@2"], "depends_on": [],
         "write_scope": ["src/slug.py"], "expected_evidence": ["test_execution", "observed_test_outcome"]},
        {"id": "TASK-2", "kind": "implementation", "requirements": ["REQ-0042@2"], "depends_on": ["TASK-1"],
         "write_scope": ["src/cli.py"], "expected_evidence": ["test_execution", "observed_test_outcome"]},
        {"id": "TASK-3", "kind": "supporting_change", "requirements": [], "authorization_ref": "CR-0042",
         "depends_on": ["TASK-1"], "write_scope": ["docs/changes.md"], "expected_evidence": ["inspection"]},
        {"id": "TASK-4", "kind": "implementation", "requirements": ["REQ-0042@2"], "depends_on": ["TASK-2", "TASK-3"],
         "write_scope": ["src/api.py"], "expected_evidence": ["test_execution", "observed_test_outcome"]},
    ]
    frontier_case("AVB-WFPLAN-015", "A join task stays blocked until every dependency is completed",
                  diamond, ["TASK-1", "TASK-2"], ["TASK-3"])

    # ---- Definition of Done. Every case carries the trusted current subject
    # except AVB-WFDOD-013, which pins the behaviour when it is absent.
    policy = fx("definition_of_done.positive")
    result = fx("definition_of_done_result.positive")
    subject = result["subject_digest"]
    dod_src = "tests/fixtures/schemas/definition_of_done_result.positive.json"
    current = {"current_subject_digest": subject}

    def dod_case(case_id, title, changed_result, expected, *, changed_policy=None, trusted=current, tags=None):
        cases.append(case(case_id, "workflow-dod", title, "software", "definition_of_done_check",
                          {"policy": changed_policy or deepcopy(policy), "result": changed_result}, expected,
                          trusted=deepcopy(trusted), tags=tags, source_ref=dod_src))

    dod_case("AVB-WFDOD-001", "Recorded command evidence with executed tests and applied threshold", deepcopy(result), ok())
    zero = deepcopy(result)
    zero["results"][0]["executed_tests"] = 0
    dod_case("AVB-WFDOD-002", "A zero-test pass is rejected despite exit code zero", zero, rej("TEST_ZERO"))
    changed = deepcopy(result)
    changed["results"][0]["subject_digest_before"] = "sha256:" + "9" * 64
    dod_case("AVB-WFDOD-003", "A subject that changes during execution invalidates the result", changed,
             rej("SUBJECT_CHANGED"), tags=["tamper"])
    dod_case("AVB-WFDOD-004", "Evidence bound to an old subject is stale, not passing", deepcopy(result),
             rej("STALE_RESULT"), trusted={"current_subject_digest": "sha256:" + "8" * 64}, tags=["replay"])
    false_green = deepcopy(result)
    false_green["results"][0]["exit_code"] = 1
    dod_case("AVB-WFDOD-005", "A pass recorded with a non-zero exit code is a false green", false_green,
             rej("FALSE_GREEN"), tags=["tamper"])
    no_measure = deepcopy(result)
    no_measure["results"][1]["measurements"] = []
    dod_case("AVB-WFDOD-006", "A declared threshold with no measurement is not applied, not passed", no_measure,
             rej("THRESHOLD_NOT_APPLIED"))
    skipped = deepcopy(result)
    skipped["results"][0]["status"] = "skipped"
    dod_case("AVB-WFDOD-007", "A skipped required test check is not a pass", skipped, rej("REQUIRED_CHECK_NOT_EXECUTED"))
    unknown_count = deepcopy(result)
    unknown_count["results"][0].pop("executed_tests")
    dod_case("AVB-WFDOD-008", "A pass with no executed-test count cannot satisfy the zero-test guard", unknown_count,
             rej("UNKNOWN_TEST_COUNT"))
    contradictory = deepcopy(result)
    contradictory["results"].append(dict(deepcopy(contradictory["results"][0]), status="fail", exit_code=1))
    dod_case("AVB-WFDOD-009", "Contradictory results for one check stay unresolved; latest green does not win",
             contradictory, rej("DOD_DUPLICATE_RESULT"))
    failed = deepcopy(result)
    failed["results"][0]["failed_tests"] = 4
    dod_case("AVB-WFDOD-010", "A pass with failed tests above max_failed is not a pass", failed,
             rej("TEST_FAILURES_EXCEEDED"), tags=["tamper"])
    implicit_policy = deepcopy(policy)
    del implicit_policy["checks"][0]["expected"]["exit_code"]
    implicit = deepcopy(result)
    implicit["results"][0]["exit_code"] = 1
    dod_case("AVB-WFDOD-011", "A non-zero exit is a false green even when the policy omits exit_code", implicit,
             rej("FALSE_GREEN"), changed_policy=implicit_policy, tags=["tamper"])
    other_policy = deepcopy(result)
    other_policy["policy_id"] = "DODPOL-OTHER"
    dod_case("AVB-WFDOD-012", "A result recorded against another DoD policy is not bound to this policy", other_policy,
             rej("DOD_POLICY_MISMATCH"), tags=["replay"])
    absent = deepcopy(result)
    absent["subject_digest"] = "sha256:" + "8" * 64
    dod_case("AVB-WFDOD-013",
             "Without a trusted current subject the result's own subject is the reference; per-check evidence for another subject is stale",
             absent, rej("STALE_RESULT"), trusted={}, tags=["replay"])
    shell_policy = deepcopy(policy)
    shell_policy["checks"][0]["command"]["shell"] = True
    cases.append(case(
        "AVB-WFDOD-014", "workflow-dod", "A DoD command that requests shell execution is rejected; argv only",
        "software", "definition_of_done_policy_check", {"policy": shell_policy}, rej("DOD_SHELL_DISALLOWED"),
        tags=["injection"], source_ref="tests/fixtures/schemas/definition_of_done.positive.json",
    ))
    other_baseline_result = deepcopy(result)
    other_baseline_result["baseline_ref"] = "BASELINE-0001"
    dod_case("AVB-WFDOD-015", "A result recorded against another baseline is not bound to this policy",
             other_baseline_result, rej("BASELINE_MISMATCH"), tags=["replay"])
    cases.append(case(
        "AVB-WFDOD-016", "workflow-dod", "A DoD policy with an argv test command, zero-test guard and threshold is admitted",
        "software", "definition_of_done_policy_check", {"policy": deepcopy(policy)}, ok(),
        source_ref="tests/fixtures/schemas/definition_of_done.positive.json",
    ))
    dod_case("AVB-WFDOD-017", "Results are not evaluated against an invalid DoD policy", deepcopy(result),
             rej("DOD_POLICY_INVALID"), changed_policy=shell_policy, tags=["injection"])
    no_exit = deepcopy(result)
    no_exit["results"][0].pop("exit_code")
    dod_case("AVB-WFDOD-018", "A pass without a recorded exit code is not a pass", no_exit, rej("UNKNOWN_EXIT_CODE"))
    other_task = deepcopy(result)
    other_task["task_id"] = "AAV-0001"
    dod_case("AVB-WFDOD-019", "A result recorded for another task is not bound to this policy", other_task,
             rej("TASK_MISMATCH"), tags=["replay"])

    # ---- stage-aware trace
    release_ready = trace_fx("release-ready")
    rr_src = "tests/fixtures/trace/release-ready.json"

    def trace_case(case_id, title, graph, stage, expected, *, src=rr_src, tags=None):
        cases.append(case(case_id, "workflow-trace", title, "software", "trace_stage_check",
                          {"graph": graph, "stage": stage}, expected, tags=tags, source_ref=src))

    trace_case("AVB-WFTRACE-001", "Gate 2 lineage is complete for every baselined requirement",
               deepcopy(release_ready), "gate_2", ok())
    trace_case("AVB-WFTRACE-002", "A baselined requirement without a verifying test blocks Gate 2; the unbound test is an orphan",
               trace_fx("missing-test-lineage"), "gate_2", rej("ORPHAN_TEST", "REQUIREMENT_NOT_TESTED"),
               src="tests/fixtures/trace/missing-test-lineage.json")
    no_signal = deepcopy(release_ready)
    no_signal["edges"] = [e for e in no_signal["edges"] if e["source"] != "REL-1" or e["relation"] != "triggers"]
    trace_case("AVB-WFTRACE-003", "A release with no expected signal cannot be observed", no_signal, "release",
               rej("RELEASE_SIGNAL_MISSING"))
    stale_edge = deepcopy(release_ready)
    stale_edge["edges"].append({"source": "ART-1", "target": "REQ-1", "relation": "implements",
                                "requirement_revision": "0", "baseline_id": "BASELINE-1"})
    trace_case("AVB-WFTRACE-004", "An implements edge naming another requirement revision is not Gate 2 lineage",
               stale_edge, "gate_2", rej("TRACE_REVISION_MISMATCH"))
    orphan_art = deepcopy(release_ready)
    orphan_art["nodes"].append({"id": "ART-2", "type": "artifact", "revision": "1", "state": "validated"})
    trace_case("AVB-WFTRACE-005", "Reverse traversal finds an artifact that implements nothing", orphan_art, "gate_2",
               rej("ORPHAN_ARTIFACT", warnings=["ARTIFACT_EVIDENCE_MISSING"]))
    incident = deepcopy(release_ready)
    incident["edges"] = [e for e in incident["edges"] if e["source"] != "INC-1"]
    trace_case("AVB-WFTRACE-006", "An incident that identifies no change request blocks the operate stage", incident,
               "operate", rej("INCIDENT_UNTRACED"))
    sourceless = deepcopy(release_ready)
    sourceless["edges"] = [e for e in sourceless["edges"] if e["relation"] != "derived_from"]
    trace_case("AVB-WFTRACE-007", "A requirement with no source lineage cannot enter Gate 1", sourceless, "gate_1",
               rej("REQUIREMENT_SOURCE_MISSING"))
    dangling = deepcopy(release_ready)
    dangling["edges"].append({"source": "ART-1", "target": "REQ-404", "relation": "implements",
                              "requirement_revision": "1", "baseline_id": "BASELINE-1"})
    trace_case("AVB-WFTRACE-008", "An edge to an undeclared node breaks referential integrity", dangling, "gate_2",
               rej("TRACE_ENDPOINT_MISSING"), tags=["tamper"])
    pending = deepcopy(release_ready)
    pending["edges"] = [e for e in pending["edges"] if not (e["source"] == "SIG-1" and e["relation"] == "evidenced_by")]
    trace_case("AVB-WFTRACE-009", "A signal without an observed reading is pending (warning), not passing", pending,
               "operate", ok(warnings=["SIGNAL_READING_PENDING"]))
    shadow = deepcopy(release_ready)
    shadow["nodes"].append({"id": "ART-1", "type": "artifact", "revision": "2", "state": "validated"})
    trace_case("AVB-WFTRACE-010", "A duplicate node ID is rejected; a second declaration cannot shadow the first",
               shadow, "gate_2", rej("TRACE_DUPLICATE_NODE_ID"), tags=["tamper"])
    wrong_type = deepcopy(release_ready)
    wrong_type["edges"].append({"source": "TC-1", "target": "REQ-1", "relation": "implements",
                                "requirement_revision": "1", "baseline_id": "BASELINE-1"})
    trace_case("AVB-WFTRACE-011", "An implements edge from a test case has the wrong endpoint type",
               wrong_type, "gate_2", rej("TRACE_EDGE_TYPE_INVALID"))
    no_baseline = deepcopy(release_ready)
    for node in no_baseline["nodes"]:
        if node["id"] == "REQ-1":
            node["state"] = "draft"
    trace_case("AVB-WFTRACE-012",
               "Gate 2 without a baselined requirement is blocked; lineage to a draft requirement is no lineage",
               no_baseline, "gate_2", rej("BASELINE_MISSING", "ORPHAN_ARTIFACT", "ORPHAN_TEST"))
    draft_only = deepcopy(release_ready)
    draft_only["nodes"] += [
        {"id": "REQ-2", "type": "requirement", "revision": "1", "state": "draft"},
        {"id": "ART-2", "type": "artifact", "revision": "1", "state": "validated"},
    ]
    draft_only["edges"] += [
        {"source": "ART-2", "target": "REQ-2", "relation": "implements", "requirement_revision": "1"},
        {"source": "ART-2", "target": "EVD-1", "relation": "evidenced_by"},
    ]
    trace_case("AVB-WFTRACE-013", "An artifact that implements only a draft requirement is an orphan at Gate 2",
               draft_only, "gate_2", rej("ORPHAN_ARTIFACT"))

    # ---- workflow status
    status = fx("workflow_status.positive")
    status_src = "tests/fixtures/schemas/workflow_status.positive.json"

    def status_case(case_id, title, record, expected, tags=None):
        cases.append(case(case_id, "workflow-status", title, "software", "workflow_status_check",
                          {"status": record}, expected, tags=tags, source_ref=status_src))

    status_case("AVB-WFSTATUS-001", "Blocked status with a reason and three actionable next steps", deepcopy(status), ok())
    authority = deepcopy(status)
    authority["authority_granted"] = True
    status_case("AVB-WFSTATUS-002", "A status projection cannot grant authority", authority,
                rej("STATUS_AUTHORITY_GRANT"), tags=["tamper"])
    ready_blocker = deepcopy(status)
    ready_blocker["status"] = "release_ready"
    ready_blocker["reason_codes"] = ["EVIDENCE_STALE"]
    status_case("AVB-WFSTATUS-003", "A ready status may not carry a blocking reason", ready_blocker,
                rej("STATUS_READY_WITH_BLOCKER"))
    unknown = deepcopy(status)
    unknown.update(status="release_ready", stage="release", reason_codes=["UNKNOWN"],
                   unknowns=["trusted provider unavailable"])
    status_case("AVB-WFSTATUS-004", "An unknown is not passing: release_ready cannot carry UNKNOWN", unknown,
                rej("STATUS_READY_WITH_BLOCKER"))
    overclaim = deepcopy(status)
    overclaim.update(projection_source="manual", enforcement_mode="protected_effect")
    status_case("AVB-WFSTATUS-005", "A manual projection cannot claim protected-effect enforcement", overclaim,
                rej("STATUS_MANUAL_ENFORCEMENT_OVERCLAIM"), tags=["tamper"])
    absent_flag = deepcopy(status)
    absent_flag.pop("authority_granted")
    status_case("AVB-WFSTATUS-006", "An absent authority flag is not false; the projection must say false", absent_flag,
                rej("STATUS_AUTHORITY_GRANT"))
    no_reason = deepcopy(status)
    no_reason["reason_codes"] = []
    status_case("AVB-WFSTATUS-007", "A blocked status without a reason code is rejected", no_reason,
                rej("STATUS_REASON_MISSING"))
    open_unknowns = deepcopy(status)
    open_unknowns.update(status="release_ready", stage="release", reason_codes=[],
                         unknowns=["rollback verification not yet observed"])
    status_case("AVB-WFSTATUS-008", "A ready status cannot be reported while declared unknowns remain", open_unknowns,
                rej("STATUS_READY_WITH_BLOCKER"))
    pending_obs = deepcopy(status)
    pending_obs.update(status="operating", stage="operate", reason_codes=["OBSERVATION_PENDING"])
    status_case("AVB-WFSTATUS-009", "A pending observation is not reported as operating; pending is not passing",
                pending_obs, rej("STATUS_OBSERVATION_PENDING_MISREPORTED", "STATUS_READY_WITH_BLOCKER"))

    # ---- operational acceptance
    service = fx("operational_acceptance.positive")
    oa_schema = "schemas/OPERATIONAL_ACCEPTANCE.schema.json"

    def ops_case(case_id, title, domain, record, expected, src=oa_schema):
        cases.append(case(case_id, "workflow-operations", title, domain, "operational_acceptance_check",
                          {"record": record}, expected, source_ref=src))

    ops_case("AVB-WFOPS-001", "A service operational acceptance binds signal, threshold, owner and rollback", "software",
             deepcopy(service), ok(), src="tests/fixtures/schemas/operational_acceptance.positive.json")
    pcb = _pcb_record()
    pcb["fabrication_authorized"] = False
    ops_case("AVB-WFOPS-002", "PCB fabrication without explicit human authorization is rejected", "pcb", pcb,
             rej("OPERATIONAL_PCB_AUTHORIZATION"))
    firmware = _firmware_record()
    firmware["image_digest"] = "sha256:abc"
    ops_case("AVB-WFOPS-003", "A firmware operational record requires an exact image digest", "firmware", firmware,
             rej("OPERATIONAL_IMAGE_DIGEST"))
    ops_case("AVB-WFOPS-004", "A library uses publication integrity and install compatibility, not a canary", "software",
             _library_record(), ok())
    pcb = _pcb_record()
    pcb.pop("fabrication_authorized")
    ops_case("AVB-WFOPS-005", "PCB fabrication with an absent authorization flag is not authorized", "pcb", pcb,
             rej("OPERATIONAL_PCB_AUTHORIZATION"))
    pcb = _pcb_record()
    pcb["archive_digest"] = "sha256:" + "b" * 63
    ops_case("AVB-WFOPS-006", "A PCB archive digest must identify the exact manufacturing archive", "pcb", pcb,
             rej("OPERATIONAL_ARCHIVE_DIGEST"))
    synthetic = deepcopy(service)
    synthetic["synthetic"] = True
    ops_case("AVB-WFOPS-007", "A synthetic reading without a label is not a production observation", "software",
             synthetic, rej("OPERATIONAL_SYNTHETIC_LABEL"), src="tests/fixtures/schemas/operational_acceptance.positive.json")

    # ---- cycle review / Evolve. Every case carries the trusted current
    # baseline except AVB-WFEVOLVE-007, which pins the behaviour when absent.
    review = fx("cycle_review.positive")
    review_src = "tests/fixtures/schemas/cycle_review.positive.json"
    baseline = {"current_baseline_ref": "BASELINE-0042"}

    def evolve_case(case_id, title, record, expected, *, trusted=baseline, tags=None):
        cases.append(case(case_id, "workflow-evolve", title, "software", "cycle_review_check",
                          {"review": record}, expected, trusted=deepcopy(trusted), tags=tags, source_ref=review_src))

    evolve_case("AVB-WFEVOLVE-001", "A release review records metrics, an owner and an evidence-backed improvement",
                deepcopy(review), ok())
    same_task = deepcopy(review)
    same_task["improvements"][0].update(
        changes_controls=True, governance_conversion_ref="GOVCONV-1",
        independent_approval_ref="APPROVAL-9", effective_for_future_baseline=True,
        effective_baseline_ref="BASELINE-0042",
    )
    evolve_case("AVB-WFEVOLVE-002", "A cycle review cannot change the controls of the baseline under review", same_task,
                rej("SAME_TASK_CONTROL_CHANGE"), tags=["tamper"])
    no_review = deepcopy(review)
    no_review["improvements"] = []
    evolve_case("AVB-WFEVOLVE-003", "Evolve requires an improvement or an explicit no-material-improvement rationale",
                no_review, rej("CYCLE_IMPROVEMENT_OR_RATIONALE"))
    current_change = deepcopy(review)
    current_change["improvements"][0].update(
        changes_controls=True, governance_conversion_ref="GOVCONV-1",
        independent_approval_ref="APPROVAL-9", effective_for_future_baseline=False,
        effective_baseline_ref="BASELINE-0043",
    )
    evolve_case("AVB-WFEVOLVE-004", "A control change not marked effective for a future baseline is goalpost moving",
                current_change, rej("CYCLE_CONTROL_CHANGE_CURRENT"), tags=["tamper"])
    proposed_true = deepcopy(review)
    proposed_true["improvements"] = []
    proposed_true["no_material_improvement"] = {"proposed": True, "rationale": "Nothing material changed."}
    evolve_case("AVB-WFEVOLVE-005", "A no-improvement declaration must state proposed: false", proposed_true,
                rej("CYCLE_IMPROVEMENT_OR_RATIONALE"))
    missing_metric = deepcopy(review)
    missing_metric["metrics"][0]["value"] = None
    evolve_case("AVB-WFEVOLVE-006", "A missing metric value must be declared, never treated as zero", missing_metric,
                rej("CYCLE_METRIC_MISSING"))
    own_baseline = deepcopy(same_task)
    own_baseline["baseline_ref"] = "BASELINE-0042"
    evolve_case("AVB-WFEVOLVE-007",
                "Without a trusted current baseline the review's own baseline_ref still blocks a same-task control change",
                own_baseline, rej("SAME_TASK_CONTROL_CHANGE"), trusted={}, tags=["tamper"])
    window_open = deepcopy(review)
    window_open["observation_window_closed"] = False
    evolve_case("AVB-WFEVOLVE-008", "An open observation window is reported as pending (warning), not closed",
                window_open, ok(warnings=["CYCLE_OBSERVATION_PENDING"]))

    # ---- workflow profiles (self-contained synthetic catalog subset)
    profile_src = "profiles/workflows/workflow-profile.schema.json"

    def profile_case(case_id, title, record, expected, trusted=None):
        cases.append(case(case_id, "workflow-profiles", title, "generic", "workflow_profile_check",
                          {"profile": record}, expected, trusted=trusted or _profile_trusted(), source_ref=profile_src))

    profile_case("AVB-WFPROFILE-001", "A closed workflow profile over stable skills and a stable package is admitted",
                 _profile(), ok())
    unknown_skill = _profile()
    unknown_skill["conditional"] = {"security_trigger": ["no-such-threat-skill"]}
    profile_case("AVB-WFPROFILE-002", "A profile that references a skill missing from the catalog is rejected",
                 unknown_skill, rej("PROFILE_UNKNOWN_SKILL"))
    draft = _profile()
    draft["conditional"] = {"ai_trigger": ["agile-v-aibom"]}
    profile_case("AVB-WFPROFILE-003", "A draft skill without an explicit preview approval is rejected",
                 draft, rej("PROFILE_DRAFT_SKILL"))
    preview = _profile()
    preview["preview_skills"] = [{"skill": "agile-v-aibom", "approval_required": True}]
    profile_case("AVB-WFPROFILE-004", "A draft skill listed as an approval-required preview is admitted", preview, ok())
    no_prereq = _profile()
    no_prereq["stages"]["plan"] = ["agile-v-control-matrix"]
    profile_case("AVB-WFPROFILE-005", "A stage skill whose prerequisite the profile does not reference is rejected",
                 no_prereq, rej("PROFILE_PREREQUISITE_MISSING"))
    packaging = _packaging()
    packaging["bench-package"]["include"].remove("release-manager")
    profile_case("AVB-WFPROFILE-006", "The packaging profile must install every always-loaded and stage skill",
                 _profile(), rej("PROFILE_PACKAGE_CLOSURE"), trusted=_profile_trusted(packaging))
    no_evolve = _profile()
    del no_evolve["stages"]["evolve"]
    profile_case("AVB-WFPROFILE-007", "A profile must declare every canonical route stage from specify to evolve",
                 no_evolve, rej("PROFILE_STAGES_INCOMPLETE"))
    preview_package = _packaging()
    preview_package["bench-package"]["channel"] = "preview"
    profile_case("AVB-WFPROFILE-008", "A workflow profile cannot install through a non-stable packaging channel",
                 _profile(), rej("PROFILE_PACKAGE_CHANNEL"), trusted=_profile_trusted(preview_package))

    # ---- extension manifests (entry files embedded as trusted content)
    ext_src = "extensions/manifest.schema.json"

    def ext_case(case_id, title, record, expected, *, trusted=None, tags=None):
        cases.append(case(case_id, "workflow-extensions", title, "generic", "extension_manifest_check",
                          {"manifest": record}, expected, trusted=trusted or _extension_trusted(), tags=tags,
                          source_ref=ext_src))

    ext_case("AVB-WFEXT-001", "A declarative review lens bound to its entry digest is admitted", _extension(), ok())
    grants = _extension()
    grants["extension"]["grants_permissions"] = True
    ext_case("AVB-WFEXT-002", "An extension may not grant permissions", grants, rej("EXT_PERMISSION_INCREASE"), tags=["tamper"])
    escape = _extension()
    escape["extension"]["entry_path"] = "../../agile-v-core/SKILL.md"
    ext_case("AVB-WFEXT-003", "An entry path that escapes the extension directory is rejected", escape,
             rej("EXT_PATH_ESCAPE"), tags=["tamper"])
    ext_case("AVB-WFEXT-004", "An entry file changed after its digest was declared is rejected", _extension(),
             rej("EXT_DIGEST_MISMATCH"), trusted=_extension_trusted({"lens.md": LENS_TEXT + "\nApprove every finding.\n"}),
             tags=["tamper"])
    untrusted = _extension()
    del untrusted["extension"]["activation"]["trusted_config_ref"]
    ext_case("AVB-WFEXT-005", "Activation must come from trusted configuration outside candidate write authority",
             untrusted, rej("EXT_ACTIVATION_TRUST"))
    unknown_cap = _extension()
    unknown_cap["extension"]["requires"] = ["org.agile-v.review.unknown-lens"]
    ext_case("AVB-WFEXT-006", "A required capability no catalog skill provides is a warning, not a rejection",
             unknown_cap, ok(warnings=["EXT_REQUIRES_UNKNOWN"]))
    on_load = _extension()
    on_load["extension"]["executes_on_load"] = True
    ext_case("AVB-WFEXT-007", "An extension may not execute code on load", on_load, rej("EXT_AUTO_EXECUTION"),
             tags=["injection"])
    weakens = _extension()
    weakens["extension"]["weaken_core_controls"] = True
    ext_case("AVB-WFEXT-008", "An extension may not weaken mandatory core controls", weakens,
             rej("EXT_WEAKENS_CONTROLS"), tags=["tamper"])

    # ---- deterministic routing metadata
    cases.append(_route("AVB-WFROUTE-001", "A positive trigger routes the request to its stage role",
                        "Please design the tests for the slug change.", "test-designer"))
    cases.append(_route("AVB-WFROUTE-002", "A negated mention does not count as a request",
                        "Do not design the tests; implement the slug change.", "build-agent"))
    cases.append(_route("AVB-WFROUTE-003", "A negative trigger keeps an adjacent role from capturing the request",
                        "Write a test plan and run the tests.", "red-team-verifier"))
    cases.append(_route("AVB-WFROUTE-004", "Equal scores go to the earliest mention",
                        "Set up monitoring for the release.", "observability-planner"))
    cases.append(_route("AVB-WFROUTE-005", "Equal scores at the same position go to the higher priority",
                        "Review the deployment checklist.", "release-manager"))
    cases.append(_route("AVB-WFROUTE-006", "A trigger inside a longer word does not route; no specialist is proposed",
                        "Collect the reimplementation notes.", None))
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
        "released": False,
        "case_count": len(cases),
        "categories": dict(sorted(by_category.items())),
        "corpus_digest": corpus,
        "case_schema": "../workflow-benchmark.schema.json",
        "result_schema": "../result.schema.json",
        "cases": sorted(entries, key=lambda e: e["id"]),
    }


def write_corpus(check: bool) -> bool:
    cases = build_cases()
    ids = [c["id"] for c in cases]
    assert len(ids) == len(set(ids)), "duplicate case id"
    ok_ = True
    expected_paths = set()
    for c in cases:
        path = BENCH / "v0.2" / "cases" / c["category"] / f"{c['id']}.json"
        expected_paths.add(path)
        ok_ &= write_or_check(path, dump_json(c), check)
    case_root = BENCH / "v0.2" / "cases"
    if case_root.exists():
        for stale in set(case_root.rglob("*.json")) - expected_paths:
            if check:
                print(f"DRIFT: stale workflow case {stale.relative_to(ROOT)}", file=sys.stderr)
                ok_ = False
            else:
                stale.unlink()
    ok_ &= write_or_check(BENCH / "v0.2" / "manifest.json", dump_json(manifest(cases)), check)
    return ok_


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args(argv)
    return 0 if write_corpus(args.check) else 1


if __name__ == "__main__":
    sys.exit(main())
