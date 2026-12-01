"""JSON Schema format checking is active, not silently skipped.

jsonschema only checks ``format: date-time`` when ``rfc3339-validator`` is
installed; without it every timestamp passes. The package is pinned in
requirements-test.txt, so its absence is a failure, not a skip.
"""
from __future__ import annotations

import importlib.util

import pytest
from jsonschema import Draft202012Validator, FormatChecker

from tools import build_release_manifest as rm

DATE_TIME = {"type": "string", "format": "date-time"}
DATE = {"type": "string", "format": "date"}


def _errors(schema: dict, value: str) -> list[str]:
    return [e.message for e in Draft202012Validator(schema, format_checker=FormatChecker()).iter_errors(value)]


def test_rfc3339_validator_installed():
    assert importlib.util.find_spec("rfc3339_validator") is not None, \
        "install requirements-test.txt: rfc3339-validator is required for format: date-time"
    assert "date-time" in FormatChecker().checkers


@pytest.mark.parametrize("value", ["not-a-timestamp", "2026-13-01T00:00:00Z", "2026-10-05 00:00:00",
                                   "2026-10-05T00:00:00", "2026-10-05"])
def test_bogus_date_time_rejected(value):
    assert _errors(DATE_TIME, value)


@pytest.mark.parametrize("value", ["2026-10-05T00:00:00Z", "2026-10-05T22:00:51.123+02:00"])
def test_valid_date_time_accepted(value):
    assert _errors(DATE_TIME, value) == []


def test_bogus_date_rejected():
    assert _errors(DATE, "2026-02-30")
    assert _errors(DATE, "2026-10-05") == []


def test_release_manifest_rejects_bogus_generated_at():
    manifest = rm.release_manifest(commit="f" * 40, generated_at="yesterday")
    assert any("date-time" in problem for problem in rm.validate_manifest(manifest))
