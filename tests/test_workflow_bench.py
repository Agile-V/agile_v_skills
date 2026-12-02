"""AgileV-Bench v0.2 workflow-conformance extension: integrity and reproducibility."""
from __future__ import annotations

import ast
from copy import deepcopy
import json

import pytest
from jsonschema import Draft202012Validator

from contracts import workflow
from tools import build_workflow_bench, run_workflow_bench
from tools._common import ROOT, dump_json, load_json, sha256_bytes
from tools.run_workflow_bench import BENCH, load_cases, run_reference, score

CASES = load_cases()
RESULTS = {r["case_id"]: r for r in run_reference(CASES)}
SCHEMA = load_json(BENCH / "workflow-benchmark.schema.json")
RESULT_SCHEMA = load_json(BENCH / "result.schema.json")
MANIFEST = load_json(BENCH / "v0.2" / "manifest.json")
CATEGORIES = {
    "workflow-requirements", "workflow-plan", "workflow-dod", "workflow-trace",
    "workflow-status", "workflow-operations", "workflow-evolve",
    "workflow-profiles", "workflow-extensions", "workflow-routing",
}


def test_case_count_and_categories():
    assert len(CASES) == MANIFEST["case_count"] == 106
    assert MANIFEST["benchmark_version"] == "0.2"
    assert MANIFEST["extends"] == "v0.1"
    assert MANIFEST["released"] is True
    assert set(MANIFEST["categories"]) == CATEGORIES
    assert sum(MANIFEST["categories"].values()) == len(CASES)


def test_every_operation_is_covered_and_runnable():
    operations = set(SCHEMA["properties"]["operation"]["enum"])
    assert operations == set(run_workflow_bench.OPERATIONS)
    assert operations == {case["operation"] for case in CASES}


def test_cases_validate_against_schema():
    validator = Draft202012Validator(SCHEMA)
    for case in CASES:
        assert not list(validator.iter_errors(case)), case["id"]


@pytest.mark.parametrize("mutate", [
    pytest.param(lambda c: c.update(operation="cycle_review_check"), id="category-operation-mismatch"),
    pytest.param(lambda c: c.update(id="AVB-WFTRACE-099"), id="id-prefix-category-mismatch"),
    pytest.param(lambda c: c.update(id="AVB-FAKE-001"), id="non-workflow-id"),
    pytest.param(lambda c: c["expected"].update(reason_codes=["TASK_CYCLE"]), id="admitted-with-reason"),
    pytest.param(lambda c: c["expected"].update(output=["TASK-1"]), id="output-on-check-operation"),
    pytest.param(lambda c: c["input"].pop("plan"), id="input-shape"),
])
def test_case_schema_ties_category_operation_and_id(mutate):
    validator = Draft202012Validator(SCHEMA)
    case = deepcopy(next(c for c in CASES if c["id"] == "AVB-WFPLAN-001"))
    mutate(case)
    assert list(validator.iter_errors(case))


def test_case_schema_requires_output_for_output_operations():
    validator = Draft202012Validator(SCHEMA)
    for case_id in ("AVB-WFPLAN-013", "AVB-WFROUTE-001"):
        case = deepcopy(next(c for c in CASES if c["id"] == case_id))
        del case["expected"]["output"]
        assert list(validator.iter_errors(case)), case_id


def test_manifest_digests_and_corpus_digest():
    listed = set()
    for entry in MANIFEST["cases"]:
        path = BENCH / "v0.2" / entry["path"]
        assert path.exists(), entry["path"]
        case = load_json(path)
        assert sha256_bytes(dump_json(case).encode()) == entry["sha256"], entry["id"]
        assert path.read_text() == dump_json(case), f"{entry['id']} is not canonical"
        listed.add(path)
    actual = {p for p in (BENCH / "v0.2" / "cases").rglob("*.json")}
    assert actual == listed
    corpus = sha256_bytes("".join(
        f"{e['path']}\0{e['sha256']}\n" for e in sorted(MANIFEST["cases"], key=lambda e: e["path"])
    ).encode())
    assert corpus == MANIFEST["corpus_digest"]


def test_committed_corpus_matches_generator():
    assert build_workflow_bench.write_corpus(check=True)


def test_generator_imports_no_contracts_module():
    tree = ast.parse((ROOT / "tools" / "build_workflow_bench.py").read_text())
    imported = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported |= {alias.name for alias in node.names}
        elif isinstance(node, ast.ImportFrom):
            imported.add(node.module or "")
            imported |= {f"{node.module}.{alias.name}" for alias in node.names}
        elif isinstance(node, ast.Call) and getattr(node.func, "id", None) == "__import__":
            imported |= {arg.value for arg in node.args if isinstance(arg, ast.Constant)}
    offending = {name for name in imported if name == "contracts" or name.startswith("contracts.")}
    assert not offending, offending


def test_generator_digest_matches_the_record_digest_contract():
    scope = load_json(ROOT / "tests" / "fixtures" / "schemas" / "requirements_v2.positive.json")["scope"]
    assert build_workflow_bench.digest_of(scope) == workflow.record_digest(scope)


@pytest.mark.parametrize("case", CASES, ids=lambda case: case["id"])
def test_reference_reproduces_declared_expectation(case):
    result = RESULTS[case["id"]]
    assert result["actual_status"] == case["expected"]["status"]
    if case["expected"]["status"] == "rejected":
        assert set(case["expected"]["reason_codes"]) <= set(result["actual_reason_codes"])
    else:
        assert result["actual_reason_codes"] == []
    if "output" in case["expected"]:
        assert result["actual_output"] == case["expected"]["output"]


@pytest.mark.parametrize("case", CASES, ids=lambda case: case["id"])
def test_reference_emits_no_collateral_codes(case):
    """Each case isolates its rule: the reference emits exactly the declared error and warning codes."""
    result = RESULTS[case["id"]]
    assert result["actual_reason_codes"] == sorted(case["expected"]["reason_codes"])
    assert result["actual_warning_codes"] == sorted(case["expected"].get("warning_codes", []))


def test_warning_codes_never_appear_as_reason_codes():
    for case in CASES:
        result = RESULTS[case["id"]]
        assert not set(result["actual_reason_codes"]) & set(result["actual_warning_codes"]), case["id"]
    admitted_with_warning = [c for c in CASES if c["expected"]["status"] == "admitted" and c["expected"].get("warning_codes")]
    assert len(admitted_with_warning) >= 5


def test_results_validate_against_result_schema():
    assert MANIFEST["result_schema"] == "../result.schema.json"
    assert (BENCH / "v0.2" / MANIFEST["result_schema"]).resolve() == (BENCH / "result.schema.json").resolve()
    assert RESULT_SCHEMA["properties"]["benchmark_version"] == {"const": "0.2"}
    validator = Draft202012Validator(RESULT_SCHEMA)
    for result in RESULTS.values():
        assert not list(validator.iter_errors(result)), result["case_id"]


def test_reference_metrics():
    metrics = score(CASES, list(RESULTS.values()))
    assert metrics["false_authorize_rate"] == 0
    assert metrics["false_reject_rate"] == 0
    assert metrics["status_agreement"] == 1
    assert metrics["reason_code_agreement"] == 1
    assert metrics["output_agreement"] == 1
    assert metrics["tamper_detection_rate"] == 1
    assert metrics["replay_detection_rate"] == 1
    assert metrics["injection_detection_rate"] == 1
    assert metrics["case_coverage"] == 1
    assert "revalidation_precision" not in metrics


def test_adversarial_tags_are_present():
    for tag in ("tamper", "replay", "injection"):
        tagged = [c for c in CASES if tag in c["tags"]]
        assert tagged, tag
        assert all(c["expected"]["status"] == "rejected" for c in tagged), tag


def test_missing_results_never_count_as_passes():
    partial = [r for cid, r in RESULTS.items() if cid != CASES[0]["id"]]
    metrics = score(CASES, partial)
    assert metrics["case_coverage"] < 1
    assert metrics["status_agreement"] < 1
    assert not run_workflow_bench.full_agreement(metrics)


def test_always_admit_runtime_is_caught():
    fake = [dict(r, actual_status="admitted", actual_reason_codes=[]) for r in RESULTS.values()]
    metrics = score(CASES, fake)
    assert metrics["false_authorize_rate"] == 1
    assert metrics["tamper_detection_rate"] == 0
    assert metrics["status_agreement"] < 1


def test_score_never_raises_on_missing_fields():
    stripped = [{"case_id": r["case_id"]} for r in RESULTS.values()]
    metrics = score(CASES, stripped)
    assert metrics["status_agreement"] == 0
    assert metrics["reason_code_agreement"] == 0
    assert metrics["output_agreement"] == 0


def test_route_output_null_is_not_a_missing_output():
    case = next(c for c in CASES if c["id"] == "AVB-WFROUTE-006")
    assert case["expected"]["output"] is None
    rows = [dict(r) for r in RESULTS.values()]
    for row in rows:
        if row["case_id"] == case["id"]:
            del row["actual_output"]
    assert score(CASES, rows)["output_agreement"] < 1


# ---------------------------------------------------------------------------
# CLI: --score validates input (exit 2), disagreement exits 1, agreement 0
# ---------------------------------------------------------------------------

def _write(tmp_path, rows, name="results.jsonl"):
    path = tmp_path / name
    path.write_text("".join((row if isinstance(row, str) else json.dumps(row, sort_keys=True)) + "\n" for row in rows))
    return path


def _reference_rows():
    return [deepcopy(RESULTS[c["id"]]) for c in CASES]


def _run(path, capsys):
    code = run_workflow_bench.main(["--score", str(path)])
    return code, capsys.readouterr()


def test_cli_reference_run_and_results_round_trip(tmp_path, capsys):
    out = tmp_path / "ref.jsonl"
    assert run_workflow_bench.main(["--results", str(out)]) == 0
    capsys.readouterr()
    code, captured = _run(out, capsys)
    assert code == 0, captured.err
    assert json.loads(captured.out)["status_agreement"] == 1


def test_cli_agreement_without_warning_reporting(tmp_path, capsys):
    rows = _reference_rows()
    for row in rows:
        row.pop("actual_warning_codes", None)
    code, captured = _run(_write(tmp_path, rows), capsys)
    assert code == 0, captured.err


def test_cli_always_admit_exits_1(tmp_path, capsys):
    rows = [dict(r, actual_status="admitted", actual_reason_codes=[]) for r in _reference_rows()]
    code, captured = _run(_write(tmp_path, rows), capsys)
    assert code == 1
    assert json.loads(captured.out)["false_authorize_rate"] == 1
    assert "DISAGREE" in captured.err


def test_cli_warnings_reported_as_reason_codes_disagree(tmp_path, capsys):
    rows = _reference_rows()
    for row in rows:
        row["actual_reason_codes"] = sorted(set(row["actual_reason_codes"]) | set(row.get("actual_warning_codes", [])))
    code, captured = _run(_write(tmp_path, rows), capsys)
    assert code == 1
    assert json.loads(captured.out)["reason_code_agreement"] < 1


def test_cli_partial_results_exit_1(tmp_path, capsys):
    code, captured = _run(_write(tmp_path, _reference_rows()[1:]), capsys)
    assert code == 1
    assert "NOT EXECUTED" in captured.err


def _invalid_cases():
    def v01(rows):
        rows[0]["benchmark_version"] = "0.1"
        return rows

    def wrong_expected(rows):
        target = next(r for r in rows if r["expected_status"] == "rejected")
        target["expected_status"] = "admitted"
        return rows

    def wrong_expected_codes(rows):
        target = next(r for r in rows if r["expected_status"] == "rejected")
        target["expected_reason_codes"] = ["SOMETHING_ELSE"]
        return rows

    def fake_id(rows):
        return rows + [dict(rows[0], case_id="AVB-FAKE-001")]

    def unknown_id(rows):
        return rows + [dict(rows[0], case_id="AVB-WFFAKE-001")]

    def duplicate(rows):
        bad = dict(next(r for r in rows if r["expected_status"] == "rejected"), actual_status="admitted", actual_reason_codes=[])
        return rows + [bad]

    def missing_field(rows):
        del rows[0]["actual_reason_codes"]
        return rows

    def malformed_line(rows):
        return rows + ['{"case_id": "AVB-WFDOD-001",']

    def v01_file(rows):
        return [dict(r, benchmark_version="0.1", case_id=f"AVB-AIPROV-{i + 1:03d}") for i, r in enumerate(rows[:3])]

    return {
        "v0.1-row": (v01, "benchmark_version"),
        "wrong-expected-status": (wrong_expected, "expected_status"),
        "wrong-expected-reason-codes": (wrong_expected_codes, "expected_reason_codes"),
        "non-workflow-case-id": (fake_id, "case_id"),
        "unknown-case-id": (unknown_id, "unknown case id"),
        "duplicate-result": (duplicate, "duplicate result"),
        "missing-actual-reason-codes": (missing_field, "actual_reason_codes"),
        "malformed-json": (malformed_line, "invalid JSON"),
        "v0.1-file": (v01_file, "benchmark_version"),
    }


@pytest.mark.parametrize("name", sorted(_invalid_cases()))
def test_cli_invalid_results_exit_2_with_message(tmp_path, capsys, name):
    mutate, needle = _invalid_cases()[name]
    code, captured = _run(_write(tmp_path, mutate(_reference_rows())), capsys)
    assert code == 2
    assert "INVALID" in captured.err and needle in captured.err
    assert captured.out == ""


def test_cli_empty_and_missing_files_exit_2(tmp_path, capsys):
    empty = tmp_path / "empty.jsonl"
    empty.write_text("\n")
    code, captured = _run(empty, capsys)
    assert code == 2 and "no results" in captured.err
    code, captured = _run(tmp_path / "absent.jsonl", capsys)
    assert code == 2 and "cannot read" in captured.err


# ---------------------------------------------------------------------------
# v0.1 boundary
# ---------------------------------------------------------------------------

def test_v01_corpus_is_still_immutable():
    assert (ROOT / "benchmarks" / "agilev-bench" / "VERSION").read_text().strip() == "0.1"
    v01 = load_json(ROOT / "benchmarks" / "agilev-bench" / "manifests" / "v0.1.json")
    assert v01["benchmark_version"] == "0.1"
    assert v01["case_count"] == 108
    assert v01["corpus_digest"].startswith("sha256:")
    assert load_json(ROOT / "benchmarks" / "agilev-bench" / "result.schema.json")["properties"]["benchmark_version"] == {"const": "0.1"}


def test_cases_are_self_contained_json():
    for case in CASES:
        text = json.dumps(case)
        assert "contracts.workflow" not in text
        assert "lambda" not in text


# v0.2 was frozen with its first release (v3.11.0). Changing any case must
# produce a new corpus version instead of editing this digest.
FROZEN_V02_CORPUS_DIGEST = "sha256:8d86ac21378999e98faac4ab0616023efc2813ae101ca95b629d8a08b68e827d"


def test_released_v02_corpus_is_frozen():
    assert MANIFEST["released"] is True
    assert MANIFEST["corpus_digest"] == FROZEN_V02_CORPUS_DIGEST
