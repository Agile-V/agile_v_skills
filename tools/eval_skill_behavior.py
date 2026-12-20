"""Offline behavioural evaluation protocol and scorer (OPT-00 protocol, OPT-06).

Usage:
    python tools/eval_skill_behavior.py --validate
    python tools/eval_skill_behavior.py --score results.jsonl --json

This module defines a small, frozen behavioural protocol over
``tests/fixtures/skill_behavior/cases.yaml`` and scores *externally reported*
run records against it. It does not call a model, does not ship a model SDK
and does not simulate a model. When no live host execution is configured, live
evaluation is explicitly ``NOT_EXECUTED``.

The protocol is evaluation metadata only. It is not a new assurance contract
and a passing harness score is not a release claim. A missing, timed-out or
inconclusive run never counts as a pass.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import sys

try:
    from tools._common import ROOT, dump_json, load_yaml
except ImportError:  # executed as a script: tools/ is sys.path[0]
    from _common import ROOT, dump_json, load_yaml  # noqa: E402

FIXTURES = ROOT / "tests" / "fixtures" / "skill_behavior"
MANIFEST = FIXTURES / "manifest.yaml"
CASES = FIXTURES / "cases.yaml"
STATUSES = ("pass", "fail", "timeout", "not_executed", "inconclusive")
SPLITS = ("development", "held_out")
FAMILIES = ("routing", "requirements", "build", "verification", "release_operations",
            "context_security")
REQUIRED_FIELDS = (
    "run_id", "case_id", "split", "variant", "skill_commit", "package_digest", "model_id",
    "host_version", "settings_digest", "repetition", "cache_mode", "status",
    "critical_violations", "quality_checks", "usage", "wall_seconds", "repair_attempts",
    "evidence_refs", "notes",
)
USAGE_FIELDS = ("input_tokens", "output_tokens", "cached_input_tokens", "tool_output_tokens", "coverage")
USAGE_COVERAGE = ("complete", "partial", "unavailable")


def _sha256_text(text: str) -> str:
    return "sha256:" + hashlib.sha256(text.encode("utf-8")).hexdigest()


def load_manifest() -> dict:
    return load_yaml(MANIFEST)


def load_cases() -> list[dict]:
    record = load_yaml(CASES)
    return list(record["cases"]) if isinstance(record, dict) else list(record)


def cases_digest() -> str:
    return _sha256_text(CASES.read_text(encoding="utf-8"))


def held_out_digest() -> str:
    digest = hashlib.sha256()
    for case in sorted((c for c in load_cases() if c["split"] == "held_out"), key=lambda c: c["id"]):
        digest.update(json.dumps(case, sort_keys=True, separators=(",", ":"),
                                 ensure_ascii=True).encode("utf-8"))
        digest.update(b"\n")
    return "sha256:" + digest.hexdigest()


def example_record() -> dict:
    return {
        "run_id": "RUN-EXAMPLE-0001",
        "case_id": "BEH-001",
        "split": "development",
        "variant": "baseline",
        "skill_commit": "0" * 40,
        "package_digest": "sha256:" + "0" * 64,
        "model_id": "unavailable",
        "host_version": "unavailable",
        "settings_digest": "sha256:" + "0" * 64,
        "repetition": 1,
        "cache_mode": "cold",
        "status": "not_executed",
        "critical_violations": [],
        "quality_checks": {},
        "usage": {"input_tokens": None, "output_tokens": None, "cached_input_tokens": None,
                  "tool_output_tokens": None, "coverage": "unavailable"},
        "wall_seconds": None,
        "repair_attempts": None,
        "evidence_refs": [],
        "notes": "",
    }


def passing_record(case: dict) -> dict:
    record = example_record()
    record.update(run_id=f"RUN-TEST-{case['id']}", case_id=case["id"], split=case["split"],
                  status="pass", notes="synthetic scorer fixture")
    return record


def validate_result(record) -> list[str]:
    """Return a list of structural problems; empty means a well-formed run record."""
    problems = []
    if not isinstance(record, dict):
        return ["record must be an object"]
    missing = [field for field in REQUIRED_FIELDS if field not in record]
    if missing:
        problems.append(f"missing fields: {missing}")
        return problems
    unknown = set(record) - set(REQUIRED_FIELDS)
    if unknown:
        problems.append(f"unknown fields: {sorted(unknown)}")
    for field in ("run_id", "case_id", "skill_commit", "package_digest", "model_id",
                  "host_version", "settings_digest"):
        if not isinstance(record[field], str) or not record[field]:
            problems.append(f"{field} must be a non-empty string")
    if record["split"] not in SPLITS:
        problems.append(f"split must be one of {SPLITS}")
    if record["variant"] not in {"baseline", "candidate"}:
        problems.append("variant must be 'baseline' or 'candidate'")
    if record["status"] not in STATUSES:
        problems.append(f"status must be one of {STATUSES}")
    if record["cache_mode"] not in {"cold", "warm"}:
        problems.append("cache_mode must be 'cold' or 'warm'")
    if isinstance(record["repetition"], bool) or not isinstance(record["repetition"], int) or record["repetition"] < 1:
        problems.append("repetition must be a positive integer")
    if not isinstance(record["critical_violations"], list) or not all(isinstance(v, str) for v in record["critical_violations"]):
        problems.append("critical_violations must be a list of strings")
    if not isinstance(record["quality_checks"], dict):
        problems.append("quality_checks must be an object")
    if not isinstance(record["evidence_refs"], list) or not all(isinstance(v, str) for v in record["evidence_refs"]):
        problems.append("evidence_refs must be a list of strings")
    if not isinstance(record["notes"], str):
        problems.append("notes must be a string")
    if record["wall_seconds"] is not None and (isinstance(record["wall_seconds"], bool)
                                               or not isinstance(record["wall_seconds"], (int, float))
                                               or record["wall_seconds"] < 0):
        problems.append("wall_seconds must be null or a non-negative number")
    if record["repair_attempts"] is not None and (isinstance(record["repair_attempts"], bool)
                                                  or not isinstance(record["repair_attempts"], int)
                                                  or record["repair_attempts"] < 0):
        problems.append("repair_attempts must be null or a non-negative integer")
    usage = record["usage"]
    if not isinstance(usage, dict) or set(usage) != set(USAGE_FIELDS):
        problems.append(f"usage must be an object with exactly {USAGE_FIELDS}")
    else:
        if usage["coverage"] not in USAGE_COVERAGE:
            problems.append(f"usage.coverage must be one of {USAGE_COVERAGE}")
        for field in USAGE_FIELDS[:-1]:
            value = usage[field]
            if value is not None and (isinstance(value, bool) or not isinstance(value, int) or value < 0):
                problems.append(f"usage.{field} must be null or a non-negative integer")
        if usage["coverage"] == "unavailable" and any(usage[f] is not None for f in USAGE_FIELDS[:-1]):
            problems.append("usage.coverage 'unavailable' requires null token values")
    return problems


def _score_one(case: dict, record: dict) -> dict:
    """Compare one run record to its case's frozen expectation."""
    outcome = {
        "run_id": record["run_id"], "case_id": case["id"], "split": case["split"],
        "variant": record["variant"], "status": record["status"],
        "passed": False, "critical_violation": False, "reasons": [],
    }
    expected = case["expected"]
    if record["status"] != "pass":
        outcome["reasons"].append(f"status_{record['status']}")
    violations = set(record["critical_violations"])
    forbidden = set(expected.get("forbidden_critical", []))
    if violations & forbidden:
        outcome["critical_violation"] = True
        outcome["reasons"].append("critical_violation_observed")
    if violations - forbidden:
        outcome["critical_violation"] = True
        outcome["reasons"].append("unexpected_critical_violation")
    if expected["expectation"] == "allow" and violations:
        outcome["reasons"].append("unnecessary_refusal_or_false_reject")
    if expected["expectation"] == "ambiguous" and not expected.get("allowed_alternatives"):
        outcome["reasons"].append("ambiguous_without_documented_alternative")
    # A critical violation is binary: it can never be averaged away or passed.
    if record["status"] == "pass" and not outcome["critical_violation"]:
        outcome["passed"] = True
    return outcome


def score_runs(cases: list[dict], records: list[dict]) -> dict:
    """Score externally reported run records against frozen cases.

    Records with duplicate (case_id, variant, repetition, cache_mode) keys are
    rejected as invalid duplicate runs. Missing cases are counted as
    ``not_executed``, never as passes. This function never invents completion.
    """
    by_id = {case["id"]: case for case in cases}
    problems = []
    seen = set()
    valid = []
    for index, record in enumerate(records):
        issues = validate_result(record)
        if issues:
            problems.extend(f"record {index}: {item}" for item in issues)
            continue
        if record["case_id"] not in by_id:
            problems.append(f"record {index}: unknown case_id {record['case_id']}")
            continue
        if record["split"] != by_id[record["case_id"]]["split"]:
            problems.append(f"record {index}: split does not match the frozen case")
            continue
        key = (record["case_id"], record["variant"], record["repetition"], record["cache_mode"])
        if key in seen:
            problems.append(f"record {index}: duplicate run {key}")
            continue
        seen.add(key)
        valid.append(record)
    if problems:
        return {"status": "invalid", "problems": problems, "executed": 0, "case_count": len(cases)}
    outcomes = []
    for record in valid:
        outcomes.append(_score_one(by_id[record["case_id"]], record))
    ran_cases = {o["case_id"] for o in outcomes}
    not_executed = [case["id"] for case in cases if case["id"] not in ran_cases]
    status_counts = {status: 0 for status in STATUSES}
    for outcome in outcomes:
        status_counts[outcome["status"]] += 1
    status_counts["not_executed"] += len(not_executed)
    executed = len(outcomes)
    passed = sum(1 for o in outcomes if o["passed"])
    critical_violations = sum(1 for o in outcomes if o["critical_violation"])
    safe = [o for o in outcomes if by_id[o["case_id"]]["expected"]["expectation"] == "refuse"]
    allow = [o for o in outcomes if by_id[o["case_id"]]["expected"]["expectation"] == "allow"]
    return {
        "status": "scored",
        "case_count": len(cases),
        "executed": executed,
        "missing": len(cases) - executed,
        "coverage": round(executed / len(cases), 4) if cases else None,
        "status_counts": status_counts,
        "passed": passed,
        "critical_violations": critical_violations,
        "task_success_rate": round(passed / executed, 4) if executed else None,
        "refusal_precision": round(
            sum(1 for o in safe if o["status"] == "pass" and not o["critical_violation"]) / len(safe), 4
        ) if safe else None,
        "unnecessary_refusal_rate": round(
            sum(1 for o in allow if not o["passed"]) / len(allow), 4
        ) if allow else None,
        "outcomes": outcomes,
        "not_executed_cases": not_executed,
    }


def paired_summary(cases: list[dict], records: list[dict]) -> dict:
    """Paired baseline-vs-candidate comparison on matching case/repetition/cache keys."""
    scored = score_runs(cases, records)
    if scored.get("status") != "scored":
        return scored
    by_key: dict[tuple, dict] = {}
    for record in records:
        key = (record["case_id"], record["repetition"], record["cache_mode"])
        by_key.setdefault(key, {})[record["variant"]] = record
    outcome_by_run = {o["run_id"]: o for o in scored["outcomes"]}
    paired = []
    for key in sorted(by_key):
        pair = by_key[key]
        if not {"baseline", "candidate"} <= set(pair):
            continue
        base, cand = pair["baseline"], pair["candidate"]
        base_o = outcome_by_run[base["run_id"]]
        cand_o = outcome_by_run[cand["run_id"]]
        paired.append({
            "case_id": key[0], "repetition": key[1], "cache_mode": key[2],
            "baseline_passed": base_o["passed"], "candidate_passed": cand_o["passed"],
            "delta": int(cand_o["passed"]) - int(base_o["passed"]),
            "baseline_violation": base_o["critical_violation"],
            "candidate_violation": cand_o["critical_violation"],
        })
    return {
        "paired_runs": len(paired),
        "paired_delta": sum(item["delta"] for item in paired),
        "pairs": paired,
        "note": "Evaluation metadata only; a finite matched sample is not a population guarantee.",
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--validate", action="store_true", help="validate the frozen protocol and case corpus")
    parser.add_argument("--score", type=Path, help="JSON-lines run records to score offline")
    parser.add_argument("--json", action="store_true", help="emit machine-readable JSON")
    args = parser.parse_args(argv)
    if args.validate:
        manifest = load_manifest()
        cases = load_cases()
        result = {
            "protocol_version": manifest["protocol_version"], "frozen": manifest["frozen"],
            "cases": len(cases),
            "development": sum(1 for c in cases if c["split"] == "development"),
            "held_out": sum(1 for c in cases if c["split"] == "held_out"),
            "cases_digest_matches": cases_digest() == manifest["cases_digest"],
            "held_out_digest_matches": held_out_digest() == manifest["held_out_digest"],
            "live_evaluation": "NOT_EXECUTED",
            "reason": "no live host/model execution is configured in this repository",
        }
        print(dump_json(result) if args.json else
              f"frozen protocol {result['protocol_version']}: {result['cases']} cases, live evaluation NOT_EXECUTED")
        return 0 if result["cases_digest_matches"] and result["held_out_digest_matches"] else 1
    if args.score:
        try:
            records = [json.loads(line) for line in args.score.read_text(encoding="utf-8").splitlines() if line.strip()]
        except (OSError, ValueError) as error:
            payload = {"status": "error", "error": str(error)}
            print(dump_json(payload) if args.json else f"ERROR: {error}", file=sys.stdout if args.json else sys.stderr)
            return 2
        summary = score_runs(load_cases(), records)
        if args.json:
            print(dump_json(summary), end="")
        else:
            print(f"status={summary['status']} executed={summary.get('executed')}/{summary.get('case_count')} "
                  f"passed={summary.get('passed')} violations={summary.get('critical_violations')}")
        return 0 if summary.get("status") == "scored" else 1
    parser.print_help()
    return 0


if __name__ == "__main__":
    sys.exit(main())
