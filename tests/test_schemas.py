"""Executable contracts for canonical Agile-V evidence artifacts."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCHEMAS = ROOT / "schemas"
FIXTURES = ROOT / "tests" / "fixtures" / "schemas"
LEGACY_CATALOG = {
    "AGENT_DELEGATION_RECORD", "AGENT_TOOL_RECORD", "AI_RUN_MANIFEST",
    "APPROVAL", "ARTIFACT_INDEX", "CHECKPOINT", "EVIDENCE_BUNDLE",
    "REQUIREMENTS", "RISK_REGISTER", "TEST_SPEC", "TRACE_GRAPH",
    "VALIDATION_REPORT", "VERIFICATION_RESULT",
}
GATE_RECORD_CATALOG = {
    "BUILD_MANIFEST", "CONTROL_MATRIX", "EVAL_RESULTS", "POLICY",
    "VERIFICATION_SUMMARY",
}
QUALIFICATION_CATALOG = {
    "QUALIFICATION_PLAN", "SYSTEM_DESCRIPTION", "SYSTEM_BASELINE",
    "QUALIFICATION_PROTOCOL", "QUALIFICATION_EXECUTION",
    "QUALIFICATION_DEVIATION", "QUALIFICATION_SUMMARY",
    "REQUALIFICATION_ASSESSMENT",
}
EVIDENCE_V2_CATALOG = {"EVIDENCE_BUNDLE.v2"}
GATE_RECEIPT_CATALOG = {"GATE_RECEIPT", "APPROVAL.v2"}
EXCEPTION_CATALOG = {"EXCEPTION_DECISION"}
REVALIDATION_CATALOG = {"REVALIDATION_ASSESSMENT"}
RISK_V2_CATALOG = {"RISK_ASSESSMENT"}
GOVERNANCE_CATALOG = {"GOVERNANCE_CONVERSION"}
SKILL_STATUS_CATALOG = {"SKILL_STATUS"}
EVIDENCE_PROPERTY_CATALOG = {"EVIDENCE_SOURCE_PROFILE", "EVIDENCE_PROPERTY_PROFILE"}
TRUST_BOUNDARY_CATALOG = {"AGENT_DELEGATION_RECORD.v2", "CONTEXT_SOURCE_PROFILE", "RUNTIME_COMPATIBILITY",
                          "AGILE_V_TELEMETRY_EVENT"}
FORMAL_CATALOG = {"FORMAL_PROOF_EVIDENCE"}
WORKFLOW_CATALOG = {
    "REQUIREMENTS.v2", "EXECUTION_PLAN", "WORKFLOW_STATUS", "DEFINITION_OF_DONE",
    "DEFINITION_OF_DONE_RESULT", "OPERATIONAL_ACCEPTANCE", "CYCLE_REVIEW",
}
WORKFLOW_FIXTURES = {
    "REQUIREMENTS.v2": "requirements_v2",
    "EXECUTION_PLAN": "execution_plan",
    "WORKFLOW_STATUS": "workflow_status",
    "DEFINITION_OF_DONE": "definition_of_done",
    "DEFINITION_OF_DONE_RESULT": "definition_of_done_result",
    "OPERATIONAL_ACCEPTANCE": "operational_acceptance",
    "CYCLE_REVIEW": "cycle_review",
}
CATALOG = TRUST_BOUNDARY_CATALOG | LEGACY_CATALOG | GATE_RECORD_CATALOG | QUALIFICATION_CATALOG | EVIDENCE_V2_CATALOG | GATE_RECEIPT_CATALOG | EXCEPTION_CATALOG | REVALIDATION_CATALOG | RISK_V2_CATALOG | GOVERNANCE_CATALOG | SKILL_STATUS_CATALOG | EVIDENCE_PROPERTY_CATALOG | WORKFLOW_CATALOG | FORMAL_CATALOG


def _load(path: Path) -> dict[str, object]:
    return json.loads(path.read_text(encoding="utf-8"))


def _validator(name: str):
    jsonschema = pytest.importorskip("jsonschema")
    schema = _load(SCHEMAS / f"{name}.schema.json")
    jsonschema.Draft202012Validator.check_schema(schema)
    return jsonschema.Draft202012Validator(schema, format_checker=jsonschema.FormatChecker())


def test_schema_catalog_is_complete_and_json() -> None:
    found = {path.name.removesuffix(".schema.json") for path in SCHEMAS.glob("*.schema.json")}
    assert found == CATALOG
    for name in CATALOG:
        schema = _load(SCHEMAS / f"{name}.schema.json")
        assert schema["$schema"] == "https://json-schema.org/draft/2020-12/schema"
        assert schema["$id"]
        _validator(name)


@pytest.mark.parametrize("fixture_name, valid", [("positive", True), ("negative", False)])
def test_schema_fixtures(fixture_name: str, valid: bool) -> None:
    fixtures = _load(FIXTURES / f"{fixture_name}.json")
    assert set(fixtures) == LEGACY_CATALOG
    for name, instance in fixtures.items():
        errors = list(_validator(name).iter_errors(instance))
        assert bool(errors) is not valid, f"{fixture_name} fixture for {name}: {[e.message for e in errors]}"
        if valid and name == "TRACE_GRAPH":
            _assert_trace_graph_semantics(instance)


@pytest.mark.parametrize("fixture_name, valid", [("positive", True), ("negative", False)])
def test_qualification_schema_fixtures(fixture_name: str, valid: bool) -> None:
    fixtures = _load(FIXTURES / f"qualification.{fixture_name}.json")
    assert set(fixtures) == QUALIFICATION_CATALOG
    for name, instance in fixtures.items():
        errors = list(_validator(name).iter_errors(instance))
        assert bool(errors) is not valid, f"{fixture_name} fixture for {name}: {[e.message for e in errors]}"


@pytest.mark.parametrize("schema_name, stem", sorted(WORKFLOW_FIXTURES.items()))
@pytest.mark.parametrize("fixture_name, valid", [("positive", True), ("negative", False)])
def test_workflow_schema_fixtures(schema_name: str, stem: str, fixture_name: str, valid: bool) -> None:
    instance = _load(FIXTURES / f"{stem}.{fixture_name}.json")
    errors = list(_validator(schema_name).iter_errors(instance))
    assert bool(errors) is not valid, f"{fixture_name} fixture for {schema_name}: {[e.message for e in errors]}"


def test_trace_graph_semantic_references_and_unique_node_ids() -> None:
    graph = _canonical_trace_graph()
    _assert_trace_graph_semantics(graph)


def _assert_trace_graph_semantics(graph: dict[str, object]) -> None:
    nodes = graph["nodes"]
    node_ids = [node["id"] for node in nodes]
    assert len(node_ids) == len(set(node_ids)), "TRACE_GRAPH node IDs must be unique"
    by_id = {node["id"]: node for node in nodes}
    for edge in graph["edges"]:
        if edge["source"] not in by_id or edge["target"] not in by_id:
            raise ValueError("TRACE_GRAPH edge endpoint does not identify a declared node")
        source = by_id[edge["source"]]
        target = by_id[edge["target"]]
        relation = edge["relation"]
        expected_pairs = {
            "implements": ("artifact", "requirement"),
            "verifies": ("test_case", "requirement"),
            "evaluates": ("verification", ("artifact", "test_case")),
        }
        if relation in expected_pairs:
            source_type, target_types = expected_pairs[relation]
            if source["type"] != source_type or target["type"] not in (
                target_types if isinstance(target_types, tuple) else (target_types,)
            ):
                raise ValueError(f"TRACE_GRAPH {relation} edge has invalid node types")
        if relation in {"implements", "verifies"}:
            if target["state"] != "baselined":
                raise ValueError(f"TRACE_GRAPH {relation} target must be baselined")
            if edge["requirement_revision"] != target["revision"]:
                raise ValueError(f"TRACE_GRAPH {relation} revision does not match requirement")
            if edge["baseline_id"] != target.get("baseline_id"):
                raise ValueError(f"TRACE_GRAPH {relation} baseline does not match requirement")


def _canonical_trace_graph() -> dict[str, object]:
    return _load(FIXTURES / "positive.json")["TRACE_GRAPH"]


def test_trace_graph_rejects_unknown_endpoints_semantically() -> None:
    graph = _canonical_trace_graph()
    graph["edges"][0]["target"] = "MISSING-1"
    with pytest.raises(ValueError, match="endpoint"):
        _assert_trace_graph_semantics(graph)


@pytest.mark.parametrize(
    ("edge_index", "field", "value", "message"),
    [
        (1, "source", "TC-1", "invalid node types"),
        (2, "source", "ART-1", "invalid node types"),
        (1, "requirement_revision", "2", "revision does not match"),
        (1, "baseline_id", "BASELINE-2", "baseline does not match"),
    ],
)
def test_trace_graph_rejects_invalid_canonical_lineage(
    edge_index: int, field: str, value: str, message: str,
) -> None:
    graph = _canonical_trace_graph()
    graph["edges"][edge_index][field] = value
    with pytest.raises(ValueError, match=message):
        _assert_trace_graph_semantics(graph)


@pytest.mark.parametrize(
    "template, schema_name",
    [("AI_RUN_MANIFEST.yaml", "AI_RUN_MANIFEST"),
     ("AGENT_TOOL_RECORD.yaml", "AGENT_TOOL_RECORD"),
     ("AGENT_DELEGATION_RECORD.yaml", "AGENT_DELEGATION_RECORD")],
)
def test_yaml_templates_are_schema_valid(template: str, schema_name: str) -> None:
    yaml = pytest.importorskip("yaml")
    instance = yaml.safe_load((ROOT / "templates" / template).read_text(encoding="utf-8"))
    assert not list(_validator(schema_name).iter_errors(instance))


@pytest.mark.parametrize(
    "template, schema_name",
    [("agile-v/POLICY.example.yaml", "POLICY"),
     ("agile-v/CONTROL_MATRIX.example.yaml", "CONTROL_MATRIX"),
     ("agile-v/GATE_RECEIPT.example.yaml", "GATE_RECEIPT"),
     ("agile-v/APPROVAL.v2.example.yaml", "APPROVAL.v2"),
     ("agile-v/REQUIREMENTS.v2.example.yaml", "REQUIREMENTS.v2"),
     ("agile-v/EXECUTION_PLAN.example.yaml", "EXECUTION_PLAN"),
     ("agile-v/DEFINITION_OF_DONE.python.yaml", "DEFINITION_OF_DONE"),
     ("agile-v/DEFINITION_OF_DONE.js.yaml", "DEFINITION_OF_DONE"),
     ("agile-v/DEFINITION_OF_DONE_RESULT.example.yaml", "DEFINITION_OF_DONE_RESULT"),
     ("agile-v/OPERATIONAL_ACCEPTANCE.example.yaml", "OPERATIONAL_ACCEPTANCE"),
     ("agile-v/CYCLE_REVIEW.example.yaml", "CYCLE_REVIEW"),
     ("agile-v/WORKFLOW_STATUS.example.json", "WORKFLOW_STATUS")],
)
def test_runtime_yaml_templates_are_schema_valid(template: str, schema_name: str) -> None:
    yaml = pytest.importorskip("yaml")
    instance = yaml.safe_load((ROOT / "templates" / template).read_text(encoding="utf-8"))
    assert not list(_validator(schema_name).iter_errors(instance))
