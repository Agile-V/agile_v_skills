"""Deterministic requirements lint for Agile-V v1 and v2 envelopes.

Usage:
    python tools/check_requirements.py --file .agile-v/REQUIREMENTS.yaml
    python tools/check_requirements.py --file requirements.json --json

v2 adds a document-level scope/non-goals object. The lint rejects structural
ambiguity, unresolved placeholders, duplicate IDs, missing lineage and missing
acceptance. Vague language is reported as a warning because a reviewer still
has to judge whether a measurable constraint is material. v1 records remain
readable; missing scope is reported as unknown, never backfilled.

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

SCHEMA_V1 = ROOT / "schemas" / "REQUIREMENTS.schema.json"
SCHEMA_V2 = ROOT / "schemas" / "REQUIREMENTS.v2.schema.json"


def _schema_findings(instance: dict, schema_path: Path) -> list[dict]:
    return [workflow.finding("SCHEMA_INVALID", message) for message in schema_errors(instance, schema_path)]


def check(path: Path) -> dict:
    """Check one requirements file; raises CheckerInputError when it cannot be read."""
    instance = load_record(path, label="requirements file")
    version = instance.get("schema_version")
    if version not in ("1.0", "2.0"):
        return {
            "file": path.as_posix(),
            "schema_version": version,
            "findings": [workflow.finding("SCHEMA_VERSION_UNSUPPORTED", f"unsupported requirements schema_version {version!r}")],
        }
    schema, evaluator = (SCHEMA_V1, workflow.requirements_v1_findings) if version == "1.0" else (
        SCHEMA_V2, workflow.requirements_v2_findings)
    findings = _schema_findings(instance, schema)
    if not findings:
        findings = guarded(evaluator, instance, path=path)
    result = {"file": path.as_posix(), "schema_version": version, "findings": findings}
    if version == "2.0":
        scope = instance.get("scope")
        result["scope_digest"] = workflow.record_digest(scope) if isinstance(scope, dict) else None
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--file", required=True, help="requirements YAML/JSON file (relative to the current directory)")
    parser.add_argument("--json", action="store_true", help="emit machine-readable findings")
    args = parser.parse_args(argv)
    path = resolve_user_path(args.file)
    try:
        result = check(path)
    except CheckerInputError as error:
        return report_input_error(error, as_json=args.json)
    payload = {**finding_counts(result["findings"]), **result}
    if args.json:
        print(dumps_report(payload))
    else:
        print(f"{payload['status'].upper()} {path.name} (schema {payload['schema_version']}, "
              f"{payload['errors']} errors, {payload['warnings']} warnings)")
        for item in payload["findings"]:
            print(f"  {item['severity'].upper():7} {item['code']}: {item['message']}")
    return 1 if payload["errors"] else 0


if __name__ == "__main__":
    sys.exit(main())
