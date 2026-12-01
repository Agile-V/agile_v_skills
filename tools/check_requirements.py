"""Deterministic requirements lint for Agile-V v1 and v2 envelopes.

Usage:
    python tools/check_requirements.py --file .agile-v/REQUIREMENTS.yaml
    python tools/check_requirements.py --file requirements.json --json

v2 adds a document-level scope/non-goals object. The lint rejects structural
ambiguity, unresolved placeholders, duplicate IDs, missing lineage and missing
acceptance. Vague language is reported as a warning because a reviewer still
has to judge whether a measurable constraint is material. v1 records remain
readable; missing scope is reported as unknown, never backfilled.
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

SCHEMA_V1 = ROOT / "schemas" / "REQUIREMENTS.schema.json"
SCHEMA_V2 = ROOT / "schemas" / "REQUIREMENTS.v2.schema.json"


def _load(path: Path) -> dict:
    return load_json(path) if path.suffix == ".json" else load_yaml(path)


def _schema_findings(instance: dict, schema_path: Path) -> list[dict]:
    schema = load_json(schema_path)
    return [
        workflow.finding("SCHEMA_INVALID", f"{list(error.path)}: {error.message}")
        for error in Draft202012Validator(schema).iter_errors(instance)
    ]


def check(path: Path) -> dict:
    instance = _load(path)
    version = instance.get("schema_version")
    if version == "1.0":
        findings = _schema_findings(instance, SCHEMA_V1)
        findings += workflow.requirements_v1_findings(instance)
        return {"file": path.as_posix(), "schema_version": "1.0", "findings": findings}
    if version == "2.0":
        findings = _schema_findings(instance, SCHEMA_V2)
        findings += workflow.requirements_v2_findings(instance)
        return {
            "file": path.as_posix(),
            "schema_version": "2.0",
            "scope_digest": workflow.record_digest(instance.get("scope", {})),
            "findings": findings,
        }
    return {
        "file": path.as_posix(),
        "schema_version": version,
        "findings": [workflow.finding("SCHEMA_VERSION_UNSUPPORTED", f"unsupported requirements schema_version {version!r}")],
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--file", required=True, help="requirements YAML/JSON file")
    parser.add_argument("--json", action="store_true", help="emit machine-readable findings")
    args = parser.parse_args(argv)
    path = Path(args.file)
    if not path.is_absolute():
        path = ROOT / path
    if not path.exists():
        print(f"requirements file not found: {path}", file=sys.stderr)
        return 2
    result = check(path)
    payload = {
        "status": workflow.findings_status(result["findings"]),
        "errors": sum(1 for item in result["findings"] if item["severity"] == "error"),
        "warnings": sum(1 for item in result["findings"] if item["severity"] == "warning"),
        **result,
    }
    if args.json:
        print(json.dumps(payload, indent=2, sort_keys=True))
    else:
        print(f"{payload['status'].upper()} {path.name} (schema {payload['schema_version']}, "
              f"{payload['errors']} errors, {payload['warnings']} warnings)")
        for item in payload["findings"]:
            print(f"  {item['severity'].upper():7} {item['code']}: {item['message']}")
    return 1 if payload["errors"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
