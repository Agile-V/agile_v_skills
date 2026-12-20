"""Measure static skill/package footprint and caller-reported load events.

Usage:
    python tools/measure_skill_footprint.py --profile agile-v-production-delivery --json
    python tools/measure_skill_footprint.py --profile agile-v-production-delivery --stage build --domain python --json
    python tools/measure_skill_footprint.py --load-set /tmp/actual-loads.json --json

This is a static input-size and load-event accounting tool (OPT-00). It reuses
the canonical catalog/profile loaders and the Agent Plugin package builder so
the installed inventory is the real generated package, not an estimate. It
never invokes a model or a skill and never claims host token usage:

* ``--profile`` reports the generated package inventory (raw logical package
  bytes and deterministic ZIP bytes) separately from a *declared* stage load
  set. The declared load set resolves ``always_load``, the selected stage's
  roles, an optional domain build skill and explicitly selected conditional
  groups (plus ``high_assurance`` for L3/L4 risk). It is a declared set, NOT
  observed host loading.
* ``--load-set`` accepts ordered read events (including repeat reads and byte
  ranges) and reports unique-file bytes, unique loaded bytes, cumulative
  loaded bytes and a classification split (metadata, skill_body, reference,
  tool_output, asset). It does not invent unlisted reads and does not
  automatically traverse every reference.
* Byte and line counts are read from the actual files. Token counts require an
  explicitly named tokenizer adapter with an installed module and readable
  version; otherwise they are ``null`` with a reason. A sum of per-file token
  counts is a proxy, not the exact serialized request token count.

Counts are static input proxies, not measured LLM tokens and not runtime
conformance. Exit codes: 0 success, 2 invalid input or unavailable request.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile

try:
    from tools._common import ROOT, dump_json, load_json, load_yaml, package_version
    from tools.build_agent_plugins import (build_package, catalog_skills, check_composition,
                                           deterministic_zip, load_profiles)
except ImportError:  # executed as a script: tools/ is sys.path[0]
    from _common import ROOT, dump_json, load_json, load_yaml, package_version  # noqa: E402
    from build_agent_plugins import (build_package, catalog_skills, check_composition,  # noqa: E402
                                     deterministic_zip, load_profiles)

TOOL_NAME = "measure_skill_footprint.py"
TOOL_VERSION = "1.0"
SCHEMA_VERSION = "1.0"
WORKFLOW_DIR = ROOT / "profiles" / "workflows"
RISK_LEVELS = ("L0", "L1", "L2", "L3", "L4")
LOAD_CLASSES = ("metadata", "skill_body", "reference", "tool_output", "asset")
STAGE_NAMES = ("classify", "specify", "plan", "build", "prove", "release", "operate", "evolve")
# Named tokenizer adapters. None is a normal-installation dependency; a known
# adapter that is not installed yields null counts with a reason. An unknown
# tokenizer name is an input error.
KNOWN_TOKENIZERS = {"tiktoken": "cl100k_base"}


class InputError(ValueError):
    """Invalid input; exit 2, never a measurement result."""


def _sha256(data: bytes) -> str:
    return "sha256:" + hashlib.sha256(data).hexdigest()


def _line_count(data: bytes) -> int:
    return len(data.decode("utf-8", errors="replace").splitlines())


def _split_skill(data: bytes) -> tuple[int, int]:
    """Return (metadata_bytes, body_bytes) for a SKILL.md byte string.

    The metadata block is the opening YAML frontmatter including both ``---``
    delimiter lines and the trailing newline; remaining bytes are skill body.
    Files without frontmatter have zero metadata bytes.
    """
    if not data.startswith(b"---\n"):
        return 0, len(data)
    closing = data.find(b"\n---\n", 4)
    if closing == -1:
        return 0, len(data)
    cut = closing + len(b"\n---\n")
    return cut, len(data) - cut


def _classify(rel: Path) -> str:
    if rel.name == "SKILL.md":
        return "skill_body"
    if "references" in rel.parts[:-1]:
        return "reference"
    return "asset"


def _git_commit() -> str:
    try:
        return subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True,
                              check=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return "unknown"


def _workflow_profiles() -> dict[str, dict]:
    profiles = {}
    for path in sorted(WORKFLOW_DIR.glob("*.yaml")):
        record = load_yaml(path)
        if isinstance(record, dict) and isinstance(record.get("profile"), str):
            record = dict(record)
            record["_source_path"] = path.relative_to(ROOT).as_posix()
            profiles[record["profile"]] = record
    return profiles


def _select_tokenizer(name: str | None) -> tuple[dict, object | None]:
    if name is None:
        return {"available": False, "tokenizer": None,
                "reason": "no tokenizer selected; no token count is reported"}, None
    if ":" in name:
        base, encoding = name.split(":", 1)
        encoding = encoding.strip() or None
    else:
        base, encoding = name, None
    if base not in KNOWN_TOKENIZERS:
        raise InputError(f"unknown tokenizer {name!r}; supported adapters: {sorted(KNOWN_TOKENIZERS)}")
    encoding = encoding or KNOWN_TOKENIZERS[base]
    try:
        module = __import__(base)
    except ImportError:
        return {"available": False, "tokenizer": {"name": base, "encoding": encoding, "version": None},
                "reason": f"tokenizer adapter {base!r} is not installed; no token count is reported"}, None
    version = getattr(module, "__version__", None)
    if not isinstance(version, str) or not version:
        return {"available": False, "tokenizer": {"name": base, "encoding": encoding, "version": None},
                "reason": f"tokenizer adapter {base!r} has no readable version; refusing an unversioned count"}, None
    try:
        encoder = module.get_encoding(encoding) if base == "tiktoken" else None
    except Exception as error:  # noqa: BLE001 - unavailable tokenizer is reported, never guessed
        return {"available": False, "tokenizer": {"name": base, "encoding": encoding, "version": version},
                "reason": f"tokenizer encoding unavailable: {error}"}, None
    if encoder is None:
        return {"available": False, "tokenizer": {"name": base, "encoding": encoding, "version": version},
                "reason": f"tokenizer adapter {base!r} provides no encoder for {encoding!r}"}, None
    info = {"available": True, "tokenizer": {"name": base, "encoding": encoding, "version": version},
            "scope": "sum_of_per_file_token_counts_proxy_not_exact_serialized_request"}
    return info, encoder


def _token_count(encoder, data: bytes) -> int | None:
    if encoder is None:
        return None
    text = data.decode("utf-8", errors="replace")
    return len(encoder.encode(text, disallowed_special=()))


def _zero_classes() -> dict[str, int]:
    return {name: 0 for name in LOAD_CLASSES}


def _package_inventory(profile: dict, skills: dict[str, dict], tokenizer_name: str | None) -> tuple[dict, dict]:
    """Build the real package in a temp dir and return (inventory, tokenizer_info)."""
    errors = check_composition(profile, skills)
    token_info, encoder = _select_tokenizer(tokenizer_name)
    with tempfile.TemporaryDirectory(prefix="agilev-footprint-") as tmp:
        out_dir = Path(tmp)
        package = build_package(profile, out_dir, skills=skills, version=package_version(),
                                commit="measure", tree_clean=None)
        zip_path = out_dir / f"{package.name}.zip"
        deterministic_zip(package, zip_path)
        files = []
        for path in sorted((p for p in package.rglob("*") if p.is_file()), key=lambda p: p.relative_to(package).as_posix()):
            if path.name == "AGILE_V_PACKAGE_MANIFEST.json":
                continue
            rel = path.relative_to(package)
            display = rel.as_posix()
            skill = rel.parts[1] if rel.parts and rel.parts[0] == "skills" and len(rel.parts) >= 3 else None
            data = path.read_bytes()
            classification = _classify(rel)
            metadata_bytes, body_bytes = _split_skill(data) if classification == "skill_body" else (0, 0)
            record = {
                "path": display,
                "skill": skill,
                "sha256": _sha256(data),
                "bytes": len(data),
                "lines": _line_count(data),
                "classification": classification,
                "metadata_bytes": metadata_bytes,
                "body_bytes": body_bytes,
            }
            if token_info.get("available"):
                record["tokens"] = _token_count(encoder, data)
            files.append(record)
        manifest = load_json(package / "AGILE_V_PACKAGE_MANIFEST.json")
        totals = _totals(files)
        inventory = {
            "package": profile["name"],
            "channel": profile["channel"],
            "composition_errors": errors,
            "provenance": {
                "package_manifest_schema_version": manifest.get("schema_version"),
                "payload_digest": manifest.get("payload_digest"),
                "provenance_note": manifest.get("provenance_note"),
            },
            "files": files,
            "totals": totals,
            "raw_logical_package_bytes": totals["bytes"],
            "compressed_zip_bytes": zip_path.stat().st_size,
            "compression_note": "ZIP bytes include plugin.json, license and manifest; compression is a delivery artifact, not context.",
        }
    return inventory, token_info


def _totals(files: list[dict]) -> dict:
    classes = _zero_classes()
    for record in files:
        classes[record["classification"]] += record["bytes"]
    return {
        "files": len(files),
        "bytes": sum(record["bytes"] for record in files),
        "lines": sum(record["lines"] for record in files),
        "metadata_bytes": sum(record.get("metadata_bytes", 0) for record in files),
        "body_bytes": sum(record.get("body_bytes", 0) for record in files),
        "by_classification": classes,
    }


def _workflow_for_profile(profile_name: str) -> dict | None:
    for record in _workflow_profiles().values():
        if record.get("packaging_profile") == profile_name:
            return record
    return None


def _declared_selection(profile_name: str, workflow: dict | None, *, stage: str | None, risk: str,
                        domain: str | None, conditionals: list[str], skills: dict[str, dict],
                        installed_names: set[str]) -> dict:
    if risk not in RISK_LEVELS:
        raise InputError(f"unknown risk level {risk!r}; expected one of {RISK_LEVELS}")
    if stage is not None and stage not in STAGE_NAMES:
        raise InputError(f"unknown stage {stage!r}; expected one of {STAGE_NAMES}")
    if workflow is None:
        if stage is not None or conditionals or domain is not None:
            raise InputError(f"packaging profile {profile_name!r} has no workflow profile for stage/conditional selection")
        return {"workflow": None, "stage": stage, "risk": risk, "domain": domain,
                "conditionals": [], "risk_conditionals": [], "skills": [], "warnings": [],
                "description": "No workflow profile matches this packaging profile; no declared skill load set."}
    stages = workflow.get("stages") or {}
    conditional_groups = workflow.get("conditional") or {}
    if stage is not None and stage not in ("classify",) and stage not in stages:
        raise InputError(f"stage {stage!r} is not defined by workflow profile {workflow['profile']!r}")
    for group in conditionals:
        if group not in conditional_groups:
            raise InputError(f"unknown conditional group {group!r} for workflow profile {workflow['profile']!r}; "
                             f"known groups: {sorted(conditional_groups)}")
    domain_build = list(workflow.get("domain_build") or [])
    domain_skill = None
    if domain is not None:
        if stage not in (None, "build"):
            raise InputError(f"--domain applies to the build stage, not {stage!r}")
        candidate = f"build-agent-{domain}"
        if candidate not in domain_build:
            raise InputError(f"unknown domain {domain!r}; workflow profile lists {sorted(domain_build)}")
        if candidate not in skills:
            raise InputError(f"domain skill {candidate!r} is not in the catalog")
        domain_skill = candidate
    selected: list[dict] = []
    seen: set[str] = set()

    def add(skill: str, role: str, group: str | None = None) -> None:
        if skill in seen:
            return
        seen.add(skill)
        selected.append({"skill": skill, "role": role, "conditional_group": group})

    for skill in workflow.get("always_load") or []:
        add(skill, "always_load")
    if stage in stages:
        for skill in stages[stage]:
            add(skill, "stage")
    if domain_skill is not None:
        add(domain_skill, "domain")
    risk_groups = ["high_assurance"] if risk in {"L3", "L4"} and "high_assurance" in conditional_groups else []
    ordered_groups = list(dict.fromkeys(list(conditionals) + [g for g in risk_groups if g not in conditionals]))
    for group in ordered_groups:
        for skill in conditional_groups[group]:
            add(skill, "conditional", group)
    warnings = []
    for entry in selected:
        skill = entry["skill"]
        entry["installed_in_profile"] = skill in installed_names
        entry["kind"] = "domain_manual_install" if entry["role"] == "domain" else "skill"
        if skill not in skills:
            entry["source"] = "missing_catalog_entry"
            warnings.append({"code": "UNKNOWN_CATALOG_SKILL", "skill": skill})
        elif not entry["installed_in_profile"]:
            entry["source"] = "catalog_not_in_package"
            warnings.append({"code": "NOT_INSTALLED_IN_PROFILE", "skill": skill,
                             "message": f"{skill} is selected by {workflow['profile']} but not installed by "
                                        f"packaging profile {profile_name}; use another package or a manual install"})
        else:
            entry["source"] = "generated_package"
    return {
        "description": ("Resolves always_load, stage roles, optional domain and explicit conditionals. "
                        "A declared set is not evidence of actual host loading or token use. "
                        "References are not traversed automatically."),
        "workflow": {"name": workflow.get("profile"), "version": workflow.get("version"),
                     "path": workflow.get("_source_path"),
                     "always_load": list(workflow.get("always_load") or [])},
        "stage": stage, "risk": risk, "domain": domain,
        "conditionals": list(conditionals), "risk_conditionals": risk_groups,
        "skills": selected, "warnings": warnings,
    }


def measure_profile(profile_name: str, *, stage: str | None = None, risk: str = "L2",
                    domain: str | None = None, conditionals: list[str] | None = None,
                    tokenizer: str | None = None) -> dict:
    packaging_profiles = load_profiles()
    if profile_name not in packaging_profiles:
        raise InputError(f"unknown packaging profile {profile_name!r}; known: {sorted(packaging_profiles)}")
    profile = packaging_profiles[profile_name]
    skills = catalog_skills()
    inventory, token_info = _package_inventory(profile, skills, tokenizer)
    _, encoder = _select_tokenizer(tokenizer)
    workflow = _workflow_for_profile(profile_name)
    declared = _declared_selection(profile_name, workflow, stage=stage, risk=risk, domain=domain,
                                   conditionals=list(conditionals or []), skills=skills,
                                   installed_names=set(profile["include"]))
    files: list[dict] = []
    missing: list[dict] = []
    for entry in declared["skills"]:
        skill = entry["skill"]
        if skill not in skills:
            missing.append({"skill": skill, "reason": "unknown_catalog_skill"})
            continue
        if entry["source"] == "generated_package":
            label = f"skills/{skill}/SKILL.md"
            match = next((r for r in inventory["files"] if r["path"] == label), None)
            if match is None:
                missing.append({"skill": skill, "path": label, "reason": "not_in_generated_package"})
                continue
            record = {k: v for k, v in match.items() if k not in {"role", "conditional_group"}}
        else:
            # Manual/other-package skills are read from their canonical source path.
            # This is explicitly NOT the installed package inventory.
            source = ROOT / Path(skills[skill]["path"])
            label = source.relative_to(ROOT).as_posix()
            if not source.is_file():
                missing.append({"skill": skill, "path": label, "reason": "not_in_catalog_source"})
                continue
            data = source.read_bytes()
            metadata_bytes, body_bytes = _split_skill(data)
            record = {"path": label, "skill": skill, "sha256": _sha256(data), "bytes": len(data),
                      "lines": _line_count(data), "classification": "skill_body",
                      "metadata_bytes": metadata_bytes, "body_bytes": body_bytes}
            if token_info.get("available"):
                record["tokens"] = _token_count(encoder, data)
        record["role"] = entry["role"]
        record["conditional_group"] = entry.get("conditional_group")
        record["source_kind"] = entry["source"]
        record["installed_in_profile"] = entry["installed_in_profile"]
        files.append(record)
    declared_totals = _totals(files)
    declared_out = {
        "label": "declared_stage_load_set_not_actual_host_loading",
        "description": declared["description"],
        "workflow_profile": declared["workflow"],
        "stage": declared["stage"], "risk": declared["risk"], "domain": declared["domain"],
        "conditionals": declared["conditionals"], "risk_conditionals": declared["risk_conditionals"],
        "selection": {"skills": declared["skills"], "warnings": declared["warnings"]},
        "files": files,
        "missing": missing,
        "totals": declared_totals,
        "tokens": (
            {**token_info, "unique_files": sum(r.get("tokens") or 0 for r in files)}
            if token_info.get("available")
            else {**token_info, "unique_files": None}
        ),
    }
    return {
        "schema_version": SCHEMA_VERSION,
        "tool": {"name": TOOL_NAME, "version": TOOL_VERSION,
                 "line_count_method": "str.splitlines() on decoded UTF-8",
                 "measurement_kind": "static_input_bytes_not_observed_llm_tokens"},
        "commit": _git_commit(),
        "repository_version": package_version(),
        "profile": {"name": profile_name, "channel": profile["channel"],
                    "installed_entries": len(profile["include"]),
                    "include": list(profile["include"]),
                    "description": profile["description"]},
        "selection": {"stage": stage, "risk": risk, "domain": domain,
                      "conditionals": list(conditionals or [])},
        "installed": inventory,
        "declared_load_set": declared_out,
        "tokens": (
            {**token_info,
             "installed_total": sum(r.get("tokens") or 0 for r in inventory["files"]),
             "declared_load_set_total": sum(r.get("tokens") or 0 for r in files)}
            if token_info.get("available")
            else {**token_info, "installed_total": None, "declared_load_set_total": None}
        ),
    }


def _path_within_root(raw_path: str, root: Path, index: int) -> tuple[Path, Path]:
    if "\x00" in raw_path:
        raise InputError(f"event {index}: invalid path")
    given = Path(raw_path).expanduser()
    if any(part == ".." for part in given.parts):
        raise InputError(f"event {index}: invalid path contains parent traversal: {raw_path}")
    if given.is_absolute():
        try:
            relative = given.resolve().relative_to(root)
        except ValueError:
            raise InputError(f"event {index}: path escapes measurement root: {raw_path}") from None
        # Walk the relative components under root; reject a symlink component.
        cursor = root
        for part in relative.parts:
            cursor = cursor / part
            if cursor.is_symlink():
                raise InputError(f"event {index}: symlink read is not accepted: {raw_path}")
        if not cursor.exists():
            raise InputError(f"event {index}: referenced file does not exist: {raw_path}")
        return cursor, cursor.resolve()
    cursor = root
    for part in given.parts:
        cursor = cursor / part
        if cursor.is_symlink():
            raise InputError(f"event {index}: symlink read is not accepted: {raw_path}")
    if not cursor.exists():
        raise InputError(f"event {index}: referenced file does not exist: {raw_path}")
    if not cursor.is_file():
        raise InputError(f"event {index}: not a regular file: {raw_path}")
    try:
        cursor.resolve().relative_to(root)
    except ValueError:
        raise InputError(f"event {index}: path escapes measurement root: {raw_path}") from None
    return cursor, cursor.resolve()


def measure_load_set(load_path: Path, *, root: Path, tokenizer_name: str | None) -> dict:
    if not root.is_dir():
        raise InputError(f"root directory not found: {root}")
    root = root.resolve()
    try:
        raw = load_json(load_path)
    except FileNotFoundError:
        raise InputError(f"load set not found: {load_path}") from None
    except (OSError, ValueError) as error:
        raise InputError(f"load set is not valid JSON: {error}") from None
    if isinstance(raw, dict):
        events = raw.get("events")
    else:
        events = raw
    if not isinstance(events, list):
        raise InputError("load set must be a list of read events or an object with an 'events' list")
    token_info, encoder = _select_tokenizer(tokenizer_name)
    parsed: list[dict] = []
    by_file: dict[str, dict] = {}
    for index, event in enumerate(events):
        if not isinstance(event, dict):
            raise InputError(f"event {index} must be an object")
        raw_path = event.get("path")
        if not isinstance(raw_path, str) or not raw_path.strip():
            raise InputError(f"event {index} has no path")
        file_path, resolved = _path_within_root(raw_path, root, index)
        rel_path = resolved.relative_to(root).as_posix()
        data = file_path.read_bytes()
        size = len(data)
        start, end = event.get("start"), event.get("end")
        if (start is None) != (end is None):
            raise InputError(f"event {index}: start and end must be provided together")
        if start is None:
            start, end = 0, size
        else:
            if (isinstance(start, bool) or isinstance(end, bool)
                    or not isinstance(start, int) or not isinstance(end, int)):
                raise InputError(f"event {index}: byte range must use integers")
            if start < 0 or end <= start or end > size:
                raise InputError(f"event {index}: malformed byte range [{start}, {end}) for {size}-byte file")
        kind = event.get("kind")
        if kind is not None and kind not in LOAD_CLASSES:
            raise InputError(f"event {index}: unknown classification {kind!r}; expected one of {LOAD_CLASSES}")
        rel_obj = Path(rel_path)
        base_kind = kind or _classify(rel_obj)
        if base_kind == "skill_body" and rel_obj.name != "SKILL.md":
            base_kind = "asset" if kind is None else base_kind
        meta_cut = _split_skill(data)[0] if rel_obj.name == "SKILL.md" else 0
        loaded_classes = _zero_classes()
        metadata_bytes = body_bytes = 0
        if base_kind == "metadata":
            metadata_bytes = end - start
            loaded_classes["metadata"] = end - start
        elif base_kind == "skill_body":
            meta_overlap = max(0, min(end, meta_cut) - start) if start < meta_cut else 0
            metadata_bytes = meta_overlap
            body_bytes = (end - start) - meta_overlap
            loaded_classes["metadata"] = metadata_bytes
            loaded_classes["skill_body"] = body_bytes
        elif base_kind == "reference":
            loaded_classes["reference"] = end - start
        elif base_kind == "tool_output":
            loaded_classes["tool_output"] = end - start
        else:
            loaded_classes["asset"] = end - start
        segment = data[start:end]
        parsed.append({
            "index": index,
            "path": rel_path,
            "sha256": _sha256(data),
            "classification": base_kind,
            "bytes_loaded": end - start,
            "byte_range": [start, end] if (start, end) != (0, size) else None,
            "metadata_bytes": metadata_bytes,
            "body_bytes": body_bytes,
            "by_classification": {k: v for k, v in loaded_classes.items() if v},
            "tokens": _token_count(encoder, segment) if token_info.get("available") else None,
        })
        if rel_path not in by_file:
            by_file[rel_path] = {
                "path": rel_path,
                "sha256": _sha256(data),
                "file_bytes": size,
                "file_lines": _line_count(data),
                "classification": base_kind,
                "loaded_ranges": [],
            }
        by_file[rel_path]["loaded_ranges"].append([start, end])
    cumulative_classes = _zero_classes()
    cumulative_metadata = cumulative_body = 0
    for item in parsed:
        for cls, amount in item["by_classification"].items():
            cumulative_classes[cls] += amount
        cumulative_metadata += item["metadata_bytes"]
        cumulative_body += item["body_bytes"]
    unique_files = []
    for rel_path in sorted(by_file):
        record = by_file[rel_path]
        merged: list[list[int]] = []
        for start, end in sorted(record["loaded_ranges"]):
            if merged and start <= merged[-1][1]:
                merged[-1][1] = max(merged[-1][1], end)
            else:
                merged.append([start, end])
        record["loaded_ranges"] = merged
        record["loaded_bytes"] = sum(end - start for start, end in merged)
        record["loaded_full"] = merged == [[0, record["file_bytes"]]] if record["file_bytes"] else False
        unique_files.append(record)
    unique_file_bytes = sum(record["file_bytes"] for record in unique_files)
    unique_loaded_bytes = sum(record["loaded_bytes"] for record in unique_files)
    cumulative_bytes = sum(item["bytes_loaded"] for item in parsed)
    # A repeat read is any event that reads bytes already covered by an earlier
    # event for the same file (including a full re-read after a partial read).
    repeated_reads = 0
    for record in unique_files:
        ranges = sorted(record["loaded_ranges"])
        # Count events for this path beyond the first (an event is a read event
        # even if its range overlaps an earlier one).
        repeated_reads += max(0, sum(1 for item in parsed if item["path"] == record["path"]) - 1)
    return {
        "schema_version": SCHEMA_VERSION,
        "tool": {"name": TOOL_NAME, "version": TOOL_VERSION,
                 "line_count_method": "str.splitlines() on decoded UTF-8",
                 "measurement_kind": "static_input_bytes_not_observed_llm_tokens"},
        "commit": _git_commit(),
        "repository_version": package_version(),
        "root": root.as_posix(),
        "label": "actual_load_events_reported_by_caller_not_model_billing",
        "events_count": len(parsed),
        "repeated_reads": repeated_reads,
        "unique_files": unique_files,
        "unique_file_bytes": unique_file_bytes,
        "unique_loaded_bytes": unique_loaded_bytes,
        "cumulative_bytes": cumulative_bytes,
        "totals": {
            "events": len(parsed),
            "unique_files": len(unique_files),
            "unique_file_bytes": unique_file_bytes,
            "unique_loaded_bytes": unique_loaded_bytes,
            "cumulative_bytes": cumulative_bytes,
            "cumulative_metadata_bytes": cumulative_metadata,
            "cumulative_body_bytes": cumulative_body,
            "cumulative_by_classification": cumulative_classes,
        },
        "events": parsed,
        "tokens": (
            {**token_info,
             "cumulative": sum(item["tokens"] or 0 for item in parsed),
             "unique_full_files": sum(
                 _token_count(encoder, (root / r["path"]).read_bytes()) or 0
                 for r in unique_files if r["loaded_full"]
             )}
            if token_info.get("available")
            else {**token_info, "cumulative": None, "unique_full_files": None}
        ),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--profile", help="Agent Plugin packaging profile to measure")
    parser.add_argument("--stage", help="declare a stage load set (classify, specify, plan, build, prove, release, operate, evolve)")
    parser.add_argument("--risk", default="L2", help="risk level for declared conditional selection (default L2)")
    parser.add_argument("--domain", help="domain build skill suffix for the build stage (for example python)")
    parser.add_argument("--conditional", action="append", default=[], help="conditional group to include (repeatable)")
    parser.add_argument("--load-set", type=Path, help="JSON file of ordered actual read events")
    parser.add_argument("--root", type=Path, default=ROOT, help="containment root for --load-set (default repository root)")
    parser.add_argument("--tokenizer", help="named tokenizer adapter (for example tiktoken:cl100k_base); unavailable returns null")
    parser.add_argument("--json", action="store_true", help="print JSON on stdout")
    parser.add_argument("--out", type=Path, help="also write JSON to this path")
    args = parser.parse_args(argv)
    try:
        if args.load_set is not None:
            if args.profile is not None:
                raise InputError("choose either --profile or --load-set, not both")
            if args.stage is not None or args.conditional or args.domain is not None:
                raise InputError("--stage/--conditional/--domain apply only to --profile")
            result = measure_load_set(args.load_set, root=args.root, tokenizer_name=args.tokenizer)
        else:
            if args.profile is None:
                raise InputError("--profile or --load-set is required")
            result = measure_profile(args.profile, stage=args.stage, risk=args.risk, domain=args.domain,
                                     conditionals=args.conditional, tokenizer=args.tokenizer)
        payload = dump_json(result)
    except InputError as error:
        if args.json:
            print(dump_json({"status": "error", "error": str(error)}))
        else:
            print(f"ERROR: {error}", file=sys.stderr)
        return 2
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(payload, encoding="utf-8")
    if args.json:
        print(payload, end="")
    else:
        if args.load_set is not None:
            print(f"events: {result['events_count']}  unique files: {len(result['unique_files'])}  "
                  f"unique file bytes: {result['unique_file_bytes']}  unique loaded bytes: "
                  f"{result['unique_loaded_bytes']}  cumulative bytes: {result['cumulative_bytes']}")
            print(f"cumulative by classification: {result['totals']['cumulative_by_classification']}")
        else:
            inst = result["installed"]
            declared = result["declared_load_set"]
            print(f"profile: {result['profile']['name']}  entries: {result['profile']['installed_entries']}  "
                  f"raw logical package bytes: {inst['raw_logical_package_bytes']}  zip bytes: {inst['compressed_zip_bytes']}")
            print(f"declared load set ({result['selection']['stage'] or 'initial'}, risk {result['selection']['risk']}): "
                  f"{declared['totals']['files']} files  {declared['totals']['bytes']} bytes  "
                  f"body {declared['totals']['body_bytes']}  metadata {declared['totals']['metadata_bytes']}")
            print("declared load set is NOT observed host loading or LLM token usage.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
