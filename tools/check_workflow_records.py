"""Validate workflow status, operational acceptance and cycle-review records.

Usage:
    python tools/check_workflow_records.py --kind status --file WORKFLOW_STATUS.json
    python tools/check_workflow_records.py --kind operational --file OPERATIONAL_ACCEPTANCE.yaml --json
    python tools/check_workflow_records.py --kind cycle-review --file CYCLE_REVIEW.yaml
    python tools/check_workflow_records.py --kind extension --file extensions/my-lens/extension.yaml

Each kind has a structural schema plus semantic checks in
``contracts/workflow.py`` (a status projection cannot grant authority; a
library has no runtime canary; a cycle review cannot change its own baseline's
controls).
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

KINDS = {
    "status": (ROOT / "schemas" / "WORKFLOW_STATUS.schema.json", workflow.workflow_status_findings),
    "operational": (ROOT / "schemas" / "OPERATIONAL_ACCEPTANCE.schema.json", workflow.operational_acceptance_findings),
    "cycle-review": (ROOT / "schemas" / "CYCLE_REVIEW.schema.json", None),
}


def _load(path: Path) -> dict:
    return load_json(path) if path.suffix == ".json" else load_yaml(path)


def check(path: Path, kind: str, *, current_baseline_ref: str | None = None) -> dict:
    schema_path, evaluator = KINDS[kind]
    instance = _load(path)
    findings = [
        workflow.finding("SCHEMA_INVALID", f"{list(error.path)}: {error.message}")
        for error in Draft202012Validator(load_json(schema_path)).iter_errors(instance)
    ]
    if kind == "cycle-review":
        findings += workflow.cycle_review_findings(instance, current_baseline_ref=current_baseline_ref)
    else:
        findings += evaluator(instance)
    return {"file": path.as_posix(), "kind": kind, "findings": findings}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--kind", required=True, choices=sorted(KINDS))
    parser.add_argument("--file", required=True, help="record YAML/JSON file")
    parser.add_argument("--current-baseline-ref", help="baseline under review (cycle review same-task guard)")
    parser.add_argument("--json", action="store_true", help="emit machine-readable findings")
    args = parser.parse_args(argv)
    path = Path(args.file)
    if not path.is_absolute():
        path = ROOT / path
    if not path.exists():
        print(f"record not found: {path}", file=sys.stderr)
        return 2
    result = check(path, args.kind, current_baseline_ref=args.current_baseline_ref)
    payload = {
        "status": workflow.findings_status(result["findings"]),
        "errors": sum(1 for item in result["findings"] if item["severity"] == "error"),
        "warnings": sum(1 for item in result["findings"] if item["severity"] == "warning"),
        **result,
    }
    if args.json:
        print(json.dumps(payload, indent=2, sort_keys=True))
    else:
        print(f"{payload['status'].upper()} {path.name} kind={payload['kind']} "
              f"({payload['errors']} errors, {payload['warnings']} warnings)")
        for item in payload["findings"]:
            print(f"  {item['severity'].upper():7} {item['code']}: {item['message']}")
    return 1 if payload["errors"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
