"""Validate a Definition of Done policy and, optionally, its recorded results.

Usage:
    python tools/check_definition_of_done.py --policy .agile-v/DEFINITION_OF_DONE.yaml
    python tools/check_definition_of_done.py --policy .agile-v/DEFINITION_OF_DONE.yaml \
        --result .agile-v/DEFINITION_OF_DONE_RESULT.yaml --subject-digest sha256:... --json

The policy uses argv arrays (never shell strings) and explicit test selectors.
Result evaluation rejects zero-test passes, skipped required checks, stale or
wrong-subject results, subjects changed during execution, ignored failures and
thresholds that were not applied. A green exit code alone is not proof of all
requirements.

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
        report_input_error, resolve_user_path, schema_errors, unique_findings,
    )
except ImportError:  # executed as a script
    from _common import (  # noqa: E402
        ROOT, CheckerInputError, dumps_report, finding_counts, guarded, load_record,
        report_input_error, resolve_user_path, schema_errors, unique_findings,
    )

from contracts import workflow  # noqa: E402

POLICY_SCHEMA = ROOT / "schemas" / "DEFINITION_OF_DONE.schema.json"
RESULT_SCHEMA = ROOT / "schemas" / "DEFINITION_OF_DONE_RESULT.schema.json"


def _schema_findings(instance: dict, schema_path: Path) -> list[dict]:
    return [workflow.finding("SCHEMA_INVALID", message) for message in schema_errors(instance, schema_path)]


def check(policy_path: Path, result_path: Path | None = None, *, subject_digest: str | None = None) -> list[dict]:
    """Check a policy and an optional result; raises CheckerInputError on unreadable input.

    Policy findings are reported once: a policy finding repeated by the result
    evaluation, or its DOD_POLICY_INVALID summary, is dropped because the
    policy findings are already listed. Semantic checks run only on
    schema-valid records.
    """
    policy = load_record(policy_path, label="DoD policy")
    result = load_record(result_path, label="DoD result") if result_path is not None else None
    policy_findings = _schema_findings(policy, POLICY_SCHEMA)
    policy_valid = not policy_findings
    if policy_valid:
        policy_findings = guarded(workflow.dod_policy_findings, policy, path=policy_path)
    findings = list(policy_findings)
    if result is not None:
        result_schema = _schema_findings(result, RESULT_SCHEMA)
        findings += result_schema
        if policy_valid and not result_schema:
            repeated = {(item.get("code"), item.get("message"), str(item.get("path"))) for item in policy_findings}
            policy_has_errors = any(item.get("severity") == "error" for item in policy_findings)
            result_findings = guarded(
                workflow.dod_result_findings, policy, result,
                current_subject_digest=subject_digest, path=result_path,
            )
            findings += [
                item for item in result_findings
                if (item.get("code"), item.get("message"), str(item.get("path"))) not in repeated
                and not (policy_has_errors and item.get("code") == "DOD_POLICY_INVALID")
            ]
    return unique_findings(findings)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--policy", required=True, help="Definition of Done policy YAML/JSON (relative to the current directory)")
    parser.add_argument("--result", help="optional recorded result YAML/JSON")
    parser.add_argument("--subject-digest", help="current subject digest for staleness checks (default: the result's subject_digest)")
    parser.add_argument("--json", action="store_true", help="emit machine-readable findings")
    args = parser.parse_args(argv)

    policy_path = resolve_user_path(args.policy)
    result_path = resolve_user_path(args.result) if args.result else None
    try:
        findings = check(policy_path, result_path, subject_digest=args.subject_digest or None)
    except CheckerInputError as error:
        return report_input_error(error, as_json=args.json)

    payload = {
        **finding_counts(findings),
        "policy": policy_path.as_posix(),
        "result": result_path.as_posix() if result_path is not None else None,
        "findings": findings,
    }
    if args.json:
        print(dumps_report(payload))
    else:
        print(f"{payload['status'].upper()} {policy_path.name} ({payload['errors']} errors, {payload['warnings']} warnings)")
        for item in findings:
            print(f"  {item['severity'].upper():7} {item['code']}: {item['message']}")
    return 1 if payload["errors"] else 0


if __name__ == "__main__":
    sys.exit(main())
