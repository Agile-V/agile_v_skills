"""Validate Agile-V workflow profiles against the skill catalog and packaging.

Usage:
    python tools/check_workflow_profiles.py
    python tools/check_workflow_profiles.py --profile profiles/workflows/production-software.yaml
    python tools/check_workflow_profiles.py --json

A workflow profile is a route over the canonical catalog, not a second skill
registry. This checker rejects unknown skills, missing prerequisites, an
incomplete stage set, unapproved draft skills and a packaging profile that is
not closed over the route. It does not evaluate whether a host actually loads
the route.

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
        ROOT, CheckerInputError, display_path, dumps_report, guarded, load_json, load_record,
        report_input_error, resolve_user_path, schema_errors,
    )
except ImportError:  # executed as a script
    from _common import (  # noqa: E402
        ROOT, CheckerInputError, display_path, dumps_report, guarded, load_json, load_record,
        report_input_error, resolve_user_path, schema_errors,
    )

from contracts import workflow  # noqa: E402

WORKFLOW_DIR = ROOT / "profiles" / "workflows"
SCHEMA = WORKFLOW_DIR / "workflow-profile.schema.json"
PACKAGING = ROOT / "packaging" / "agent-plugins" / "profiles.yaml"


def check_profile(path: Path, skills: dict, packaging: dict) -> list[dict]:
    """Check one profile; raises CheckerInputError when it cannot be read or evaluated."""
    profile = load_record(path, label="workflow profile")
    errors = schema_errors(profile, SCHEMA)
    if errors:
        return [workflow.finding("PROFILE_SCHEMA", message) for message in errors]
    return guarded(workflow.workflow_profile_findings, profile, skills, packaging_profiles=packaging, path=path)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile", action="append", default=[],
                        help="profile file to check, relative to the current directory (default: all)")
    parser.add_argument("--json", action="store_true", help="emit machine-readable findings")
    args = parser.parse_args(argv)

    try:
        skills = {entry["name"]: entry for entry in load_json(ROOT / "catalog" / "skills.json")["skills"]}
        packaging = {entry["name"]: entry for entry in load_record(PACKAGING, label="packaging profiles")["profiles"]}
        paths = [resolve_user_path(item) for item in args.profile] or sorted(WORKFLOW_DIR.glob("*.yaml"))
        results = [
            {"profile": display_path(path), "findings": check_profile(path, skills, packaging)}
            for path in paths
        ]
    except CheckerInputError as error:
        return report_input_error(error, as_json=args.json)
    failed = any(item["severity"] == "error" for result in results for item in result["findings"])
    if args.json:
        print(dumps_report({"results": results}))
    else:
        for result in results:
            print(f"{result['profile']}: {'FAIL' if any(f['severity'] == 'error' for f in result['findings']) else 'PASS'}")
            for item in result["findings"]:
                print(f"  {item['severity'].upper():7} {item['code']}: {item['message']}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
