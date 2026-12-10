"""Verifier for log-incident-report. Run with the task's working directory as TASK_WORKDIR (default /app)."""
import json
import os
from pathlib import Path

import pytest

WORKDIR = Path(os.environ.get("TASK_WORKDIR", "/app"))
REPORT = WORKDIR / "output" / "report.json"
EXPECTED = {
    "total_errors": 47,
    "top_error_code": "E1042",
    "first_error_at": "2026-11-03T08:01:24Z",
    "affected_users": 34,
}


@pytest.fixture(scope="module")
def report():
    assert REPORT.exists(), "output/report.json was not created"
    return json.loads(REPORT.read_text())


def test_exact_keys(report):
    assert set(report) == set(EXPECTED)


@pytest.mark.parametrize("key", list(EXPECTED))
def test_value(report, key):
    assert report[key] == EXPECTED[key]


def test_logs_untouched():
    import hashlib
    digest = hashlib.sha256((WORKDIR / "logs" / "service.log").read_bytes()).hexdigest()
    assert digest == "cb73721640f41d77c464e5641ccfa25135d73c34f3e61b28a87a7b3128690759", "logs/ was modified"
