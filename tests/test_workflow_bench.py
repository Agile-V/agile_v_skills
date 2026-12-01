"""AgileV-Bench v0.2 workflow-conformance extension: integrity and reproducibility."""
from __future__ import annotations

import json

import pytest
from jsonschema import Draft202012Validator

from tools import build_workflow_bench
from tools._common import ROOT, dump_json, load_json, sha256_bytes
from tools.run_workflow_bench import BENCH, load_cases, run_reference, score

CASES = load_cases()
RESULTS = {r["case_id"]: r for r in run_reference(CASES)}
SCHEMA = load_json(BENCH / "workflow-benchmark.schema.json")
MANIFEST = load_json(BENCH / "v0.2" / "manifest.json")


def test_case_count_and_categories():
    assert len(CASES) == MANIFEST["case_count"] == 23
    assert MANIFEST["benchmark_version"] == "0.2"
    assert MANIFEST["extends"] == "v0.1"
    assert set(MANIFEST["categories"]) == {
        "workflow-requirements", "workflow-plan", "workflow-dod", "workflow-trace",
        "workflow-status", "workflow-operations", "workflow-evolve",
    }


def test_cases_validate_against_schema():
    validator = Draft202012Validator(SCHEMA)
    for case in CASES:
        assert not list(validator.iter_errors(case)), case["id"]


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


@pytest.mark.parametrize("case", CASES, ids=lambda case: case["id"])
def test_reference_reproduces_declared_expectation(case):
    result = RESULTS[case["id"]]
    assert result["actual_status"] == case["expected"]["status"]
    if case["expected"]["status"] == "rejected":
        assert set(case["expected"]["reason_codes"]) <= set(result["actual_reason_codes"])
    else:
        assert result["actual_reason_codes"] == []


def test_reference_metrics():
    metrics = score(CASES, list(RESULTS.values()))
    assert metrics["false_authorize_rate"] == 0
    assert metrics["false_reject_rate"] == 0
    assert metrics["status_agreement"] == 1
    assert metrics["reason_code_agreement"] == 1
    assert metrics["case_coverage"] == 1


def test_missing_results_never_count_as_passes():
    partial = [r for cid, r in RESULTS.items() if cid != CASES[0]["id"]]
    metrics = score(CASES, partial)
    assert metrics["case_coverage"] < 1
    assert metrics["status_agreement"] < 1


def test_v01_corpus_is_still_immutable():
    assert (ROOT / "benchmarks" / "agilev-bench" / "VERSION").read_text().strip() == "0.1"
    v01 = load_json(ROOT / "benchmarks" / "agilev-bench" / "manifests" / "v0.1.json")
    assert v01["benchmark_version"] == "0.1"
    assert v01["case_count"] == 108
    assert v01["corpus_digest"].startswith("sha256:")


def test_cases_are_self_contained_json():
    for case in CASES:
        text = json.dumps(case)
        assert "contracts.workflow" not in text
        assert "lambda" not in text
