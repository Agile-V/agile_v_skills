"""Validate an Agile-V execution plan (typed task DAG).

Usage:
    python tools/check_execution_plan.py --file EXECUTION_PLAN.yaml
    python tools/check_execution_plan.py --file plan.json --frontier --json

Checks schema, unique task IDs, self/missing dependencies, dependency cycles,
requirement lineage, ambiguous write scope, overlapping parallel writes and
exclusive resource conflicts. It does not execute tasks.

Relative paths are resolved against the current working directory. Exit
codes: 0 no error findings, 1 error findings, 2 the input could not be
checked (missing, unreadable or malformed file; with --json a JSON object
``{"status": "error", "error": ..., "file": ...}`` is printed). Semantic
checks run only on schema-valid records.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

try:
    from tools._common import (
        ROOT, CheckerInputError, dumps_report, finding_counts, guarded, load_record,
        report_input_error, resolve_user_path, schema_errors,
    )
except ImportError:  # executed as a script
    from _common import (  # noqa: E402
        ROOT, CheckerInputError, dumps_report, finding_counts, guarded, load_record,
        report_input_error, resolve_user_path, schema_errors,
    )

from contracts import workflow  # noqa: E402

SCHEMA = ROOT / "schemas" / "EXECUTION_PLAN.schema.json"


def check(path: Path, *, frontier: bool = False) -> dict:
    """Check one plan; raises CheckerInputError when it cannot be read or evaluated."""
    plan = load_record(path, label="execution plan")
    findings = [workflow.finding("SCHEMA_INVALID", message) for message in schema_errors(plan, SCHEMA)]
    schema_valid = not findings
    if schema_valid:
        findings = guarded(workflow.execution_plan_findings, plan, path=path)
    result = {
        "file": path.as_posix(),
        "plan_digest": workflow.execution_plan_digest(plan),
        "findings": findings,
    }
    if frontier:
        result["frontier"] = guarded(workflow.execution_plan_frontier, plan, path=path) if schema_valid else []
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--file", required=True, help="execution plan YAML/JSON file (relative to the current directory)")
    parser.add_argument("--frontier", action="store_true", help="also print the plan frontier")
    parser.add_argument("--json", action="store_true", help="emit machine-readable findings")
    args = parser.parse_args(argv)
    path = resolve_user_path(args.file)
    try:
        result = check(path, frontier=args.frontier)
    except CheckerInputError as error:
        return report_input_error(error, as_json=args.json)
    payload = {**finding_counts(result["findings"]), **result}
    if args.json:
        print(dumps_report(payload))
    else:
        print(f"{payload['status'].upper()} {path.name} ({payload['errors']} errors, {payload['warnings']} warnings)")
        for item in payload["findings"]:
            print(f"  {item['severity'].upper():7} {item['code']}: {item['message']}")
        if "frontier" in payload:
            print(f"  frontier: {', '.join(payload['frontier']) or '(none)'}")
    return 1 if payload["errors"] else 0


if __name__ == "__main__":
    sys.exit(main())
