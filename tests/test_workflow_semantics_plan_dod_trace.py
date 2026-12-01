"""Regression tests for the execution plan, Definition of Done and trace semantics.

Each test names the review finding it covers (A1.<n>; A1.add<n> for the
benchmark/mutation addendum). The rules live in ``contracts/workflow.py`` and
are described in ``docs/agile-v-runtime/20_EXECUTION_PLAN_DOD_AND_TRACE.md``.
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
TRACE_FIXTURES = ROOT / "tests" / "fixtures" / "trace"
SCHEMAS = ROOT / "schemas"
TEMPLATES = ROOT / "templates" / "agile-v"
DOC = ROOT / "docs" / "agile-v-runtime" / "20_EXECUTION_PLAN_DOD_AND_TRACE.md"
DIGEST = "sha256:" + "3" * 64
OTHER = "sha256:" + "9" * 64


def fx(name: str) -> dict:
    return json.loads((FIXTURES / f"{name}.json").read_text(encoding="utf-8"))


def trace_fx(name: str = "release-ready") -> dict:
    return json.loads((TRACE_FIXTURES / f"{name}.json").read_text(encoding="utf-8"))


def template(name: str) -> dict:
    return yaml.safe_load((TEMPLATES / name).read_text(encoding="utf-8"))


def codes(findings: list[dict]) -> set[str]:
    return {item["code"] for item in findings}


def errors(findings: list[dict]) -> set[str]:
    return {item["code"] for item in findings if item["severity"] == "error"}


def validator(schema: str) -> Draft202012Validator:
    return Draft202012Validator(
        json.loads((SCHEMAS / f"{schema}.schema.json").read_text(encoding="utf-8")),
        format_checker=FormatChecker(),
    )


def policy() -> dict:
    return fx("definition_of_done.positive")


def result() -> dict:
    return deepcopy(fx("definition_of_done_result.positive"))


def dod(policy_: dict, result_: dict, **kwargs) -> list[dict]:
    return workflow.dod_result_findings(policy_, result_, **kwargs)


def command_check(check_id: str, category: str, **extra) -> dict:
    check = {
        "id": check_id, "kind": "command", "category": category, "description": f"{category} check",
        "command": {"argv": ["make", category]}, "required_for": ["L0", "L1", "L2", "L3", "L4"],
    }
    check.update(extra)
    return check


def check_result(check_id: str, **extra) -> dict:
    item = {
        "check_id": check_id, "status": "pass", "exit_code": 0,
        "subject_digest_before": DIGEST, "subject_digest_after": DIGEST, "evidence_ref": f"artifact://{check_id}",
    }
    item.update(extra)
    return item


# ---------------------------------------------------------------------------
# A1.1 DoD false greens
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("category", ["build", "security", "quality", "operational"])
@pytest.mark.parametrize("status", ["error", "skipped"])
def test_a1_1_required_non_test_check_that_did_not_run_is_rejected(category: str, status: str) -> None:
    policy_ = policy()
    policy_["checks"].append(command_check("DOD-EXTRA", category))
    result_ = result()
    result_["results"].append(check_result("DOD-EXTRA", status=status))
    assert "REQUIRED_CHECK_NOT_EXECUTED" in errors(dod(policy_, result_))


def test_a1_1_failed_required_check_is_rejected() -> None:
    policy_ = policy()
    policy_["checks"].append(command_check("DOD-BUILD", "build"))
    result_ = result()
    result_["results"].append(check_result("DOD-BUILD", status="fail", exit_code=2))
    assert errors(dod(policy_, result_)) == {"CHECK_FAILED"}


def test_a1_1_pass_with_failed_tests_above_max_failed_is_a_false_green() -> None:
    result_ = result()
    result_["results"][0]["failed_tests"] = 4
    assert errors(dod(policy(), result_)) == {"TEST_FAILURES_EXCEEDED"}


def test_a1_1_missing_failed_count_with_declared_max_failed_is_an_error() -> None:
    result_ = result()
    del result_["results"][0]["failed_tests"]
    assert errors(dod(policy(), result_)) == {"UNKNOWN_FAILED_COUNT"}


def test_a1_1_failed_tests_without_declared_tolerance_default_to_zero() -> None:
    policy_ = policy()
    del policy_["checks"][0]["expected"]["max_failed"]
    result_ = result()
    result_["results"][0]["failed_tests"] = 1
    assert errors(dod(policy_, result_)) == {"TEST_FAILURES_EXCEEDED"}
    result_["results"][0]["failed_tests"] = 0
    assert dod(policy_, result_) == []


def test_a1_1_command_exit_code_defaults_to_zero() -> None:
    policy_ = policy()
    del policy_["checks"][0]["expected"]["exit_code"]
    result_ = result()
    result_["results"][0]["exit_code"] = 1
    assert errors(dod(policy_, result_)) == {"FALSE_GREEN"}


def test_a1_1_command_pass_without_exit_code_is_unknown() -> None:
    result_ = result()
    del result_["results"][0]["exit_code"]
    assert errors(dod(policy(), result_)) == {"UNKNOWN_EXIT_CODE"}


@pytest.mark.parametrize("kind", ["manual", "inspection"])
def test_a1_1_test_category_requires_a_command_check(kind: str) -> None:
    policy_ = policy()
    policy_["checks"][0]["kind"] = kind
    del policy_["checks"][0]["command"]
    assert errors(workflow.dod_policy_findings(policy_)) == {"DOD_TEST_KIND_INVALID"}
    assert list(validator("DEFINITION_OF_DONE").iter_errors(policy_))


def test_a1_1_manual_test_check_is_not_a_behavioral_check() -> None:
    policy_ = policy()
    policy_["checks"] = [{
        "id": "DOD-MANUAL", "kind": "manual", "category": "test", "description": "Read the log.",
        "required_for": ["L2"],
    }]
    found = errors(workflow.dod_policy_findings(policy_))
    assert {"DOD_TEST_KIND_INVALID", "DOD_NO_BEHAVIORAL_CHECK", "DOD_TEST_SELECTOR_MISSING", "DOD_MIN_EXECUTED_MISSING"} <= found


def test_a1_1_measurement_check_requires_a_threshold() -> None:
    policy_ = policy()
    del policy_["checks"][1]["thresholds"]
    assert "DOD_MEASUREMENT_THRESHOLD_MISSING" in errors(workflow.dod_policy_findings(policy_))
    assert list(validator("DEFINITION_OF_DONE").iter_errors(policy_))
    policy_["checks"][1]["thresholds"] = []
    assert "DOD_MEASUREMENT_THRESHOLD_MISSING" in errors(workflow.dod_policy_findings(policy_))


def test_a1_1_duplicate_measurement_names_are_rejected_not_last_wins() -> None:
    result_ = result()
    result_["results"][1]["measurements"] = [
        {"name": "line_coverage", "value": 10, "unit": "percent"},
        {"name": "line_coverage", "value": 99, "unit": "percent"},
    ]
    found = errors(dod(policy(), result_))
    assert "DOD_MEASUREMENT_DUPLICATE" in found
    assert "THRESHOLD_FAILED" in found  # the first value is used, the later one cannot overwrite it


def test_a1_1_not_available_is_recorded_as_error_with_notes() -> None:
    instance = fx("definition_of_done_result.not_available")
    assert not list(validator("DEFINITION_OF_DONE_RESULT").iter_errors(instance))
    assert instance["results"][1]["notes"] == "NOT_AVAILABLE"
    assert codes(dod(policy(), instance)) == {"REQUIRED_CHECK_NOT_EXECUTED"}


# ---------------------------------------------------------------------------
# A1.2 Result bound to policy, baseline, task and subject
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("field, value, code", [
    ("policy_id", "DODPOL-9999", "DOD_POLICY_MISMATCH"),
    ("baseline_ref", "BASELINE-9999", "BASELINE_MISMATCH"),
    ("task_id", "AAV-9999", "TASK_MISMATCH"),
])
def test_a1_2_result_must_match_policy_identity(field: str, value: str, code: str) -> None:
    result_ = result()
    result_[field] = value
    assert codes(dod(policy(), result_)) == {code}


def test_a1_2_task_mismatch_only_when_policy_names_a_task() -> None:
    policy_ = policy()
    del policy_["task_id"]
    result_ = result()
    result_["task_id"] = "AAV-9999"
    assert dod(policy_, result_) == []


def test_a1_2_current_subject_defaults_to_result_subject_digest() -> None:
    result_ = result()
    for item in result_["results"]:
        item["subject_digest_before"] = item["subject_digest_after"] = OTHER
    found = dod(policy(), result_)  # no explicit current subject
    assert codes(found) == {"STALE_RESULT"}
    assert len(found) == 2


def test_a1_2_result_subject_must_equal_explicit_current_subject() -> None:
    result_ = result()
    found = dod(policy(), result_, current_subject_digest=OTHER)
    assert "subject_digest" in {item.get("path") for item in found if item["code"] == "STALE_RESULT"}


def test_a1_2_subject_change_during_execution_is_reported_once_per_check() -> None:
    result_ = result()
    result_["results"][0]["subject_digest_after"] = OTHER
    assert codes(dod(policy(), result_)) == {"SUBJECT_CHANGED"}
    result_["results"][0]["subject_digest_before"] = "sha256:" + "7" * 64
    assert codes(dod(policy(), result_)) == {"SUBJECT_CHANGED", "STALE_RESULT"}


# ---------------------------------------------------------------------------
# A1.3 required_for
# ---------------------------------------------------------------------------

def test_a1_3_check_not_required_at_policy_risk_is_not_missing() -> None:
    policy_ = policy()
    policy_["risk_level"] = "L1"  # DOD-COVERAGE is required for L2+ only
    result_ = result()
    result_["results"].pop()
    assert dod(policy_, result_) == []
    policy_["risk_level"] = "L2"
    assert codes(dod(policy_, result_)) == {"MISSING_CHECK"}


def test_a1_3_optional_check_that_fails_is_a_warning_only() -> None:
    policy_ = policy()
    policy_["risk_level"] = "L1"
    result_ = result()
    result_["results"][1]["status"] = "fail"
    found = dod(policy_, result_)
    assert codes(found) == {"OPTIONAL_CHECK_NOT_PASSED"}
    assert workflow.findings_status(found) == "admitted"


def test_a1_3_behavioral_check_must_be_required_at_policy_risk() -> None:
    policy_ = policy()
    policy_["risk_level"] = "L1"
    policy_["checks"] = [
        {**policy_["checks"][0], "required_for": ["L3", "L4"]},
        command_check("DOD-BUILD", "build"),
    ]
    assert "DOD_NO_BEHAVIORAL_CHECK" in errors(workflow.dod_policy_findings(policy_))


# ---------------------------------------------------------------------------
# A1.4 / A1.5 Policy errors reported once; no duplicate threshold findings
# ---------------------------------------------------------------------------

def test_a1_4_invalid_policy_yields_one_dod_policy_invalid_finding() -> None:
    policy_ = policy()
    policy_["checks"][0]["command"]["shell"] = True
    del policy_["checks"][0]["expected"]["min_executed"]
    policy_errors = errors(workflow.dod_policy_findings(policy_))
    assert len(policy_errors) == 2
    found = dod(policy_, result())
    assert [item["code"] for item in found] == ["DOD_POLICY_INVALID"]
    assert found[0]["errors"] == 2


def test_a1_add3_policy_short_circuit_never_evaluates_results() -> None:
    policy_ = policy()
    policy_["schema_version"] = "0.9"
    garbage = {"results": [{"check_id": "DOD-NOPE"}, 5]}
    assert codes(dod(policy_, garbage)) == {"DOD_POLICY_INVALID"}


def test_a1_5_missing_measurement_reports_threshold_not_applied_once() -> None:
    result_ = result()
    result_["results"][1]["measurements"] = []
    found = [item for item in dod(policy(), result_) if item["code"] == "THRESHOLD_NOT_APPLIED"]
    assert len(found) == 1
    assert found[0]["metric"] == "line_coverage"


def test_a1_add3_unknown_test_count_is_rejected() -> None:
    result_ = result()
    del result_["results"][0]["executed_tests"]
    assert codes(dod(policy(), result_)) == {"UNKNOWN_TEST_COUNT"}


def test_a1_add3_zero_tests_is_rejected() -> None:
    result_ = result()
    result_["results"][0]["executed_tests"] = 2  # min_executed is 3
    assert codes(dod(policy(), result_)) == {"TEST_ZERO"}


# ---------------------------------------------------------------------------
# A1.6 Stage-aware trace
# ---------------------------------------------------------------------------

def test_a1_6_trace_types_match_schema() -> None:
    schema = json.loads((SCHEMAS / "TRACE_GRAPH.schema.json").read_text(encoding="utf-8"))
    assert set(schema["$defs"]["node"]["properties"]["type"]["enum"]) == workflow.TRACE_NODE_TYPES
    assert set(schema["$defs"]["edge"]["properties"]["relation"]["enum"]) == workflow.TRACE_RELATIONS


@pytest.mark.parametrize("stage", ["build", "gate_2"])
def test_a1_6_no_baselined_requirement_is_baseline_missing(stage: str) -> None:
    graph = trace_fx()
    for node in graph["nodes"]:
        if node["type"] == "requirement":
            node["state"] = "approved"
            del node["baseline_id"]
    assert "BASELINE_MISSING" in errors(workflow.trace_graph_findings(graph, stage))


@pytest.mark.parametrize("relation", ["implements", "verifies"])
@pytest.mark.parametrize("field, value", [("requirement_revision", "2"), ("baseline_id", "BASELINE-2")])
def test_a1_6_edge_revision_must_match_requirement(relation: str, field: str, value: str) -> None:
    graph = trace_fx()
    edge = next(item for item in graph["edges"] if item["relation"] == relation)
    edge[field] = value
    found = errors(workflow.trace_graph_findings(graph, "gate_2"))
    assert "TRACE_REVISION_MISMATCH" in found
    assert ("REQUIREMENT_NOT_IMPLEMENTED" if relation == "implements" else "REQUIREMENT_NOT_TESTED") in found


def test_a1_6_duplicate_node_id_is_rejected() -> None:
    graph = trace_fx()
    graph["nodes"].append({"id": "ART-1", "type": "test_case", "revision": "9", "state": "validated"})
    found = workflow.trace_graph_findings(graph, "gate_2")
    assert errors(found) == {"TRACE_DUPLICATE_NODE_ID"}


def test_a1_6_unknown_node_type_and_relation_are_rejected() -> None:
    graph = trace_fx()
    graph["nodes"].append({"id": "XYZ-1", "type": "wish", "revision": "1", "state": "validated"})
    graph["edges"].append({"source": "XYZ-1", "target": "REQ-1", "relation": "loves"})
    assert {"TRACE_NODE_TYPE_INVALID", "TRACE_RELATION_INVALID"} <= errors(workflow.trace_graph_findings(graph, "gate_1"))


@pytest.mark.parametrize("edge", [
    {"source": "REQ-1", "target": "ART-1", "relation": "derived_from"},
    {"source": "ART-1", "target": "REQ-1", "relation": "includes"},
    {"source": "ART-1", "target": "SIG-1", "relation": "included_in"},
    {"source": "REL-1", "target": "OBS-1", "relation": "triggers"},
    {"source": "TC-1", "target": "REQ-1", "relation": "implements", "requirement_revision": "1", "baseline_id": "BASELINE-1"},
    {"source": "ART-1", "target": "REQ-1", "relation": "verifies", "requirement_revision": "1", "baseline_id": "BASELINE-1"},
    {"source": "ART-1", "target": "TC-1", "relation": "evaluates"},
    {"source": "INC-1", "target": "REQ-1", "relation": "evaluates_change_to"},
])
def test_a1_6_edge_endpoint_types_are_checked(edge: dict) -> None:
    graph = trace_fx()
    graph["edges"].append(edge)
    assert "TRACE_EDGE_TYPE_INVALID" in errors(workflow.trace_graph_findings(graph, "gate_1"))


def test_a1_6_requirement_chain_does_not_satisfy_gate_1_source_lineage() -> None:
    graph = trace_fx()
    graph["nodes"].append({"id": "REQ-2", "type": "requirement", "revision": "1", "state": "gate_1"})
    graph["edges"].append({"source": "REQ-2", "target": "REQ-1", "relation": "derived_from"})
    found = errors(workflow.trace_graph_findings(graph, "gate_1"))
    assert {"TRACE_EDGE_TYPE_INVALID", "REQUIREMENT_SOURCE_MISSING"} <= found


def test_a1_6_build_inclusion_must_come_from_a_baseline_node() -> None:
    graph = trace_fx()
    for edge in graph["edges"]:
        if edge["relation"] == "includes":
            edge["source"] = "REL-1"
    assert "BASELINE_INCLUSION_MISSING" in errors(workflow.trace_graph_findings(graph, "build"))


def test_a1_6_release_may_include_its_payload() -> None:
    graph = trace_fx()
    graph["edges"] = [edge for edge in graph["edges"] if edge["relation"] != "included_in"]
    assert "RELEASE_PAYLOAD_INCOMPLETE" in errors(workflow.trace_graph_findings(graph, "release"))
    graph["edges"].append({"source": "REL-1", "target": "ART-1", "relation": "includes"})
    assert workflow.trace_graph_findings(graph, "release") == []


def test_a1_6_incident_must_identify_a_change_request_or_finding() -> None:
    graph = trace_fx()
    for edge in graph["edges"]:
        if edge["relation"] == "identifies":
            edge["target"] = "SIG-1"
    assert "INCIDENT_UNTRACED" in errors(workflow.trace_graph_findings(graph, "operate"))


def test_a1_6_supporting_artifact_traced_to_approved_change_request_is_not_orphan() -> None:
    graph = trace_fx()
    graph["nodes"].append({"id": "ART-2", "type": "artifact", "revision": "1", "state": "validated"})
    graph["edges"].append({"source": "ART-2", "target": "EVD-1", "relation": "evidenced_by"})
    assert "ORPHAN_ARTIFACT" in errors(workflow.trace_graph_findings(graph, "gate_2"))
    graph["edges"].append({"source": "ART-2", "target": "CR-1", "relation": "satisfies"})
    assert workflow.trace_graph_findings(graph, "gate_2") == []


def test_a1_add2_artifact_implementing_only_a_draft_requirement_is_orphan() -> None:
    graph = trace_fx()
    graph["nodes"] += [
        {"id": "REQ-2", "type": "requirement", "revision": "1", "state": "draft"},
        {"id": "ART-2", "type": "artifact", "revision": "1", "state": "validated"},
        {"id": "TC-2", "type": "test_case", "revision": "1", "state": "validated"},
    ]
    graph["edges"] += [
        {"source": "ART-2", "target": "REQ-2", "relation": "implements", "requirement_revision": "1"},
        {"source": "TC-2", "target": "REQ-2", "relation": "verifies", "requirement_revision": "1"},
        {"source": "ART-2", "target": "EVD-1", "relation": "evidenced_by"},
    ]
    found = errors(workflow.trace_graph_findings(graph, "gate_2"))
    assert {"ORPHAN_ARTIFACT", "ORPHAN_TEST"} <= found


def test_a1_add3_orphan_test_and_unimplemented_requirement() -> None:
    graph = trace_fx()
    graph["nodes"].append({"id": "TC-2", "type": "test_case", "revision": "1", "state": "validated"})
    assert errors(workflow.trace_graph_findings(graph, "gate_2")) == {"ORPHAN_TEST"}

    graph = trace_fx()
    graph["edges"] = [edge for edge in graph["edges"] if edge["relation"] != "implements"]
    assert "REQUIREMENT_NOT_IMPLEMENTED" in errors(workflow.trace_graph_findings(graph, "gate_2"))


@pytest.mark.parametrize("stage", workflow.TRACE_STAGES)
def test_a1_add3_trace_endpoint_missing(stage: str) -> None:
    graph = trace_fx()
    graph["edges"].append({"source": "REQ-1", "target": "SRC-404", "relation": "derived_from"})
    assert errors(workflow.trace_graph_findings(graph, stage)) == {"TRACE_ENDPOINT_MISSING"}


# ---------------------------------------------------------------------------
# A1.7 Write-scope overlap; A1.add1 whole-tree globs
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("left, right, overlap", [
    ("docs", "docs/**", True),
    ("src", "src/*.py", True),
    ("**/*.py", "src/*.py", True),
    ("src/*.py", "src/slug.py", True),  # glob matches the path (A1.add3)
    ("src", "src/slug.py", True),  # nested directory (A1.add3)
    ("src/slug.py", "src", True),
    ("src/**", "src/pkg/*.py", True),
    ("src/a", "src/ab", False),
    ("src/a.py", "lib/b.py", False),
    ("src/*.py", "lib/*.py", False),
])
def test_a1_7_scope_paths_overlap(left: str, right: str, overlap: bool) -> None:
    assert workflow.scope_paths_overlap(left, right) is overlap
    assert workflow.scope_paths_overlap(right, left) is overlap


def _parallel_plan(left_scope: list[str], right_scope: list[str]) -> dict:
    plan = fx("execution_plan.positive")
    plan["nodes"][0]["write_scope"] = left_scope
    plan["nodes"][1]["write_scope"] = right_scope
    plan["nodes"][1]["depends_on"] = []
    return plan


@pytest.mark.parametrize("left, right", [("docs", "docs/**"), ("src", "src/*.py"), ("src/slug.py", "src/*.py")])
def test_a1_7_plan_reports_overlap_between_path_and_glob(left: str, right: str) -> None:
    assert "WRITE_SCOPE_OVERLAP" in codes(workflow.execution_plan_findings(_parallel_plan([left], [right])))


@pytest.mark.parametrize("scope", ["**/*.py", "*.py", "*", "**", "[ab]/x.py", ".", "./", "src/../x", "/etc/passwd", "~/x", "C:/x", "a\\b"])
def test_a1_add1_whole_tree_or_escaping_scopes_are_rejected(scope: str) -> None:
    plan = fx("execution_plan.positive")
    plan["nodes"][0]["write_scope"] = [scope]
    assert "WRITE_SCOPE_INVALID" in codes(workflow.execution_plan_findings(plan))
    assert list(validator("EXECUTION_PLAN").iter_errors(plan))


@pytest.mark.parametrize("scope", ["src/**", "src/*.py", "src/slug.py", ".github/workflows/ci.yml"])
def test_a1_add1_bounded_globs_are_allowed(scope: str) -> None:
    plan = fx("execution_plan.positive")
    plan["nodes"][0]["write_scope"] = [scope]
    assert workflow.execution_plan_findings(plan) == []
    assert not list(validator("EXECUTION_PLAN").iter_errors(plan))


def test_a1_add3_cycle_and_resource_conflict_are_rejected() -> None:
    plan = fx("execution_plan.positive")
    plan["nodes"][0]["depends_on"] = ["TASK-2"]
    found = workflow.execution_plan_findings(plan)
    assert codes(found) == {"TASK_CYCLE"}
    assert "TASK-1 -> TASK-2 -> TASK-1" in found[0]["message"]

    plan = _parallel_plan(["src/a.py"], ["docs/b.md"])
    plan["nodes"][0]["resources"] = ["db:migration-1"]
    plan["nodes"][1]["resources"] = ["db:migration-1"]
    assert codes(workflow.execution_plan_findings(plan)) == {"RESOURCE_CONFLICT"}
    plan["nodes"][1]["depends_on"] = ["TASK-1"]
    assert workflow.execution_plan_findings(plan) == []


def test_a1_add3_skipped_tests_on_a_pass_are_rejected() -> None:
    result_ = result()
    result_["results"][0]["skipped_tests"] = 1
    assert codes(dod(policy(), result_)) == {"TEST_SELECTION_INCOMPLETE"}


def test_a1_add3_transitive_dependency_allows_overlap() -> None:
    plan = fx("execution_plan.positive")
    plan["nodes"].append({
        "id": "TASK-3", "requirements": ["REQ-0042@2"], "depends_on": ["TASK-2"],
        "write_scope": ["src/slug.py"], "expected_evidence": ["test_execution", "observed_test_outcome"],
    })
    assert workflow.execution_plan_findings(plan) == []  # TASK-3 -> TASK-2 -> TASK-1
    plan["nodes"][1]["depends_on"] = []
    assert "WRITE_SCOPE_OVERLAP" in codes(workflow.execution_plan_findings(plan))


# ---------------------------------------------------------------------------
# A1.8 Malformed input produces findings, never an exception
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("mutate, code", [
    (lambda n: n.update(depends_on=None), "DEPENDENCY_TYPE"),
    (lambda n: n.update(depends_on=[{"id": "TASK-2"}]), "DEPENDENCY_TYPE"),
    (lambda n: n.update(depends_on=[["TASK-2"]]), "DEPENDENCY_TYPE"),
    (lambda n: n.update(write_scope=None), "WRITE_SCOPE_MISSING"),
    (lambda n: n.update(write_scope=[{"path": "src"}]), "WRITE_SCOPE_INVALID"),
    (lambda n: n.update(resources=[{"name": "db"}]), "RESOURCE_INVALID"),
    (lambda n: n.update(resources="db"), "RESOURCE_TYPE"),
    (lambda n: n.update(expected_evidence=5), "EXPECTED_EVIDENCE_MISSING"),
    (lambda n: n.update(expected_evidence=[{"x": 1}]), "PLAN_FIELD_TYPE"),
    (lambda n: n.update(id=["TASK-1"]), "PLAN_NODE_ID_INVALID"),
    (lambda n: n.update(budget=[1]), "BUDGET_TYPE"),
])
def test_a1_8_malformed_plan_nodes_produce_findings(mutate, code: str) -> None:
    plan = fx("execution_plan.positive")
    mutate(plan["nodes"][0])
    assert code in codes(workflow.execution_plan_findings(plan))
    workflow.execution_plan_frontier(plan)


@pytest.mark.parametrize("plan", [None, [], "plan", {"nodes": None}, {"nodes": [5, None, {"id": ["x"]}]}])
def test_a1_8_malformed_plan_roots_do_not_raise(plan) -> None:
    assert workflow.findings_status(workflow.execution_plan_findings(plan)) == "rejected"
    assert workflow.execution_plan_frontier(plan) == []


def test_a1_8_frontier_skips_malformed_nodes() -> None:
    plan = fx("execution_plan.positive")
    plan["nodes"] += [5, {"id": "TASK-9", "depends_on": None}, {"id": "TASK-8", "depends_on": [{"a": 1}]}]
    assert workflow.execution_plan_frontier(plan) == ["TASK-1"]


@pytest.mark.parametrize("graph", [
    None, [], {"nodes": None, "edges": None}, {"nodes": [{"id": ["A"]}], "edges": []},
    {"nodes": [{"id": "REQ-1", "type": "requirement"}], "edges": [{"source": ["REQ-1"], "target": "X", "relation": "derived_from"}]},
    {"nodes": [5, "x"], "edges": "y"},
])
@pytest.mark.parametrize("stage", workflow.TRACE_STAGES)
def test_a1_8_malformed_trace_records_do_not_raise(graph, stage: str) -> None:
    assert workflow.trace_stage_status(graph, stage)["status"] == "rejected"


def test_a1_8_malformed_trace_entries_are_trace_record_invalid() -> None:
    graph = trace_fx()
    graph["nodes"].append({"id": ["X"]})
    graph["edges"].append({"source": ["REQ-1"], "target": "SRC-1", "relation": "derived_from"})
    found = workflow.trace_graph_findings(graph, "gate_1")
    assert codes(found) == {"TRACE_RECORD_INVALID"}
    assert len(found) == 2


@pytest.mark.parametrize("mutate", [
    lambda p: p["checks"][0].update(kind=["command"]),
    lambda p: p["checks"][0].update(category=["test"]),
    lambda p: p["checks"][0].update(id=["DOD-X"]),
    lambda p: p["checks"][0].update(required_for=[["L2"]]),
    lambda p: p["checks"][0].update(expected=[1]),
    lambda p: p["checks"][0].update(allow_write_scope=[{"a": 1}]),
    lambda p: p["checks"][0].update(command={"argv": ["x"], "cwd": ["."]}),
    lambda p: p["checks"][1]["thresholds"][0].update(operator=["ge"]),
    lambda p: p["checks"][1].update(thresholds=[5]),
    lambda p: p.update(checks=[5]),
])
def test_a1_8_malformed_policy_does_not_raise(mutate) -> None:
    policy_ = policy()
    mutate(policy_)
    assert errors(workflow.dod_policy_findings(policy_))
    assert codes(dod(policy_, result())) == {"DOD_POLICY_INVALID"}


@pytest.mark.parametrize("mutate", [
    lambda r: r["results"][0].update(check_id=["DOD-TESTS"]),
    lambda r: r["results"][0].update(status=["pass"]),
    lambda r: r["results"][0].update(measurements=[5, {"name": ["x"], "value": 1}]),
    lambda r: r["results"][0].update(executed_tests="5"),
    lambda r: r["results"][0].update(failed_tests="0"),
    lambda r: r["results"].append(None),
    lambda r: r.update(results=None),
])
def test_a1_8_malformed_result_does_not_raise(mutate) -> None:
    result_ = result()
    mutate(result_)
    assert errors(dod(policy(), result_))


@pytest.mark.parametrize("bad", [None, [], "x"])
def test_a1_8_non_object_policy_and_result(bad) -> None:
    assert errors(workflow.dod_policy_findings(bad))
    assert codes(dod(policy(), bad)) == {"DOD_RESULT_TYPE"}


# ---------------------------------------------------------------------------
# A1.9 Doc example, cwd/allow_write_scope normalisation, threshold units
# ---------------------------------------------------------------------------

def test_a1_9_doc_plan_example_declares_schema_version() -> None:
    text = DOC.read_text(encoding="utf-8")
    block = re.search(r"```yaml\n(.*?)```", text, re.S).group(1)
    example = yaml.safe_load(block)
    assert example["schema_version"] == "1.0"
    assert errors(workflow.execution_plan_findings(example)) <= {"PLAN_DIGEST_INVALID"}  # digests elided as sha256:...


@pytest.mark.parametrize("cwd, ok", [(".", True), ("sub/dir", True), ("/abs", False), ("..", False), ("a/../..", False), ("src/*", False), ("C:/x", False)])
def test_a1_9_command_cwd_is_normalised(cwd: str, ok: bool) -> None:
    policy_ = policy()
    policy_["checks"][0]["command"]["cwd"] = cwd
    assert ("DOD_CWD_INVALID" not in codes(workflow.dod_policy_findings(policy_))) is ok
    assert (not list(validator("DEFINITION_OF_DONE").iter_errors(policy_))) is ok


@pytest.mark.parametrize("scope", ["/tmp", "../x", "**/*.py", "."])
def test_a1_9_allow_write_scope_is_normalised(scope: str) -> None:
    policy_ = policy()
    policy_["checks"][0]["allow_write_scope"] = [scope]
    assert "DOD_WRITE_SCOPE_INVALID" in codes(workflow.dod_policy_findings(policy_))
    assert list(validator("DEFINITION_OF_DONE").iter_errors(policy_))


@pytest.mark.parametrize("unit", ["ratio", None])
def test_a1_9_threshold_unit_must_match_measurement_unit(unit) -> None:
    result_ = result()
    measurement = result_["results"][1]["measurements"][0]
    if unit is None:
        del measurement["unit"]
    else:
        measurement["unit"] = unit
    assert codes(dod(policy(), result_)) == {"THRESHOLD_UNIT_MISMATCH"}


def test_a1_9_threshold_without_unit_accepts_any_measurement_unit() -> None:
    policy_ = policy()
    del policy_["checks"][1]["thresholds"][0]["unit"]
    result_ = result()
    result_["results"][1]["measurements"][0]["unit"] = "ratio"
    assert dod(policy_, result_) == []


# ---------------------------------------------------------------------------
# A1.10 Focused single-defect fixtures
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("name, code", [
    ("false_green", "FALSE_GREEN"),
    ("failed_tests", "TEST_FAILURES_EXCEEDED"),
    ("policy_mismatch", "DOD_POLICY_MISMATCH"),
    ("not_available", "REQUIRED_CHECK_NOT_EXECUTED"),
])
def test_a1_10_focused_dod_result_fixture(name: str, code: str) -> None:
    instance = fx(f"definition_of_done_result.{name}")
    assert not list(validator("DEFINITION_OF_DONE_RESULT").iter_errors(instance))
    assert codes(dod(policy(), instance)) == {code}


def test_a1_10_focused_policy_and_plan_fixtures() -> None:
    manual = fx("definition_of_done.manual_test")
    assert codes(workflow.dod_policy_findings(manual)) == {"DOD_TEST_KIND_INVALID"}
    assert list(validator("DEFINITION_OF_DONE").iter_errors(manual))
    glob_plan = fx("execution_plan.whole_tree_glob")
    assert codes(workflow.execution_plan_findings(glob_plan)) == {"WRITE_SCOPE_INVALID"}
    assert list(validator("EXECUTION_PLAN").iter_errors(glob_plan))


def test_a1_10_existing_negative_result_fixture_still_fails() -> None:
    assert errors(dod(policy(), fx("definition_of_done_result.negative")))


# ---------------------------------------------------------------------------
# A1.11 D3 ownership, canonical file names, templates valid
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("name", ["DEFINITION_OF_DONE.python.yaml", "DEFINITION_OF_DONE.js.yaml"])
def test_a1_11_dod_templates_are_owned_by_test_designer(name: str) -> None:
    instance = template(name)
    assert instance["owner_role"] == "test-designer"
    assert not list(validator("DEFINITION_OF_DONE").iter_errors(instance))
    assert workflow.dod_policy_findings(instance) == []


def test_a1_11_plan_and_result_templates_are_schema_valid() -> None:
    assert not list(validator("EXECUTION_PLAN").iter_errors(template("EXECUTION_PLAN.example.yaml")))
    result_ = template("DEFINITION_OF_DONE_RESULT.example.yaml")
    assert not list(validator("DEFINITION_OF_DONE_RESULT").iter_errors(result_))
    assert dod(template("DEFINITION_OF_DONE.python.yaml"), result_) == []


def test_a1_11_doc_states_d3_and_canonical_file_names() -> None:
    text = DOC.read_text(encoding="utf-8")
    assert "test-designer" in text and "agile-v-pipeline" in text
    assert "--policy .agile-v/DEFINITION_OF_DONE.yaml" in text
    assert "--result .agile-v/DEFINITION_OF_DONE_RESULT.yaml" in text
    assert "DOD.yaml" not in text and "DOD_RESULT.yaml" not in text


def test_a1_doc_lists_every_finding_code_emitted_by_a1_sections() -> None:
    source = (ROOT / "contracts" / "workflow.py").read_text(encoding="utf-8")
    start = source.index("# Execution plans (schemas/EXECUTION_PLAN.schema.json)")
    end = source.index("# Workflow status projection")
    emitted = set(re.findall(r'finding\(\s*"([A-Z0-9_]+)"', source[start:end]))
    documented = set(re.findall(r"`([A-Z][A-Z0-9_]+)`", DOC.read_text(encoding="utf-8")))
    assert emitted - documented == set()
