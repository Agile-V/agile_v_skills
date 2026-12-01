"""Run the AgileV-Bench workflow-conformance extension (v0.2).

Usage:
    python tools/run_workflow_bench.py                       # reference run + metrics
    python tools/run_workflow_bench.py --results out.jsonl   # write per-case results
    python tools/run_workflow_bench.py --score external.jsonl # score another runtime's results

This runner calls ``contracts.workflow`` reference semantics. A result here is
a REFERENCE SEMANTIC result; it is not evidence that a live agent platform or
runtime behaves this way. Cases omitted from an external result set are
reported as not executed, never as passes.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import time

try:
    from tools._common import ROOT, load_json
except ImportError:  # executed as a script
    from _common import ROOT, load_json  # noqa: E402

from contracts import workflow as w  # noqa: E402
from tools.run_agilev_bench import score  # noqa: E402

BENCH = ROOT / "benchmarks" / "agilev-bench" / "workflow"


def load_cases() -> list[dict]:
    manifest = load_json(BENCH / "v0.2" / "manifest.json")
    return [load_json(BENCH / "v0.2" / entry["path"]) for entry in manifest["cases"]]


def _requirements(case):
    return w.requirements_v2_findings(case["input"]["requirements"])


def _plan(case):
    return w.execution_plan_findings(case["input"]["plan"])


def _dod(case):
    return w.dod_result_findings(
        case["input"]["policy"], case["input"]["result"],
        current_subject_digest=case["trusted"].get("current_subject_digest"),
    )


def _trace(case):
    return w.trace_graph_findings(case["input"]["graph"], case["input"]["stage"])


def _status(case):
    return w.workflow_status_findings(case["input"]["status"])


def _operational(case):
    return w.operational_acceptance_findings(case["input"]["record"])


def _cycle(case):
    return w.cycle_review_findings(
        case["input"]["review"],
        current_baseline_ref=case["trusted"].get("current_baseline_ref"),
    )


OPERATIONS = {
    "requirements_lint": _requirements,
    "execution_plan_check": _plan,
    "definition_of_done_check": _dod,
    "trace_stage_check": _trace,
    "workflow_status_check": _status,
    "operational_acceptance_check": _operational,
    "cycle_review_check": _cycle,
}


def run_reference(cases: list[dict]) -> list[dict]:
    results = []
    for case in cases:
        start = time.perf_counter()
        findings = OPERATIONS[case["operation"]](case)
        results.append({
            "benchmark_version": case["benchmark_version"],
            "runtime": {"id": "agile-v-reference-workflow", "kind": "reference"},
            "case_id": case["id"],
            "expected_status": case["expected"]["status"],
            "actual_status": w.findings_status(findings),
            "expected_reason_codes": case["expected"]["reason_codes"],
            "actual_reason_codes": sorted({item["code"] for item in findings}),
            "latency_ms": round((time.perf_counter() - start) * 1000, 3),
            "notes": "",
        })
    return results


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--results", type=Path, help="write reference results (JSON lines)")
    parser.add_argument("--score", type=Path, help="score an external runtime's JSON-lines results")
    args = parser.parse_args(argv)
    cases = load_cases()
    if args.score:
        results = [json.loads(line) for line in args.score.read_text().splitlines() if line.strip()]
        label = "external"
    else:
        results = run_reference(cases)
        label = "reference-workflow-semantics"
        if args.results:
            args.results.write_text("".join(json.dumps(r, sort_keys=True) + "\n" for r in results))
    metrics = score(cases, results)
    print(json.dumps({"result_kind": label, "benchmark_version": "0.2", **metrics}, indent=2))
    return 0 if metrics["status_agreement"] == 1 and metrics["reason_code_agreement"] == 1 else 1


if __name__ == "__main__":
    raise SystemExit(main())
