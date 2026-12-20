"""AgileV-Bench formal-assurance extension (v0.3): integrity and reproducibility."""
from __future__ import annotations

import ast
import json

import pytest
from jsonschema import Draft202012Validator

from tools import build_formal_bench, run_formal_bench
from tools._common import ROOT, dump_json, load_json, sha256_bytes

CASES = run_formal_bench.load_cases()
RESULTS = {r["case_id"]: r for r in run_formal_bench.run_reference(CASES)}
SCHEMA = load_json(ROOT / "benchmarks/agilev-bench/formal/formal-benchmark.schema.json")
RESULT_SCHEMA = load_json(ROOT / "benchmarks/agilev-bench/formal/result.schema.json")
MANIFEST = load_json(ROOT / "benchmarks/agilev-bench/formal/v0.3/manifest.json")


def test_case_count_and_manifest():
    assert len(CASES) == MANIFEST["case_count"] == 16
    assert MANIFEST["benchmark_version"] == "0.3"
    assert MANIFEST["released"] is True
    assert MANIFEST["categories"] == {"formal-proof": 16}


def test_cases_validate_against_schema():
    validator = Draft202012Validator(SCHEMA)
    for case in CASES:
        assert not list(validator.iter_errors(case)), case["id"]


def test_manifest_digests_and_corpus_digest():
    listed = set()
    for entry in MANIFEST["cases"]:
        path = ROOT / "benchmarks/agilev-bench/formal/v0.3" / entry["path"]
        assert path.exists(), entry["path"]
        case = load_json(path)
        assert sha256_bytes(dump_json(case).encode()) == entry["sha256"], entry["id"]
        assert path.read_text() == dump_json(case), f"{entry['id']} is not canonical"
        listed.add(path)
    actual = {p for p in (ROOT / "benchmarks/agilev-bench/formal/v0.3/cases").rglob("*.json")}
    assert actual == listed
    corpus = sha256_bytes("".join(
        f"{e['path']}\0{e['sha256']}\n" for e in sorted(MANIFEST["cases"], key=lambda e: e["path"])
    ).encode())
    assert corpus == MANIFEST["corpus_digest"]


def test_committed_corpus_matches_generator():
    assert build_formal_bench.write_corpus(check=True)


def test_generator_imports_no_contracts_module():
    tree = ast.parse((ROOT / "tools/build_formal_bench.py").read_text())
    imported = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported |= {alias.name for alias in node.names}
        elif isinstance(node, ast.ImportFrom):
            imported.add(node.module or "")
            imported |= {f"{node.module}.{alias.name}" for alias in node.names}
    assert not {name for name in imported if name == "contracts" or name.startswith("contracts.")}


@pytest.mark.parametrize("case", CASES, ids=lambda case: case["id"])
def test_reference_reproduces_declared_expectation(case):
    result = RESULTS[case["id"]]
    assert result["actual_status"] == case["expected"]["status"]
    if case["expected"]["status"] == "rejected":
        assert set(case["expected"]["reason_codes"]) <= set(result["actual_reason_codes"])
    else:
        assert result["actual_reason_codes"] == []


def test_results_validate_against_result_schema():
    validator = Draft202012Validator(RESULT_SCHEMA)
    for result in RESULTS.values():
        assert not list(validator.iter_errors(result))


def test_reference_metrics():
    metrics = run_formal_bench.score(CASES, list(RESULTS.values()))
    assert metrics["false_authorize_rate"] == 0 and metrics["false_reject_rate"] == 0
    assert metrics["status_agreement"] == 1 and metrics["reason_code_agreement"] == 1
    assert metrics["case_coverage"] == 1


def test_missing_results_never_count_as_passes():
    partial = [r for cid, r in RESULTS.items() if cid != CASES[0]["id"]]
    metrics = run_formal_bench.score(CASES, partial)
    assert metrics["case_coverage"] < 1 and metrics["status_agreement"] < 1


def test_always_admit_runtime_is_caught():
    fake = [dict(r, actual_status="admitted", actual_reason_codes=[]) for r in RESULTS.values()]
    assert run_formal_bench.score(CASES, fake)["false_authorize_rate"] > 0


def test_cases_are_plain_json_without_code_references():
    for case in CASES:
        text = json.dumps(case)
        assert "contracts.semantics" not in text and "lambda" not in text
