"""Validate a Definition of Done policy and, optionally, its recorded results.

Usage:
    python tools/check_definition_of_done.py --policy DOD.yaml
    python tools/check_definition_of_done.py --policy DOD.yaml --result DOD_RESULT.yaml --subject-digest sha256:... --json

The policy uses argv arrays (never shell strings) and explicit test selectors.
Result evaluation rejects zero-test passes, skipped required checks, stale or
wrong-subject results, subjects changed during execution, ignored failures and
thresholds that were not applied. A green exit code alone is not proof of all
requirements.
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

POLICY_SCHEMA = ROOT / "schemas" / "DEFINITION_OF_DONE.schema.json"
RESULT_SCHEMA = ROOT / "schemas" / "DEFINITION_OF_DONE_RESULT.schema.json"


def _load(path: Path) -> dict:
    return load_json(path) if path.suffix == ".json" else load_yaml(path)


def _schema_findings(instance: dict, schema_path: Path) -> list[dict]:
    return [
        workflow.finding("SCHEMA_INVALID", f"{list(error.path)}: {error.message}")
        for error in Draft202012Validator(load_json(schema_path)).iter_errors(instance)
    ]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--policy", required=True, help="Definition of Done policy YAML/JSON")
    parser.add_argument("--result", help="optional recorded result YAML/JSON")
    parser.add_argument("--subject-digest", help="current subject digest for staleness checks")
    parser.add_argument("--json", action="store_true", help="emit machine-readable findings")
    args = parser.parse_args(argv)

    policy_path = Path(args.policy)
    if not policy_path.is_absolute():
        policy_path = ROOT / policy_path
    if not policy_path.exists():
        print(f"DoD policy not found: {policy_path}", file=sys.stderr)
        return 2
    policy = _load(policy_path)
    findings = _schema_findings(policy, POLICY_SCHEMA) + workflow.dod_policy_findings(policy)

    result_payload = None
    if args.result:
        result_path = Path(args.result)
        if not result_path.is_absolute():
            result_path = ROOT / result_path
        if not result_path.exists():
            print(f"DoD result not found: {result_path}", file=sys.stderr)
            return 2
        result = _load(result_path)
        findings += _schema_findings(result, RESULT_SCHEMA)
        findings += workflow.dod_result_findings(policy, result, current_subject_digest=args.subject_digest)
        result_payload = result_path.as_posix()

    payload = {
        "status": workflow.findings_status(findings),
        "errors": sum(1 for item in findings if item["severity"] == "error"),
        "warnings": sum(1 for item in findings if item["severity"] == "warning"),
        "policy": policy_path.as_posix(),
        "result": result_payload,
        "findings": findings,
    }
    if args.json:
        print(json.dumps(payload, indent=2, sort_keys=True))
    else:
        print(f"{payload['status'].upper()} {policy_path.name} ({payload['errors']} errors, {payload['warnings']} warnings)")
        for item in findings:
            print(f"  {item['severity'].upper():7} {item['code']}: {item['message']}")
    return 1 if payload["errors"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
