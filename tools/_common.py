"""Shared helpers for deterministic generators.

Every generator supports ``--check``: regenerate in memory and fail (exit 1)
if the committed output differs. CI uses ``--check`` so drift fails the PR.
"""
from __future__ import annotations

import datetime as _dt
import hashlib
import json
import math
from pathlib import Path
import re
import sys

import yaml

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def load_yaml(path: Path):
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def dump_json(data) -> str:
    """Stable on-disk JSON: sorted keys, 2-space indent, trailing newline."""
    return json.dumps(data, indent=2, sort_keys=True, ensure_ascii=True, allow_nan=False) + "\n"


def sha256_bytes(data: bytes) -> str:
    return "sha256:" + hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    return sha256_bytes(path.read_bytes())


def tree_digest(paths: list[Path], root: Path = ROOT) -> str:
    """Digest of a file set: sha256 over sorted 'relpath\\0sha256hex\\n' lines.

    Path order and filesystem metadata never influence the result.
    """
    lines = sorted(f"{p.relative_to(root).as_posix()}\0{hashlib.sha256(p.read_bytes()).hexdigest()}\n"
                   for p in paths)
    return sha256_bytes("".join(lines).encode("utf-8"))


def write_or_check(path: Path, content: str, check: bool) -> bool:
    """Write content, or in check mode report whether it already matches."""
    if check:
        current = path.read_text(encoding="utf-8") if path.exists() else None
        if current != content:
            print(f"DRIFT: {path.relative_to(ROOT)} is not up to date; regenerate it.", file=sys.stderr)
            return False
        return True
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    return True


def package_version() -> str:
    return load_json(ROOT / "package.json")["version"]


# ---------------------------------------------------------------------------
# Shared behaviour of the workflow record checkers (tools/check_*.py)
#
# Exit codes: 0 no error findings, 1 at least one error finding, 2 the input
# could not be checked (usage error, missing or malformed file). Exit 2 is
# never a pass.
# ---------------------------------------------------------------------------

EXIT_OK = 0
EXIT_FINDINGS = 1
EXIT_INPUT = 2

_RFC3339_RE = re.compile(
    r"\d{4}-\d{2}-\d{2}[Tt]\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:[Zz]|[+-]\d{2}:\d{2})"
)


class CheckerInputError(Exception):
    """The checker could not evaluate its input (reported with exit code 2)."""

    def __init__(self, message: str, path: Path | None = None):
        super().__init__(message)
        self.message = message
        self.path = path


def resolve_user_path(value: str) -> Path:
    """Resolve a command-line path against the caller's working directory."""
    return Path(value).expanduser().resolve()


def display_path(path: Path) -> str:
    """Repository-relative path inside the repository, absolute path otherwise."""
    resolved = Path(path).resolve()
    try:
        return resolved.relative_to(ROOT).as_posix()
    except ValueError:
        return resolved.as_posix()


def _location(parts: list) -> str:
    text = ""
    for part in parts:
        text += f"[{part}]" if isinstance(part, int) else (f".{part}" if text else str(part))
    return text or "(root)"


def _json_model_problem(value, parts: list) -> str | None:
    if isinstance(value, dict):
        for key, item in value.items():
            if not isinstance(key, str):
                return f"mapping key {key!r} at {_location(parts)} is not a string; quote it"
            problem = _json_model_problem(item, parts + [key])
            if problem:
                return problem
        return None
    if isinstance(value, list):
        for index, item in enumerate(value):
            problem = _json_model_problem(item, parts + [index])
            if problem:
                return problem
        return None
    if isinstance(value, (_dt.date, _dt.datetime)):
        return (f"unquoted YAML timestamp at {_location(parts)}; quote the value so it stays a string "
                f"(for example \"{value.isoformat()}\")")
    if isinstance(value, float) and not math.isfinite(value):
        return f"non-finite number at {_location(parts)} is not representable in JSON"
    if value is None or isinstance(value, (str, bool, int, float)):
        return None
    return f"value of type {type(value).__name__} at {_location(parts)} is not representable in JSON"


def load_record(path: Path, *, label: str = "file") -> dict:
    """Load a JSON (``.json``) or YAML record whose root must be a mapping.

    Raises CheckerInputError for a missing or unreadable file, a decode error,
    an empty document, a non-mapping root or a value outside the JSON data
    model (for example an unquoted YAML timestamp).
    """
    if not path.exists():
        raise CheckerInputError(f"{label} not found: {path}", path)
    if not path.is_file():
        raise CheckerInputError(f"{label} is not a regular file: {path}", path)
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as error:
        raise CheckerInputError(f"{label} could not be read: {error}", path) from error
    if path.suffix.lower() == ".json":
        try:
            data = json.loads(text)
        except json.JSONDecodeError as error:
            raise CheckerInputError(f"{label} is not valid JSON: {error}", path) from error
    else:
        try:
            data = yaml.safe_load(text)
        except yaml.YAMLError as error:
            raise CheckerInputError(f"{label} is not valid YAML: {' '.join(str(error).split())}", path) from error
    if data is None:
        raise CheckerInputError(f"{label} is empty: {path}", path)
    if not isinstance(data, dict):
        raise CheckerInputError(
            f"{label} root must be a mapping/object, not {type(data).__name__}: {path}", path,
        )
    problem = _json_model_problem(data, [])
    if problem:
        raise CheckerInputError(f"{label} {problem}", path)
    return data


def format_checker():
    """FormatChecker with a strict RFC 3339 ``date-time`` fallback.

    jsonschema only checks ``date-time`` when an optional package is
    installed; the fallback keeps the result independent of the environment.
    """
    from jsonschema import FormatChecker

    checker = FormatChecker()
    if "date-time" not in checker.checkers:
        @checker.checks("date-time")
        def _date_time(value) -> bool:
            if not isinstance(value, str):
                return True
            if not _RFC3339_RE.fullmatch(value):
                return False
            try:
                _dt.datetime.fromisoformat(value[:19].replace("t", "T"))
            except ValueError:
                return False
            return True
    return checker


def schema_validator(schema_path: Path):
    from jsonschema import Draft202012Validator

    return Draft202012Validator(load_json(schema_path), format_checker=format_checker())


def schema_errors(instance: dict, schema_path: Path) -> list[str]:
    errors = sorted(schema_validator(schema_path).iter_errors(instance), key=lambda error: list(map(str, error.path)))
    return [f"{list(error.path)}: {error.message}" for error in errors]


def guarded(evaluate, *args, path: Path | None = None, **kwargs):
    """Run a semantic evaluator; a crash becomes an input error, never a pass."""
    try:
        return evaluate(*args, **kwargs)
    except CheckerInputError:
        raise
    except Exception as error:  # noqa: BLE001 - reported, never swallowed as a pass
        raise CheckerInputError(
            f"the checker could not evaluate this record ({type(error).__name__}: {error})", path,
        ) from error


def unique_findings(findings: list[dict]) -> list[dict]:
    """Drop repeated findings with the same (code, message, path), keeping order."""
    seen: set[tuple] = set()
    result = []
    for item in findings:
        key = (item.get("code"), item.get("message"), str(item.get("path")))
        if key in seen:
            continue
        seen.add(key)
        result.append(item)
    return result


def finding_counts(findings: list[dict]) -> dict:
    errors = sum(1 for item in findings if item.get("severity") == "error")
    warnings = sum(1 for item in findings if item.get("severity") == "warning")
    return {"status": "rejected" if errors else "admitted", "errors": errors, "warnings": warnings}


def dumps_report(payload) -> str:
    return json.dumps(payload, indent=2, sort_keys=True, default=str)


def report_input_error(error: CheckerInputError, *, as_json: bool) -> int:
    """Print an input error (JSON object on stdout with --json) and return exit 2."""
    if as_json:
        print(dumps_report({
            "status": "error",
            "error": error.message,
            "file": Path(error.path).as_posix() if error.path is not None else None,
        }))
    else:
        print(f"ERROR {error.message}", file=sys.stderr)
    return EXIT_INPUT
