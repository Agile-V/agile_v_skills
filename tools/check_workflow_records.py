"""Validate workflow status, operational acceptance, cycle-review and extension records.

Usage:
    python tools/check_workflow_records.py --kind status --file WORKFLOW_STATUS.json
    python tools/check_workflow_records.py --kind operational --file OPERATIONAL_ACCEPTANCE.yaml --json
    python tools/check_workflow_records.py --kind cycle-review --file CYCLE_REVIEW.yaml
    python tools/check_workflow_records.py --kind extension --file extensions/my-lens/extension.yaml

Each kind has a structural schema plus semantic checks in
``contracts/workflow.py`` (a status projection cannot grant authority; a
library has no runtime canary; a cycle review cannot change its own baseline's
controls). ``--kind extension`` delegates to ``tools/check_extensions.py``.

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
        ROOT, CheckerInputError, dumps_report, finding_counts, guarded, load_json, load_record,
        report_input_error, resolve_user_path, schema_errors,
    )
    from tools import check_extensions
except ImportError:  # executed as a script
    from _common import (  # noqa: E402
        ROOT, CheckerInputError, dumps_report, finding_counts, guarded, load_json, load_record,
        report_input_error, resolve_user_path, schema_errors,
    )
    import check_extensions  # noqa: E402

from contracts import workflow  # noqa: E402

# Executed as a script, check_extensions may load the helpers as tools._common.
INPUT_ERRORS = (CheckerInputError, check_extensions.CheckerInputError)

KINDS = {
    "status": (ROOT / "schemas" / "WORKFLOW_STATUS.schema.json", workflow.workflow_status_findings),
    "operational": (ROOT / "schemas" / "OPERATIONAL_ACCEPTANCE.schema.json", workflow.operational_acceptance_findings),
    "cycle-review": (ROOT / "schemas" / "CYCLE_REVIEW.schema.json", workflow.cycle_review_findings),
    "extension": (check_extensions.SCHEMA, None),
}


def check(path: Path, kind: str, *, current_baseline_ref: str | None = None) -> dict:
    """Check one record; raises CheckerInputError when it cannot be read or evaluated."""
    if kind == "extension":
        skills = {entry["name"]: entry for entry in load_json(ROOT / "catalog" / "skills.json")["skills"]}
        result = check_extensions.check(path, skills)
        return {"file": path.as_posix(), "kind": kind, "findings": result["findings"]}
    schema_path, evaluator = KINDS[kind]
    instance = load_record(path, label=f"{kind} record")
    findings = [workflow.finding("SCHEMA_INVALID", message) for message in schema_errors(instance, schema_path)]
    if not findings:
        if kind == "cycle-review":
            findings = guarded(evaluator, instance, current_baseline_ref=current_baseline_ref, path=path)
        else:
            findings = guarded(evaluator, instance, path=path)
    return {"file": path.as_posix(), "kind": kind, "findings": findings}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--kind", required=True, choices=sorted(KINDS))
    parser.add_argument("--file", required=True, help="record YAML/JSON file (relative to the current directory)")
    parser.add_argument("--current-baseline-ref", help="baseline under review (cycle review same-task guard)")
    parser.add_argument("--json", action="store_true", help="emit machine-readable findings")
    args = parser.parse_args(argv)
    path = resolve_user_path(args.file)
    try:
        result = check(path, args.kind, current_baseline_ref=args.current_baseline_ref)
    except INPUT_ERRORS as error:
        return report_input_error(error, as_json=args.json)
    payload = {**finding_counts(result["findings"]), **result}
    if args.json:
        print(dumps_report(payload))
    else:
        print(f"{payload['status'].upper()} {path.name} kind={payload['kind']} "
              f"({payload['errors']} errors, {payload['warnings']} warnings)")
        for item in payload["findings"]:
            print(f"  {item['severity'].upper():7} {item['code']}: {item['message']}")
    return 1 if payload["errors"] else 0


if __name__ == "__main__":
    sys.exit(main())
