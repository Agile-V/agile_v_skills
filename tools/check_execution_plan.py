"""Validate an Agile-V execution plan (typed task DAG).

Usage:
    python tools/check_execution_plan.py --file EXECUTION_PLAN.yaml
    python tools/check_execution_plan.py --file plan.json --frontier --json

Checks schema, unique task IDs, self/missing dependencies, dependency cycles,
requirement lineage, ambiguous write scope, overlapping parallel writes and
exclusive resource conflicts. It does not execute tasks.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from jsonschema import Draft202012Validator

try:
    from tools._common import ROOT, load_json, load_yaml
except ImportError:  # executed as a script
    from _common import ROOT, load_json, load_yaml  # noqa: E402

from contracts import workflow  # noqa: E402

SCHEMA = ROOT / "schemas" / "EXECUTION_PLAN.schema.json"


def _load(path: Path) -> dict:
    return load_json(path) if path.suffix == ".json" else load_yaml(path)


def check(path: Path, *, frontier: bool = False) -> dict:
    plan = _load(path)
    findings = [
        workflow.finding("SCHEMA_INVALID", f"{list(error.path)}: {error.message}")
        for error in Draft202012Validator(load_json(SCHEMA)).iter_errors(plan)
    ]
    findings += workflow.execution_plan_findings(plan)
    result = {
        "file": path.as_posix(),
        "plan_digest": workflow.execution_plan_digest(plan),
        "findings": findings,
    }
    if frontier:
        result["frontier"] = workflow.execution_plan_frontier(plan)
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--file", required=True, help="execution plan YAML/JSON file")
    parser.add_argument("--frontier", action="store_true", help="also print the plan frontier")
    parser.add_argument("--json", action="store_true", help="emit machine-readable findings")
    args = parser.parse_args(argv)
    path = Path(args.file)
    if not path.is_absolute():
        path = ROOT / path
    if not path.exists():
        print(f"execution plan not found: {path}", file=sys.stderr)
        return 2
    result = check(path, frontier=args.frontier)
    payload = {
        "status": workflow.findings_status(result["findings"]),
        "errors": sum(1 for item in result["findings"] if item["severity"] == "error"),
        "warnings": sum(1 for item in result["findings"] if item["severity"] == "warning"),
        **result,
    }
    if args.json:
        print(json.dumps(payload, indent=2, sort_keys=True))
    else:
        print(f"{payload['status'].upper()} {path.name} ({payload['errors']} errors, {payload['warnings']} warnings)")
        for item in payload["findings"]:
            print(f"  {item['severity'].upper():7} {item['code']}: {item['message']}")
        if "frontier" in payload:
            print(f"  frontier: {', '.join(payload['frontier']) or '(none)'}")
    return 1 if payload["errors"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
