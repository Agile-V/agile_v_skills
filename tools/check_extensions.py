"""Validate Agile-V extension manifests without executing their content.

Usage:
    python tools/check_extensions.py
    python tools/check_extensions.py --file extensions/my-lens/extension.yaml --json

Extensions are versioned attachment points for evidence profiles, review
lenses, DoD checks, domain adapters, templates and router metadata. They may
strengthen a package but never grant permissions, remove mandatory controls,
weaken an evidence floor or execute code on load. Paths, digests and declared
capabilities are checked; no extension code is imported.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

from jsonschema import Draft202012Validator

try:
    from tools._common import ROOT, load_json, load_yaml
except ImportError:  # executed as a script
    from _common import ROOT, load_json, load_yaml  # noqa: E402

from contracts import workflow  # noqa: E402

EXTENSIONS = ROOT / "extensions"
SCHEMA = EXTENSIONS / "manifest.schema.json"


def _load(path: Path) -> dict:
    return load_json(path) if path.suffix == ".json" else load_yaml(path)


def check(path: Path, skills: dict) -> dict:
    manifest = _load(path)
    findings = [
        workflow.finding("SCHEMA_INVALID", f"{list(error.path)}: {error.message}")
        for error in Draft202012Validator(load_json(SCHEMA)).iter_errors(manifest)
    ]
    base = path.parent

    def resolve(relative: str) -> Path | None:
        candidate = (base / relative).resolve()
        try:
            candidate.relative_to(base.resolve())
        except ValueError:
            return None
        return candidate if candidate.is_file() else None

    def exists(relative: str) -> bool:
        return resolve(relative) is not None

    def digest(relative: str) -> str | None:
        candidate = resolve(relative)
        if candidate is None:
            return None
        return "sha256:" + hashlib.sha256(candidate.read_bytes()).hexdigest()

    findings += workflow.extension_manifest_findings(
        manifest, skills=skills, file_exists=exists, file_digest=digest,
    )
    return {"file": path.relative_to(ROOT).as_posix(), "findings": findings}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--file", action="append", default=[], help="extension manifest (default: all extensions/*/extension.yaml)")
    parser.add_argument("--json", action="store_true", help="emit machine-readable findings")
    args = parser.parse_args(argv)
    skills = {entry["name"]: entry for entry in load_json(ROOT / "catalog" / "skills.json")["skills"]}
    paths = [Path(item) if Path(item).is_absolute() else ROOT / item for item in args.file]
    if not paths:
        paths = sorted(EXTENSIONS.glob("*/extension.yaml"))
    if not paths:
        payload = {"status": "admitted", "errors": 0, "warnings": 0, "results": []}
    else:
        results = [check(path, skills) for path in paths]
        payload = {
            "status": "rejected" if any(f["severity"] == "error" for r in results for f in r["findings"]) else "admitted",
            "errors": sum(1 for r in results for f in r["findings"] if f["severity"] == "error"),
            "warnings": sum(1 for r in results for f in r["findings"] if f["severity"] == "warning"),
            "results": results,
        }
    if args.json:
        print(json.dumps(payload, indent=2, sort_keys=True))
    else:
        print(f"{payload['status'].upper()} ({payload['errors']} errors, {payload['warnings']} warnings, {len(payload['results'])} manifests)")
        for result in payload["results"]:
            print(f"  {result['file']}")
            for item in result["findings"]:
                print(f"    {item['severity'].upper():7} {item['code']}: {item['message']}")
    return 1 if payload["errors"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
