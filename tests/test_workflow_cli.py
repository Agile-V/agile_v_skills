"""Command-line behaviour of the workflow record checkers (tools/check_*.py).

Every checker resolves relative paths against the caller's working directory,
reports unreadable or malformed input with exit code 2 (a JSON error object
with --json, never a traceback), uses format checking and works on files
outside the repository. Exit 1 is reserved for error findings.
"""
from __future__ import annotations

import json
from pathlib import Path
import shutil
import subprocess
import sys

import pytest

ROOT = Path(__file__).resolve().parents[1]
TOOLS = ROOT / "tools"
FIXTURES = ROOT / "tests" / "fixtures" / "schemas"
TRACE_FIXTURES = ROOT / "tests" / "fixtures" / "trace"
EXTENSION_DIR = ROOT / "extensions" / "security-review-lens"
PROFILE = ROOT / "profiles" / "workflows" / "production-software.yaml"


def run(cwd: Path, tool: str, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(TOOLS / tool), *args], cwd=cwd, text=True, capture_output=True, check=False,
    )


def parse(result: subprocess.CompletedProcess) -> dict:
    try:
        return json.loads(result.stdout)
    except json.JSONDecodeError as error:  # pragma: no cover - diagnostic
        raise AssertionError(f"stdout is not JSON ({error}):\n{result.stdout}\n{result.stderr}") from error


def fixture(name: str) -> dict:
    return json.loads((FIXTURES / f"{name}.json").read_text(encoding="utf-8"))


def write(directory: Path, name: str, content) -> str:
    path = directory / name
    path.write_text(content if isinstance(content, str) else json.dumps(content), encoding="utf-8")
    return name


# (tool, positive source file, argv builder for a relative file name)
CHECKERS = {
    "requirements": ("check_requirements.py", FIXTURES / "requirements_v2.positive.json",
                     lambda name: ["--file", name]),
    "execution-plan": ("check_execution_plan.py", FIXTURES / "execution_plan.positive.json",
                       lambda name: ["--file", name, "--frontier"]),
    "dod-policy": ("check_definition_of_done.py", FIXTURES / "definition_of_done.positive.json",
                   lambda name: ["--policy", name]),
    "dod-result": ("check_definition_of_done.py", FIXTURES / "definition_of_done_result.positive.json",
                   lambda name: ["--policy", str(FIXTURES / "definition_of_done.positive.json"), "--result", name]),
    "trace": ("check_trace.py", TRACE_FIXTURES / "release-ready.json",
              lambda name: ["--graph", name, "--stage", "gate_2"]),
    "status": ("check_workflow_records.py", FIXTURES / "workflow_status.positive.json",
               lambda name: ["--kind", "status", "--file", name]),
    "operational": ("check_workflow_records.py", FIXTURES / "operational_acceptance.positive.json",
                    lambda name: ["--kind", "operational", "--file", name]),
    "cycle-review": ("check_workflow_records.py", FIXTURES / "cycle_review.positive.json",
                     lambda name: ["--kind", "cycle-review", "--file", name]),
    "record-extension": ("check_workflow_records.py", None,
                         lambda name: ["--kind", "extension", "--file", name]),
    "profile": ("check_workflow_profiles.py", None, lambda name: ["--profile", name]),
    "extension": ("check_extensions.py", None, lambda name: ["--file", name]),
}

MALFORMED = {
    "invalid-json": ("record.json", "{\"schema_version\": \"1.0\",\n"),
    "invalid-yaml": ("record.yaml", "schema_version: \"1.0\"\nnodes: [unclosed\n"),
    "list-root-json": ("record.json", "[{\"schema_version\": \"1.0\"}]"),
    "list-root-yaml": ("record.yaml", "- schema_version: \"1.0\"\n"),
    "scalar-root": ("record.yaml", "just a string\n"),
    "empty-json": ("record.json", ""),
    "empty-yaml": ("record.yaml", ""),
    "unquoted-yaml-datetime": ("record.yaml", "schema_version: \"1.0\"\ngenerated_at: 2026-12-01T10:00:00Z\n"),
    "non-string-key": ("record.yaml", "schema_version: \"1.0\"\n1: one\n"),
}


def _copy_extension(directory: Path) -> str:
    target = directory / "lens"
    shutil.copytree(EXTENSION_DIR, target)
    return "lens/extension.yaml"


@pytest.mark.parametrize("checker", sorted(CHECKERS))
def test_relative_path_resolves_against_working_directory(tmp_path: Path, checker: str) -> None:
    tool, source, argv = CHECKERS[checker]
    if checker in {"profile"}:
        name = write(tmp_path, "profile.yaml", PROFILE.read_text(encoding="utf-8"))
    elif checker in {"extension", "record-extension"}:
        name = _copy_extension(tmp_path)
    else:
        name = write(tmp_path, source.name, source.read_text(encoding="utf-8"))
    result = run(tmp_path, tool, *argv(name), "--json")
    assert result.returncode == 0, f"{checker}: {result.stdout}\n{result.stderr}"
    payload = parse(result)
    text = json.dumps(payload)
    assert str((tmp_path / name).resolve().as_posix()) in text, text


@pytest.mark.parametrize("defect", sorted(MALFORMED))
@pytest.mark.parametrize("checker", sorted(CHECKERS))
def test_malformed_input_exits_2_with_json_error(tmp_path: Path, checker: str, defect: str) -> None:
    tool, _, argv = CHECKERS[checker]
    filename, content = MALFORMED[defect]
    name = write(tmp_path, filename, content)
    result = run(tmp_path, tool, *argv(name), "--json")
    assert result.returncode == 2, f"{checker}/{defect}: {result.stdout}\n{result.stderr}"
    assert "Traceback" not in result.stderr, result.stderr
    payload = parse(result)
    assert payload["status"] == "error"
    assert isinstance(payload["error"], str) and payload["error"]
    assert payload["file"] == (tmp_path / name).resolve().as_posix()


def test_unquoted_yaml_datetime_names_the_field(tmp_path: Path) -> None:
    name = write(tmp_path, "status.yaml", MALFORMED["unquoted-yaml-datetime"][1])
    result = run(tmp_path, "check_workflow_records.py", "--kind", "status", "--file", name, "--json")
    assert result.returncode == 2
    assert "generated_at" in parse(result)["error"]
    assert "quote" in parse(result)["error"]


@pytest.mark.parametrize("checker", sorted(CHECKERS))
def test_missing_file_exits_2(tmp_path: Path, checker: str) -> None:
    tool, _, argv = CHECKERS[checker]
    result = run(tmp_path, tool, *argv("does-not-exist.yaml"), "--json")
    assert result.returncode == 2, f"{checker}: {result.stdout}\n{result.stderr}"
    payload = parse(result)
    assert payload["status"] == "error" and "not found" in payload["error"]
    plain = run(tmp_path, tool, *argv("does-not-exist.yaml"))
    assert plain.returncode == 2
    assert plain.stdout == ""
    assert "not found" in plain.stderr and "Traceback" not in plain.stderr


def test_profile_outside_repository_is_checked(tmp_path: Path) -> None:
    write(tmp_path, "profile.yaml", PROFILE.read_text(encoding="utf-8"))
    result = run(tmp_path, "check_workflow_profiles.py", "--profile", "profile.yaml", "--json")
    assert result.returncode == 0, result.stdout + result.stderr
    [entry] = parse(result)["results"]
    assert entry["profile"] == (tmp_path / "profile.yaml").resolve().as_posix()
    inside = run(ROOT, "check_workflow_profiles.py", "--profile", str(PROFILE), "--json")
    assert parse(inside)["results"][0]["profile"] == "profiles/workflows/production-software.yaml"


def test_profile_schema_error_is_a_finding_not_an_input_error(tmp_path: Path) -> None:
    write(tmp_path, "profile.yaml", "schema_version: \"1.0\"\n")
    result = run(tmp_path, "check_workflow_profiles.py", "--profile", "profile.yaml", "--json")
    assert result.returncode == 1, result.stdout + result.stderr
    assert {item["code"] for item in parse(result)["results"][0]["findings"]} == {"PROFILE_SCHEMA"}


def test_extension_outside_repository_is_checked(tmp_path: Path) -> None:
    name = _copy_extension(tmp_path)
    result = run(tmp_path, "check_extensions.py", "--file", name, "--json")
    assert result.returncode == 0, result.stdout + result.stderr
    [entry] = parse(result)["results"]
    assert entry["file"] == (tmp_path / name).resolve().as_posix()


def test_kind_extension_delegates_to_extension_checker(tmp_path: Path) -> None:
    name = _copy_extension(tmp_path)
    good = run(tmp_path, "check_workflow_records.py", "--kind", "extension", "--file", name, "--json")
    assert good.returncode == 0, good.stdout + good.stderr
    assert parse(good)["kind"] == "extension"

    (tmp_path / "lens" / "lens.md").write_text("tampered\n", encoding="utf-8")
    bad = run(tmp_path, "check_workflow_records.py", "--kind", "extension", "--file", name, "--json")
    direct = run(tmp_path, "check_extensions.py", "--file", name, "--json")
    assert bad.returncode == 1 == direct.returncode
    codes = [item["code"] for item in parse(bad)["findings"]]
    assert "EXT_DIGEST_MISMATCH" in codes
    assert parse(bad)["findings"] == parse(direct)["results"][0]["findings"]


def test_format_checker_rejects_invalid_date_time(tmp_path: Path) -> None:
    record = fixture("workflow_status.positive")
    record["generated_at"] = "yesterday"
    name = write(tmp_path, "status.json", record)
    result = run(tmp_path, "check_workflow_records.py", "--kind", "status", "--file", name, "--json")
    assert result.returncode == 1, result.stdout + result.stderr
    findings = parse(result)["findings"]
    assert any(item["code"] == "SCHEMA_INVALID" and "yesterday" in item["message"] for item in findings), findings


def test_schema_invalid_record_reports_findings_without_crashing(tmp_path: Path) -> None:
    plan = fixture("execution_plan.positive")
    plan["nodes"] = None
    name = write(tmp_path, "plan.json", plan)
    result = run(tmp_path, "check_execution_plan.py", "--file", name, "--frontier", "--json")
    assert result.returncode == 1, result.stdout + result.stderr
    payload = parse(result)
    assert payload["frontier"] == []
    assert {item["code"] for item in payload["findings"]} == {"SCHEMA_INVALID"}


def test_dod_policy_findings_are_reported_once(tmp_path: Path) -> None:
    policy = fixture("definition_of_done.positive")
    policy["checks"].append(dict(policy["checks"][0]))
    policy_name = write(tmp_path, "policy.json", policy)
    result_name = write(tmp_path, "result.json", fixture("definition_of_done_result.positive"))
    alone = parse(run(tmp_path, "check_definition_of_done.py", "--policy", policy_name, "--json"))
    combined_run = run(tmp_path, "check_definition_of_done.py", "--policy", policy_name, "--result", result_name, "--json")
    assert combined_run.returncode == 1, combined_run.stdout + combined_run.stderr
    combined = parse(combined_run)
    keys = [(item["code"], item["message"], item.get("path")) for item in combined["findings"]]
    assert len(keys) == len(set(keys)), keys
    assert "DOD_POLICY_INVALID" not in {item["code"] for item in combined["findings"]}
    for item in alone["findings"]:
        assert keys.count((item["code"], item["message"], item.get("path"))) == 1
    assert combined["errors"] == sum(1 for item in combined["findings"] if item["severity"] == "error")


def test_argparse_usage_error_exits_2(tmp_path: Path) -> None:
    result = run(tmp_path, "check_workflow_records.py", "--kind", "unknown", "--file", "x.json")
    assert result.returncode == 2


def test_test_reference_resolution() -> None:
    from tools.check_extensions import has_test_reference

    assert has_test_reference("tests/test_workflow_cli.py::test_test_reference_resolution")
    assert has_test_reference("tests/test_workflow_cli.py::test_missing_file_exits_2[trace]")
    assert has_test_reference("tests/test_workflow_cli.py")
    assert not has_test_reference("tests/test_workflow_cli.py::test_does_not_exist")
    assert not has_test_reference("tests/missing_file.py::test_x")
    assert not has_test_reference("../outside.py::test_x")
    assert not has_test_reference("")


def test_extension_checker_passes_test_exists_when_supported(monkeypatch: pytest.MonkeyPatch) -> None:
    from contracts import workflow
    from tools import check_extensions

    skills = {entry["name"]: entry for entry in json.loads((ROOT / "catalog" / "skills.json").read_text())["skills"]}
    seen: dict = {}

    def with_test_exists(manifest, *, skills, file_exists=None, file_digest=None, test_exists=None):
        seen["real"] = test_exists("tests/test_workflow_cli.py::test_extension_checker_passes_test_exists_when_supported")
        seen["missing"] = test_exists("tests/test_workflow_cli.py::test_no_such_test")
        return []

    def without_test_exists(manifest, *, skills, file_exists=None, file_digest=None):
        seen["legacy"] = True
        return []

    manifest = EXTENSION_DIR / "extension.yaml"
    monkeypatch.setattr(workflow, "extension_manifest_findings", with_test_exists)
    assert check_extensions.check(manifest, skills)["findings"] == []
    assert seen == {"real": True, "missing": False}
    monkeypatch.setattr(workflow, "extension_manifest_findings", without_test_exists)
    assert check_extensions.check(manifest, skills)["findings"] == []
    assert seen["legacy"] is True


def test_guarded_turns_a_crash_into_an_input_error() -> None:
    from tools._common import CheckerInputError, guarded

    def broken(_record):
        raise TypeError("unhashable type: 'list'")

    with pytest.raises(CheckerInputError, match="could not evaluate"):
        guarded(broken, {})
