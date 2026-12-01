"""Validate the typed lineage required at a lifecycle stage.

Usage:
    python tools/check_trace.py --graph TRACE_GRAPH.json --stage gate_2
    python tools/check_trace.py --graph graph.json --stage release --json

Stages: gate_1, build, gate_2, release, operate. The check answers whether the
required typed lineage exists; a complete graph does not prove semantic
satisfaction, and an overdue observation is pending, not passing.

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

SCHEMA = ROOT / "schemas" / "TRACE_GRAPH.schema.json"


def check(path: Path, stage: str) -> dict:
    """Check one trace graph; raises CheckerInputError when it cannot be read or evaluated."""
    graph = load_record(path, label="trace graph")
    findings = [workflow.finding("SCHEMA_INVALID", message) for message in schema_errors(graph, SCHEMA)]
    if not findings:
        findings = guarded(workflow.trace_graph_findings, graph, stage, path=path)
    return {"file": path.as_posix(), "stage": stage, "findings": findings}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--graph", required=True, help="trace graph YAML/JSON file (relative to the current directory)")
    parser.add_argument("--stage", required=True, choices=workflow.TRACE_STAGES)
    parser.add_argument("--json", action="store_true", help="emit machine-readable findings")
    args = parser.parse_args(argv)
    path = resolve_user_path(args.graph)
    try:
        result = check(path, args.stage)
    except CheckerInputError as error:
        return report_input_error(error, as_json=args.json)
    payload = {**finding_counts(result["findings"]), **result}
    if args.json:
        print(dumps_report(payload))
    else:
        print(f"{payload['status'].upper()} {path.name} stage={payload['stage']} "
              f"({payload['errors']} errors, {payload['warnings']} warnings)")
        for item in payload["findings"]:
            print(f"  {item['severity'].upper():7} {item['code']}: {item['message']}")
    return 1 if payload["errors"] else 0


if __name__ == "__main__":
    sys.exit(main())
