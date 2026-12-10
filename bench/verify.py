"""Run a task's verifier against a finished sandbox and return the share of checks passed."""
from __future__ import annotations

import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path


def verify(task_dir: Path, sandbox) -> dict:
    workdir = sandbox.workdir
    if hasattr(sandbox, "copy_out"):  # Docker: check a copy of /app on the host
        workdir = sandbox.copy_out(Path(tempfile.mkdtemp(prefix="verify-")))
    env = {**os.environ, "TASK_WORKDIR": str(workdir)}
    p = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", str(task_dir / "tests")],
                       capture_output=True, text=True, env=env)
    out = p.stdout + p.stderr
    passed = int(m.group(1)) if (m := re.search(r"(\d+) passed", out)) else 0
    failed = int(m.group(1)) if (m := re.search(r"(\d+) failed", out)) else 0
    errors = int(m.group(1)) if (m := re.search(r"(\d+) error", out)) else 0
    total = passed + failed + errors
    return {"passed": passed, "total": total, "all_passed": p.returncode == 0 and total > 0,
            "pass_rate": round(passed / total, 3) if total else 0.0, "log": out[-4000:]}
