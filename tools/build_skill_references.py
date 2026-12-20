"""Generate absorbed reference modules for the standard production pack (plan C1).

Usage:
    python tools/build_skill_references.py          # write generated references
    python tools/build_skill_references.py --check  # fail if committed references drifted

The standard production pack (``agile-v-production-delivery``) installs at most
ten discoverable ``SKILL.md`` entries. Legacy role instructions stay in their
canonical skill directories for compatibility installs, and the retained
standard-pack entries carry a generated, digest-pinned reference module inside
their own directory so an installed skill stays self-contained.

Generated references are byte-deterministic: every file starts with a provenance
header naming the canonical source path, version, status and SHA-256 digest.
The header digest must match the current source; ``--check`` fails on drift.
This generator copies instructions only; it never executes anything.
"""
from __future__ import annotations

import argparse
from pathlib import Path
import sys

try:
    from tools._common import ROOT, load_json, sha256_bytes
except ImportError:  # executed as a script: tools/ is sys.path[0]
    from _common import ROOT, load_json, sha256_bytes  # noqa: E402

# Retained standard-pack skill -> {reference path inside the skill: canonical source skill}.
REFERENCE_MAP: dict[str, dict[str, str]] = {
    "requirement-architect": {
        "references/discovery.md": "discovery-analyst",
        "references/ux-spec.md": "ux-spec-author",
    },
    "build-agent": {
        "references/behavioral-guardrails.md": "agile-v-behavioral",
    },
    "agile-v-pipeline": {
        "references/control-matrix.md": "agile-v-control-matrix",
        "references/brownfield/system-understanding.md": "system-understanding-agent",
        "references/brownfield/impact-analysis.md": "impact-analysis-agent",
        "references/brownfield/regression-selection.md": "regression-selection-agent",
        "references/brownfield/graph-traceability.md": "graph-traceability-agent",
        "references/brownfield/diff-evidence.md": "diff-evidence-agent",
    },
    "red-team-verifier": {
        "references/quality-gates.md": "agile-v-quality-gates",
    },
}

TITLES = {
    "discovery-analyst": "Discovery and candidate requirements",
    "ux-spec-author": "UX specification and accessibility constraints",
    "agile-v-behavioral": "Behavioral guardrails (anti-pattern prevention)",
    "agile-v-control-matrix": "Control matrix and bounded repair loops",
    "system-understanding-agent": "Existing-system understanding (Gate 0)",
    "impact-analysis-agent": "Pre-change impact analysis",
    "regression-selection-agent": "Regression selection",
    "graph-traceability-agent": "Requirement, component and test traceability",
    "diff-evidence-agent": "Predicted-versus-actual diff evidence",
    "agile-v-quality-gates": "Quality gates and Definition of Done rules",
}


def _catalog() -> dict[str, dict]:
    catalog = load_json(ROOT / "catalog" / "skills.json")
    return {entry["name"]: entry for entry in catalog["skills"]}


def _body(skill_dir: Path) -> str:
    text = (skill_dir / "SKILL.md").read_text(encoding="utf-8")
    if not text.startswith("---\n"):
        raise SystemExit(f"{skill_dir}: missing frontmatter")
    _, _, rest = text.split("---", 2)
    body = rest.lstrip("\n")
    marker = "# Instructions\n"
    if marker in body:
        body = body.split(marker, 1)[1].lstrip("\n")
    # The legacy standalone source carries a pointer back to the generated
    # in-package copy; that pointer is meaningless inside the copy itself.
    note = "\n## Standard-Pack Compatibility Note\n"
    if note in body:
        body = body.split(note, 1)[0]
    return body.rstrip() + "\n"


def render(target_skill: str, reference: str, source_skill: str, skills: dict[str, dict]) -> tuple[Path, str]:
    entry = skills[source_skill]
    source_dir = ROOT / Path(entry["path"]).parent
    source_bytes = (source_dir / "SKILL.md").read_bytes()
    digest = sha256_bytes(source_bytes)
    header = (
        f"<!-- Generated from {Path(entry['path']).parent.as_posix()}/SKILL.md "
        f"(version {entry['version']}, status {entry['status']}) by tools/build_skill_references.py; "
        f"source digest: {digest}. Do not edit this copy; change the canonical source and regenerate. -->\n"
    )
    title = TITLES.get(source_skill, source_skill)
    content = (
        f"{header}\n"
        f"# {title}\n\n"
        f"> Absorbed reference module for `{target_skill}`. The canonical role contract is "
        f"`{source_skill}`; this in-package copy keeps the retained "
        f"entry self-contained when installed without the legacy skill directory.\n\n"
        f"{_body(source_dir)}"
    )
    target_dir = ROOT / Path(skills[target_skill]["path"]).parent
    return target_dir / reference, content


def build() -> tuple[list[tuple[Path, str]], list[str]]:
    skills = _catalog()
    errors: list[str] = []
    rendered: list[tuple[Path, str]] = []
    for target, references in REFERENCE_MAP.items():
        if target not in skills:
            errors.append(f"unknown retained skill {target}")
            continue
        for reference, source in sorted(references.items()):
            if source not in skills:
                errors.append(f"{target}: unknown source skill {source}")
                continue
            rendered.append(render(target, reference, source, skills))
    return rendered, errors


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--check", action="store_true", help="fail if a committed reference has drifted")
    args = parser.parse_args(argv)
    rendered, errors = build()
    for error in errors:
        print(f"ERROR: {error}", file=sys.stderr)
    if errors:
        return 1
    drift = False
    for path, content in rendered:
        if args.check:
            current = path.read_text(encoding="utf-8") if path.exists() else None
            if current != content:
                print(f"DRIFT: {path.relative_to(ROOT).as_posix()} is not up to date; "
                      "run python tools/build_skill_references.py", file=sys.stderr)
                drift = True
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content, encoding="utf-8")
    return 1 if drift else 0


if __name__ == "__main__":
    sys.exit(main())
