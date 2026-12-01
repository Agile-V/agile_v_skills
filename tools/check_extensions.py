"""Validate Agile-V extension manifests without executing their content.

Usage:
    python tools/check_extensions.py
    python tools/check_extensions.py --file extensions/my-lens/extension.yaml --json

Extensions are versioned attachment points for evidence profiles, review
lenses, DoD checks, domain adapters, templates and router metadata. They may
strengthen a package but never grant permissions, remove mandatory controls,
weaken an evidence floor or execute code on load. Paths, digests and declared
capabilities are checked; no extension code is imported.

Relative paths are resolved against the current working directory. Exit
codes: 0 no error findings, 1 error findings, 2 the input could not be
checked (missing, unreadable or malformed file; with --json a JSON object
``{"status": "error", "error": ..., "file": ...}`` is printed). Semantic
checks run only on schema-valid records.
"""
from __future__ import annotations

import argparse
import hashlib
import inspect
import re
import sys
from pathlib import Path

try:
    from tools._common import (
        ROOT, CheckerInputError, display_path, dumps_report, finding_counts, guarded, load_json,
        load_record, report_input_error, resolve_user_path, schema_errors,
    )
except ImportError:  # executed as a script
    from _common import (  # noqa: E402
        ROOT, CheckerInputError, display_path, dumps_report, finding_counts, guarded, load_json,
        load_record, report_input_error, resolve_user_path, schema_errors,
    )

from contracts import workflow  # noqa: E402

EXTENSIONS = ROOT / "extensions"
SCHEMA = EXTENSIONS / "manifest.schema.json"


def _confined_file(base: Path, relative: str) -> Path | None:
    candidate = (base / relative).resolve()
    try:
        candidate.relative_to(base.resolve())
    except ValueError:
        return None
    return candidate if candidate.is_file() else None


def has_test_reference(reference: str, name: str | None = None, *, bases: tuple[Path, ...] = (ROOT,)) -> bool:
    """Resolve a ``path::name`` test reference without importing it.

    The file must exist inside one of ``bases`` (the repository root first)
    and define ``def name`` (the last ``::`` segment; a parametrisation
    suffix ``[...]`` is ignored). A reference without ``::`` only needs the
    file. Nothing is imported or executed.
    """
    if not isinstance(reference, str) or not reference.strip():
        return False
    file_part, _, rest = reference.partition("::")
    if name is None and rest:
        name = rest.split("::")[-1]
    if isinstance(name, str):
        name = name.split("[", 1)[0].strip()
    for base in bases:
        candidate = _confined_file(base, file_part.strip())
        if candidate is None:
            continue
        if not name:
            return True
        try:
            text = candidate.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        if re.search(rf"^[ \t]*(?:async[ \t]+)?def[ \t]+{re.escape(name)}[ \t]*\(", text, re.MULTILINE):
            return True
    return False


def _accepts_test_exists() -> bool:
    try:
        return "test_exists" in inspect.signature(workflow.extension_manifest_findings).parameters
    except (TypeError, ValueError):
        return False


def check(path: Path, skills: dict) -> dict:
    """Check one manifest; raises CheckerInputError when it cannot be read or evaluated."""
    manifest = load_record(path, label="extension manifest")
    findings = [workflow.finding("SCHEMA_INVALID", message) for message in schema_errors(manifest, SCHEMA)]
    if not findings:
        base = path.parent

        def exists(relative: str) -> bool:
            return _confined_file(base, relative) is not None

        def digest(relative: str) -> str | None:
            candidate = _confined_file(base, relative)
            if candidate is None:
                return None
            return "sha256:" + hashlib.sha256(candidate.read_bytes()).hexdigest()

        def test_exists(reference: str, name: str | None = None) -> bool:
            return has_test_reference(reference, name, bases=(ROOT, base))

        options = {"skills": skills, "file_exists": exists, "file_digest": digest}
        if _accepts_test_exists():
            options["test_exists"] = test_exists
        findings = guarded(workflow.extension_manifest_findings, manifest, path=path, **options)
    return {"file": display_path(path), "findings": findings}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--file", action="append", default=[],
                        help="extension manifest, relative to the current directory (default: all extensions/*/extension.yaml)")
    parser.add_argument("--json", action="store_true", help="emit machine-readable findings")
    args = parser.parse_args(argv)
    try:
        skills = {entry["name"]: entry for entry in load_json(ROOT / "catalog" / "skills.json")["skills"]}
        paths = [resolve_user_path(item) for item in args.file] or sorted(EXTENSIONS.glob("*/extension.yaml"))
        results = [check(path, skills) for path in paths]
    except CheckerInputError as error:
        return report_input_error(error, as_json=args.json)
    findings = [item for result in results for item in result["findings"]]
    payload = {**finding_counts(findings), "results": results}
    if args.json:
        print(dumps_report(payload))
    else:
        print(f"{payload['status'].upper()} ({payload['errors']} errors, {payload['warnings']} warnings, {len(payload['results'])} manifests)")
        for result in payload["results"]:
            print(f"  {result['file']}")
            for item in result["findings"]:
                print(f"    {item['severity'].upper():7} {item['code']}: {item['message']}")
    return 1 if payload["errors"] else 0


if __name__ == "__main__":
    sys.exit(main())
