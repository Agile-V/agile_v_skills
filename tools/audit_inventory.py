"""Maintainer-only inventory audit for repository and package footprint (plan C0).

Usage:
    python tools/audit_inventory.py                    # human summary
    python tools/audit_inventory.py --json             # machine-readable JSON on stdout
    python tools/audit_inventory.py --out dist/audit/baseline.json

Reports:
  * tracked file and byte counts (``git ls-files``; zero when not a git checkout);
  * root directory count and root-level SKILL.md count;
  * discoverable SKILL.md entries per package profile (stable set);
  * per-profile packaged and excluded bytes using skill-internal
    ``references/`` bytes (loaded on demand, not default context);
  * schema and contract-version user counts from ``contracts/versions.yaml``;
  * markdown links in tracked Markdown files that point at missing repository
    paths (orphan links);
  * duplicate/generated reference sources (digest of every generated reference
    header still matching its canonical source).

This is an inventory and drift detector. It performs no runtime execution,
measures input bytes only (not observed LLM tokens), and deliberately is not a
committed root report: CI uploads its JSON output as an artifact.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

try:
    from tools._common import ROOT, dump_json, load_json, load_yaml
    from tools.build_agent_plugins import EXCLUDED_DIRS, EXCLUDED_PARTS, catalog_skills, load_profiles
except ImportError:  # executed as a script
    from _common import ROOT, dump_json, load_json, load_yaml  # noqa: E402
    from build_agent_plugins import EXCLUDED_DIRS, EXCLUDED_PARTS, catalog_skills, load_profiles  # noqa: E402


def _git_files() -> list[str] | None:
    try:
        out = subprocess.run(["git", "ls-files", "-z"], cwd=ROOT, capture_output=True, check=True)
    except (OSError, subprocess.CalledProcessError):
        return None
    return [item for item in out.stdout.decode("utf-8").split("\0") if item]


def _is_current(rel: Path) -> bool:
    return not any(part in EXCLUDED_PARTS or part.startswith(".") for part in rel.parts) and not any(
        part in EXCLUDED_DIRS for part in rel.parts[:-1]
    )


def _skill_dir(entry: dict) -> Path:
    return ROOT / Path(entry["path"]).parent


def _skill_bytes(skill_dir: Path, *, excluded: bool) -> int:
    total = 0
    for path in skill_dir.rglob("*"):
        if not path.is_file() or path.is_symlink():
            continue
        rel = path.relative_to(skill_dir)
        if _is_current(rel) == excluded:
            continue
        total += path.stat().st_size
    return total


def _profile_members(profile: dict, profiles: dict[str, dict]) -> list[str]:
    if "extends" in profile:
        base = profiles[profile["extends"]]
        return list(dict.fromkeys(base["include"] + profile["include"]))
    return list(profile["include"])


def package_inventory(skills: dict[str, dict] | None = None) -> dict:
    skills = skills or catalog_skills()
    profiles = load_profiles()
    result = {}
    for name, profile in sorted(profiles.items()):
        members = _profile_members(profile, profiles)
        packaged = sum(_skill_bytes(_skill_dir(skills[skill]), excluded=False) for skill in members)
        excluded = sum(_skill_bytes(_skill_dir(skills[skill]), excluded=True) for skill in members)
        references = sum(
            p.stat().st_size
            for skill in members
            for p in (_skill_dir(skills[skill]) / "references").glob("**/*")
            if p.is_file()
        )
        result[name] = {
            "channel": profile["channel"],
            "discoverable_entries": len(members),
            "skills": members,
            "packaged_bytes": packaged,
            "excluded_bytes": excluded,
            "references_bytes": references,
        }
    return result


_LINK_RE = re.compile(r"\[[^\]]+\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")
_FENCE_RE = re.compile(r"```.*?```", re.DOTALL)
_INLINE_CODE_RE = re.compile(r"`[^`\n]+`")


def orphan_links(tracked: list[str] | None) -> list[dict]:
    if tracked is None:
        return []
    tracked_set = set(tracked)
    problems = []
    for relative in tracked:
        if not relative.endswith(".md"):
            continue
        path = ROOT / relative
        if not path.is_file():
            continue
        text = path.read_text(encoding="utf-8", errors="ignore")
        text = _FENCE_RE.sub("", text)
        text = _INLINE_CODE_RE.sub("", text)
        for match in _LINK_RE.finditer(text):
            target = match.group(1)
            if target.startswith(("http://", "https://", "mailto:", "#")):
                continue
            target = target.split("#", 1)[0]
            if not target:
                continue
            resolved = (path.parent / target).resolve()
            try:
                rel_target = resolved.relative_to(ROOT).as_posix()
            except ValueError:
                continue
            if re.search(r"[*?{}]", target) or not resolved.exists():
                problems.append({"file": relative, "target": target})
                continue
            if tracked is not None and resolved.is_file() and rel_target not in tracked_set:
                problems.append({"file": relative, "target": target, "reason": "untracked"})
    seen, unique = set(), []
    for item in problems:
        key = (item["file"], item["target"], item.get("reason", "missing"))
        if key not in seen:
            seen.add(key)
            unique.append(item)
    return sorted(unique, key=lambda item: (item["file"], item["target"]))


def reference_drift() -> list[dict]:
    """Verify generated reference headers match their canonical source digest."""
    drift = []
    header = re.compile(
        r"<!-- Generated from ([^ ]+) \(version ([^,]+), status ([^)]+)\) by tools/build_skill_references\.py; "
        r"source digest: (sha256:[a-f0-9]{64}). -->"
    )
    # A generated copy is only current when the canonical source version/status
    # also match what the header recorded.
    for path in sorted(ROOT.glob("*/references/*.md")) + sorted(ROOT.glob("*/*/references/*.md")):
        text = path.read_text(encoding="utf-8", errors="ignore")
        match = header.search(text)
        if not match:
            continue
        source = ROOT / match.group(1)
        if not source.is_file():
            drift.append({"reference": path.relative_to(ROOT).as_posix(), "source": match.group(1), "reason": "source_missing"})
            continue
        digest = "sha256:" + hashlib.sha256(source.read_bytes()).hexdigest()
        if digest != match.group(4):
            drift.append({"reference": path.relative_to(ROOT).as_posix(), "source": match.group(1), "reason": "source_changed"})
            continue
        catalog_path = ROOT / "catalog" / "skills.json"
        if catalog_path.is_file():
            catalog = {entry["name"]: entry for entry in load_json(catalog_path)["skills"]}
            entry = catalog.get(source.parent.name)
            if entry is not None and (entry["version"] != match.group(2) or entry["status"] != match.group(3)):
                drift.append({"reference": path.relative_to(ROOT).as_posix(), "source": match.group(1),
                              "reason": "header_metadata_stale"})
    return drift


def version_consumers() -> dict:
    contracts = load_yaml(ROOT / "contracts" / "versions.yaml")["contracts"]
    schemas = sorted(p.stem.removesuffix(".schema") for p in (ROOT / "schemas").glob("*.schema.json"))
    docs = sorted(p.relative_to(ROOT).as_posix() for p in (ROOT / "docs" / "agile-v-runtime").glob("*.md"))
    try:
        from tools import build_release_manifest as rm
        mapped_schemas = {value for value in rm.CONTRACT_SOURCES.values() if isinstance(value, str)}
    except Exception:
        mapped_schemas = set()
    return {
        "registry_keys": len(contracts),
        "schemas": len(schemas),
        "runtime_documents": len(docs),
        "schemas_not_version_registered": sorted(
            name for name in schemas
            if name not in mapped_schemas and name.rsplit(".", 1)[0] not in mapped_schemas
        ),
    }


def build_inventory() -> dict:
    tracked = _git_files()
    root_dirs = sorted(p.name for p in ROOT.iterdir() if p.is_dir() and not p.name.startswith("."))
    root_skill_entries = sorted(p.parent.name for p in ROOT.glob("*/SKILL.md"))
    catalog = load_json(ROOT / "catalog" / "skills.json")
    inventory = {
        "schema_version": "1.0",
        "kind": "maintainer-inventory-baseline",
        "note": ("Input byte/entry counts are static proxies, not measured LLM tokens. "
                 "Reference results are not runtime conformance."),
        "tracked": {
            "available": tracked is not None,
            "files": len(tracked) if tracked is not None else None,
            "bytes": sum((ROOT / f).stat().st_size for f in tracked if (ROOT / f).is_file()) if tracked else None,
        },
        "root": {
            "directories": len(root_dirs),
            "skill_directories": len(root_skill_entries),
            "domain_skill_directories": sum(1 for p in (ROOT / "skills").glob("*/SKILL.md") if p.parent.name.startswith("build-agent-")),
            "nested_skill_directories": len(list((ROOT / "skills").glob("*/SKILL.md"))),
        },
        "catalog": {
            "skills": len(catalog["skills"]),
            "released": sum(1 for s in catalog["skills"] if s["status"] == "released"),
            "draft": sum(1 for s in catalog["skills"] if s["status"] == "draft"),
            "aliases": len(catalog.get("aliases", {})),
        },
        "profiles": package_inventory(),
        "versions": version_consumers(),
        "orphan_links": orphan_links(tracked),
        "reference_drift": reference_drift(),
    }
    return inventory


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--json", action="store_true", help="print JSON on stdout")
    parser.add_argument("--out", type=Path, help="also write JSON to a file (CI artifact path)")
    parser.add_argument("--strict", action="store_true", help="exit 1 on orphan links or reference drift")
    args = parser.parse_args(argv)
    inventory = build_inventory()
    payload = dump_json(inventory)
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(payload, encoding="utf-8")
    if args.json or args.out:
        print(payload)
    else:
        tracked = inventory["tracked"]
        print(f"tracked files: {tracked['files']}  bytes: {tracked['bytes']}")
        print(f"root directories: {inventory['root']['directories']}")
        for name, profile in inventory["profiles"].items():
            print(f"{name:38} {profile['channel']:7} entries={profile['discoverable_entries']:2} "
                  f"packaged={profile['packaged_bytes']} references={profile['references_bytes']}")
        print(f"orphan links: {len(inventory['orphan_links'])}  reference drift: {len(inventory['reference_drift'])}")
    missing = [item for item in inventory["orphan_links"] if item.get("reason") != "untracked"]
    if args.strict and (missing or inventory["reference_drift"]):
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
