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

WORKFLOW_DIR = ROOT / "profiles" / "workflows"
SCHEMA = WORKFLOW_DIR / "workflow-profile.schema.json"
PACKAGING = ROOT / "packaging" / "agent-plugins" / "profiles.yaml"


def _resolve(path: str) -> Path:
    candidate = Path(path)
    return candidate if candidate.is_absolute() else (ROOT / candidate)


def check_profile(path: Path, skills: dict, packaging: dict) -> list[dict]:
    profile = load_yaml(path)
    errors = [f"{list(error.path)}: {error.message}" for error in Draft202012Validator(load_json(SCHEMA)).iter_errors(profile)]
    if errors:
        return [workflow.finding("PROFILE_SCHEMA", message) for message in errors]
    return workflow.workflow_profile_findings(profile, skills, packaging_profiles=packaging)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile", action="append", default=[], help="profile file to check (default: all)")
    parser.add_argument("--json", action="store_true", help="emit machine-readable findings")
    args = parser.parse_args(argv)

    skills = {entry["name"]: entry for entry in load_json(ROOT / "catalog" / "skills.json")["skills"]}
    packaging = {entry["name"]: entry for entry in load_yaml(PACKAGING)["profiles"]}
    paths = [_resolve(item) for item in args.profile] or sorted(
        item for item in WORKFLOW_DIR.glob("*.yaml") if item.name != SCHEMA.name
    )
    results = []
    failed = False
    for path in paths:
        findings = check_profile(path, skills, packaging)
        failed = failed or any(item["severity"] == "error" for item in findings)
        results.append({"profile": path.relative_to(ROOT).as_posix(), "findings": findings})
    if args.json:
        print(json.dumps({"results": results}, indent=2, sort_keys=True))
    else:
        for result in results:
            print(f"{result['profile']}: {'FAIL' if any(f['severity'] == 'error' for f in result['findings']) else 'PASS'}")
            for item in result["findings"]:
                print(f"  {item['severity'].upper():7} {item['code']}: {item['message']}")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
