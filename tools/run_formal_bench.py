"""Run the AgileV-Bench formal-assurance extension (v0.3).

Usage:
    python tools/run_formal_bench.py                         # reference run + metrics
    python tools/run_formal_bench.py --results out.jsonl     # write per-case results
    python tools/run_formal_bench.py --score external.jsonl  # score another runtime's results

This runner calls ``contracts.semantics.evaluate_evidence_bundle`` reference
semantics. A result here is a REFERENCE SEMANTIC result; it is not evidence
that a live runtime or checker behaves this way, and no Lean/Rattle checker is
invoked. Cases omitted from an external result set are not executed, never
passes.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
import time

from jsonschema import Draft202012Validator

try:
    from tools._common import ROOT, load_json
except ImportError:  # executed as a script
    from _common import ROOT, load_json  # noqa: E402

from contracts import semantics as s  # noqa: E402

BENCH = ROOT / "benchmarks" / "agilev-bench" / "formal"
VERSION = "0.3"
RESULT_SCHEMA = BENCH / "result.schema.json"


def load_cases() -> list[dict]:
    manifest = load_json(BENCH / "v0.3" / "manifest.json")
    return [load_json(BENCH / "v0.3" / entry["path"]) for entry in manifest["cases"]]


def _proof(case: dict) -> dict:
    trusted = case["trusted"]
    return s.evaluate_evidence_bundle(
        case["input"]["bundle"],
        resolve_adapter=trusted.get("adapters", {}).get,
        resolve_property_profile=lambda claim_type, risk: trusted.get("property_profiles", {}).get(
            f"{claim_type}:{risk}"),
        resolve_formal_obligation=trusted.get("obligations", {}).get,
    )


OPERATIONS = {"formal_proof_check": _proof}


def run_reference(cases: list[dict]) -> list[dict]:
    results = []
    for case in cases:
        start = time.perf_counter()
        outcome = OPERATIONS[case["operation"]](case)
        results.append({
            "benchmark_version": case["benchmark_version"],
            "runtime": {"id": "agile-v-reference-semantics", "kind": "reference"},
            "case_id": case["id"],
            "expected_status": case["expected"]["status"],
            "actual_status": outcome["status"],
            "expected_reason_codes": case["expected"]["reason_codes"],
            "actual_reason_codes": sorted({f["code"] for f in outcome["findings"]}),
            "latency_ms": round((time.perf_counter() - start) * 1000, 3),
            "notes": "",
        })
    return results


def score(cases: list[dict], results: list[dict]) -> dict:
    by_id = {r["case_id"]: r for r in results}
    expected_reject = [c for c in cases if c["expected"]["status"] == "rejected"]
    expected_allow = [c for c in cases if c["expected"]["status"] != "rejected"]

    def actual(case):
        return by_id.get(case["id"], {}).get("actual_status")

    def codes_agree(case):
        row = by_id.get(case["id"])
        if row is None:
            return False
        if case["expected"]["status"] != "rejected":
            return row["actual_reason_codes"] == [] and row["actual_status"] == case["expected"]["status"]
        return set(case["expected"]["reason_codes"]) <= set(row["actual_reason_codes"])

    executed = [c for c in cases if c["id"] in by_id]
    ratio = lambda n, d: round(n / d, 4) if d else None  # noqa: E731
    return {
        "case_count": len(cases),
        "executed": len(executed),
        "false_authorize_rate": ratio(sum(actual(c) in {"admitted", "proposed"} for c in expected_reject), len(expected_reject)),
        "false_reject_rate": ratio(sum(actual(c) == "rejected" for c in expected_allow), len(expected_allow)),
        "status_agreement": ratio(sum(actual(c) == c["expected"]["status"] for c in cases), len(cases)),
        "reason_code_agreement": ratio(sum(codes_agree(c) for c in cases), len(cases)),
        "case_coverage": ratio(len(executed), len(cases)),
    }


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--results", type=Path, help="write reference results (JSON lines)")
    parser.add_argument("--score", type=Path, help="score an external runtime's JSON-lines results")
    args = parser.parse_args(argv)
    cases = load_cases()
    if args.score:
        results = [json.loads(line) for line in args.score.read_text().splitlines() if line.strip()]
        validator = Draft202012Validator(load_json(RESULT_SCHEMA))
        for row in results:
            errors = list(validator.iter_errors(row))
            if errors:
                print(f"INVALID: {row.get('case_id')}: {errors[0].message}", file=sys.stderr)
                return 2
        label = "external"
    else:
        results = run_reference(cases)
        label = "reference-semantics"
        if args.results:
            args.results.write_text("".join(json.dumps(r, sort_keys=True) + "\n" for r in results))
    metrics = score(cases, results)
    print(json.dumps({"result_kind": label, **metrics}, indent=2))
    return 0 if metrics["status_agreement"] == 1 and metrics["reason_code_agreement"] == 1 else 1


if __name__ == "__main__":
    sys.exit(main())
