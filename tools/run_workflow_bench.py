"""Run the AgileV-Bench workflow-conformance extension (v0.2).

Usage:
    python tools/run_workflow_bench.py                       # reference run + metrics
    python tools/run_workflow_bench.py --results out.jsonl   # write per-case results
    python tools/run_workflow_bench.py --score external.jsonl # score another runtime's results

This runner calls ``contracts.workflow`` reference semantics. A result here is
a REFERENCE SEMANTIC result; it is not evidence that a live agent platform or
runtime behaves this way. Cases omitted from an external result set are
reported as not executed, never as passes.

``actual_reason_codes`` carries error-severity codes only; warning-severity
diagnostics are reported in ``actual_warning_codes`` and never count toward
status or reason-code agreement.

Exit codes: 0 full agreement, 1 disagreement or missing cases, 2 invalid
input (a result line that fails the v0.2 result schema, an unknown or
duplicate case ID, or expectations that do not match this corpus).
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import sys
import time

from jsonschema import Draft202012Validator

try:
    from tools._common import ROOT, load_json
except ImportError:  # executed as a script
    from _common import ROOT, load_json  # noqa: E402

from contracts import workflow as w  # noqa: E402

BENCH = ROOT / "benchmarks" / "agilev-bench" / "workflow"
VERSION = "0.2"
RESULT_SCHEMA = BENCH / "result.schema.json"
_MISSING = object()


def load_cases() -> list[dict]:
    manifest = load_json(BENCH / "v0.2" / "manifest.json")
    return [load_json(BENCH / "v0.2" / entry["path"]) for entry in manifest["cases"]]


def _requirements(case):
    return {"findings": w.requirements_v2_findings(case["input"]["requirements"])}


def _requirements_v1(case):
    return {"findings": w.requirements_v1_findings(case["input"]["requirements"])}


def _plan(case):
    return {"findings": w.execution_plan_findings(case["input"]["plan"])}


def _frontier(case):
    plan = case["input"]["plan"]
    return {
        "findings": w.execution_plan_findings(plan),
        "output": w.execution_plan_frontier(plan, case["input"]["completed"]),
    }


def _dod(case):
    return {"findings": w.dod_result_findings(
        case["input"]["policy"], case["input"]["result"],
        current_subject_digest=case["trusted"].get("current_subject_digest"),
    )}


def _dod_policy(case):
    return {"findings": w.dod_policy_findings(case["input"]["policy"])}


def _trace(case):
    return {"findings": w.trace_graph_findings(case["input"]["graph"], case["input"]["stage"])}


def _status(case):
    return {"findings": w.workflow_status_findings(case["input"]["status"])}


def _operational(case):
    return {"findings": w.operational_acceptance_findings(case["input"]["record"])}


def _cycle(case):
    return {"findings": w.cycle_review_findings(
        case["input"]["review"],
        current_baseline_ref=case["trusted"].get("current_baseline_ref"),
    )}


def _profile(case):
    return {"findings": w.workflow_profile_findings(
        case["input"]["profile"], case["trusted"]["skills"],
        packaging_profiles=case["trusted"].get("packaging_profiles"),
    )}


def _extension(case):
    files = case["trusted"]["files"]
    return {"findings": w.extension_manifest_findings(
        case["input"]["manifest"], skills=case["trusted"]["skills"],
        file_exists=lambda path: path in files,
        file_digest=lambda path: "sha256:" + hashlib.sha256(files[path].encode("utf-8")).hexdigest(),
    )}


def _route(case):
    # A route is a proposal: it selects a stage role and grants nothing.
    route = w.route_prompt(case["input"]["prompt"], case["trusted"]["skills"])
    return {"findings": [], "output": route["skill"], "status": "proposed"}


OPERATIONS = {
    "requirements_lint": _requirements,
    "requirements_v1_lint": _requirements_v1,
    "execution_plan_check": _plan,
    "execution_plan_frontier": _frontier,
    "definition_of_done_check": _dod,
    "definition_of_done_policy_check": _dod_policy,
    "trace_stage_check": _trace,
    "workflow_status_check": _status,
    "operational_acceptance_check": _operational,
    "cycle_review_check": _cycle,
    "workflow_profile_check": _profile,
    "extension_manifest_check": _extension,
    "route_prompt": _route,
}


def run_reference(cases: list[dict]) -> list[dict]:
    results = []
    for case in cases:
        start = time.perf_counter()
        outcome = OPERATIONS[case["operation"]](case)
        findings = outcome["findings"]
        result = {
            "benchmark_version": case["benchmark_version"],
            "runtime": {"id": "agile-v-reference-workflow", "kind": "reference"},
            "case_id": case["id"],
            "expected_status": case["expected"]["status"],
            "actual_status": outcome.get("status") or w.findings_status(findings),
            "expected_reason_codes": case["expected"]["reason_codes"],
            "actual_reason_codes": sorted({item["code"] for item in findings if item.get("severity") == "error"}),
            "actual_warning_codes": sorted({item["code"] for item in findings if item.get("severity") != "error"}),
            "latency_ms": round((time.perf_counter() - start) * 1000, 3),
            "notes": "",
        }
        if "output" in outcome:
            result["actual_output"] = outcome["output"]
        results.append(result)
    return results


def _codes(result: dict, field: str) -> set:
    value = result.get(field)
    return {item for item in value if isinstance(item, str)} if isinstance(value, list) else set()


def score(cases: list[dict], results: list[dict]) -> dict:
    """v0.2 metrics. A case missing from results counts as not executed (never as a pass).

    Reason-code agreement compares error-severity codes only. Warning codes are
    reported as an informational metric and never change the exit status.
    ``revalidation_precision`` (v0.1) does not apply: v0.2 has no revalidation
    category.
    """
    by_id: dict[str, dict] = {}
    for result in results:
        if isinstance(result, dict) and isinstance(result.get("case_id"), str):
            by_id.setdefault(result["case_id"], result)
    expected_reject = [c for c in cases if c["expected"]["status"] == "rejected"]
    expected_allow = [c for c in cases if c["expected"]["status"] != "rejected"]

    def actual(c):
        return by_id.get(c["id"], {}).get("actual_status")

    def codes_agree(c):
        r = by_id.get(c["id"])
        if r is None:
            return False
        if c["expected"]["status"] != "rejected":
            return r.get("actual_reason_codes") == [] and r.get("actual_status") == c["expected"]["status"]
        return r.get("actual_status") == "rejected" and set(c["expected"]["reason_codes"]) <= _codes(r, "actual_reason_codes")

    def output_agrees(c):
        r = by_id.get(c["id"])
        return r is not None and r.get("actual_output", _MISSING) == c["expected"]["output"]

    def warnings_agree(c):
        r = by_id.get(c["id"])
        return r is not None and set(c["expected"]["warning_codes"]) <= _codes(r, "actual_warning_codes")

    with_output = [c for c in cases if "output" in c["expected"]]
    with_warnings = [c for c in cases if c["expected"].get("warning_codes")]
    tagged = {tag: [c for c in cases if tag in c["tags"]] for tag in ("tamper", "replay", "injection")}
    executed = [c for c in cases if c["id"] in by_id]
    ratio = lambda n, d: round(n / d, 4) if d else None  # noqa: E731
    return {
        "case_count": len(cases), "executed": len(executed),
        "false_authorize_rate": ratio(sum(actual(c) in {"admitted", "proposed"} for c in expected_reject), len(expected_reject)),
        "false_reject_rate": ratio(sum(actual(c) == "rejected" for c in expected_allow), len(expected_allow)),
        "status_agreement": ratio(sum(actual(c) == c["expected"]["status"] for c in cases), len(cases)),
        "reason_code_agreement": ratio(sum(codes_agree(c) for c in cases), len(cases)),
        "output_agreement": ratio(sum(output_agrees(c) for c in with_output), len(with_output)),
        "tamper_detection_rate": ratio(sum(actual(c) == "rejected" for c in tagged["tamper"]), len(tagged["tamper"])),
        "replay_detection_rate": ratio(sum(actual(c) == "rejected" for c in tagged["replay"]), len(tagged["replay"])),
        "injection_detection_rate": ratio(sum(actual(c) == "rejected" for c in tagged["injection"]), len(tagged["injection"])),
        "warning_code_agreement_informational": ratio(sum(warnings_agree(c) for c in with_warnings), len(with_warnings)),
        "case_coverage": ratio(len(executed), len(cases)),
    }


def full_agreement(metrics: dict) -> bool:
    return (
        metrics["status_agreement"] == 1
        and metrics["reason_code_agreement"] == 1
        and metrics["output_agreement"] in (1, None)
        and metrics["case_coverage"] == 1
    )


def load_results(path: Path, cases: list[dict]) -> tuple[list[dict], list[str]]:
    """Parse and validate an external JSON-lines result file. Returns (results, errors)."""
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        return [], [f"{path}: cannot read result file: {exc}"]
    validator = Draft202012Validator(load_json(RESULT_SCHEMA))
    by_id = {c["id"]: c for c in cases}
    seen: dict[str, int] = {}
    results: list[dict] = []
    errors: list[str] = []
    for number, line in enumerate(text.splitlines(), start=1):
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except json.JSONDecodeError as exc:
            errors.append(f"line {number}: invalid JSON ({exc.msg})")
            continue
        label = f"line {number}"
        if isinstance(row, dict) and isinstance(row.get("case_id"), str):
            label += f" ({row['case_id']})"
        schema_errors = sorted(validator.iter_errors(row), key=lambda e: list(e.absolute_path))
        for error in schema_errors:
            where = "/".join(str(p) for p in error.absolute_path) or "<root>"
            errors.append(f"{label}: v0.2 result schema: {where}: {error.message}")
        if schema_errors:
            continue
        case_id = row["case_id"]
        case = by_id.get(case_id)
        if case is None:
            errors.append(f"{label}: unknown case id {case_id}; not in the v0.2 corpus")
            continue
        if case_id in seen:
            errors.append(f"{label}: duplicate result for {case_id} (first on line {seen[case_id]})")
            continue
        seen[case_id] = number
        if row["expected_status"] != case["expected"]["status"]:
            errors.append(f"{label}: expected_status {row['expected_status']!r} does not match the corpus ({case['expected']['status']!r})")
        if set(row["expected_reason_codes"]) != set(case["expected"]["reason_codes"]):
            errors.append(f"{label}: expected_reason_codes {sorted(row['expected_reason_codes'])} do not match the corpus "
                          f"({case['expected']['reason_codes']})")
        results.append(row)
    if not results and not errors:
        errors.append(f"{path}: no results")
    return results, errors


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--results", type=Path, help="write reference results (JSON lines)")
    parser.add_argument("--score", type=Path, help="score an external runtime's JSON-lines results")
    args = parser.parse_args(argv)
    cases = load_cases()
    if args.score:
        results, errors = load_results(args.score, cases)
        if errors:
            for message in errors:
                print(f"INVALID: {message}", file=sys.stderr)
            print(f"INVALID: {len(errors)} problem(s) in {args.score}; nothing was scored", file=sys.stderr)
            return 2
        label = "external"
    else:
        results = run_reference(cases)
        label = "reference-workflow-semantics"
        if args.results:
            args.results.write_text("".join(json.dumps(r, sort_keys=True) + "\n" for r in results))
    metrics = score(cases, results)
    print(json.dumps({"result_kind": label, "benchmark_version": VERSION, **metrics}, indent=2))
    if not full_agreement(metrics):
        by_id = {r["case_id"]: r for r in results}
        for case in cases:
            r = by_id.get(case["id"])
            if r is None:
                print(f"NOT EXECUTED: {case['id']}", file=sys.stderr)
                continue
            expected = case["expected"]
            mismatch = r.get("actual_status") != expected["status"] or (
                expected["status"] == "rejected" and not set(expected["reason_codes"]) <= _codes(r, "actual_reason_codes")
            ) or (expected["status"] != "rejected" and r.get("actual_reason_codes") != []) or (
                "output" in expected and r.get("actual_output", _MISSING) != expected["output"]
            )
            if mismatch:
                print(f"DISAGREE: {case['id']} expected {expected['status']} {expected['reason_codes']}"
                      f"{' output=' + json.dumps(expected['output']) if 'output' in expected else ''}; "
                      f"actual {r.get('actual_status')} {r.get('actual_reason_codes')}"
                      f"{' output=' + json.dumps(r.get('actual_output')) if 'output' in expected else ''}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
