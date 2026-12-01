"""Validate the typed lineage required at a lifecycle stage.

Usage:
    python tools/check_trace.py --graph TRACE_GRAPH.json --stage gate_2
    python tools/check_trace.py --graph graph.json --stage release --json

Stages: gate_1, build, gate_2, release, operate. The check answers whether the
required typed lineage exists; a complete graph does not prove semantic
satisfaction, and an overdue observation is pending, not passing.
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

SCHEMA = ROOT / "schemas" / "TRACE_GRAPH.schema.json"


def _load(path: Path) -> dict:
    return load_json(path) if path.suffix == ".json" else load_yaml(path)


def check(path: Path, stage: str) -> dict:
    graph = _load(path)
    findings = [
        workflow.finding("SCHEMA_INVALID", f"{list(error.path)}: {error.message}")
        for error in Draft202012Validator(load_json(SCHEMA)).iter_errors(graph)
    ]
    findings += workflow.trace_graph_findings(graph, stage)
    return {"file": path.as_posix(), "stage": stage, "findings": findings}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--graph", required=True, help="trace graph YAML/JSON file")
    parser.add_argument("--stage", required=True, choices=workflow.TRACE_STAGES)
    parser.add_argument("--json", action="store_true", help="emit machine-readable findings")
    args = parser.parse_args(argv)
    path = Path(args.graph)
    if not path.is_absolute():
        path = ROOT / path
    if not path.exists():
        print(f"trace graph not found: {path}", file=sys.stderr)
        return 2
    result = check(path, args.stage)
    payload = {
        "status": workflow.findings_status(result["findings"]),
        "errors": sum(1 for item in result["findings"] if item["severity"] == "error"),
        "warnings": sum(1 for item in result["findings"] if item["severity"] == "warning"),
        **result,
    }
    if args.json:
        print(json.dumps(payload, indent=2, sort_keys=True))
    else:
        print(f"{payload['status'].upper()} {path.name} stage={payload['stage']} "
              f"({payload['errors']} errors, {payload['warnings']} warnings)")
        for item in payload["findings"]:
            print(f"  {item['severity'].upper():7} {item['code']}: {item['message']}")
    return 1 if payload["errors"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
