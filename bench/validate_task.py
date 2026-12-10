"""Prove a task is well-formed before any agent sees it:
the reference solution must pass, and doing nothing or a plausible shortcut must fail.

    python -m bench.validate_task tasks/log-incident-report
"""
from __future__ import annotations

import sys
from pathlib import Path

from .sandbox import LocalSandbox
from .verify import verify

SHORTCUTS = {
    # A plausible lazy answer: counts every line mentioning ERROR, including the trap lines.
    "naive-grep": "mkdir -p output && python3 -c \"import json;L=[l for l in open('logs/service.log') if 'ERROR' in l];"
                  "json.dump({'total_errors':len(L),'top_error_code':'E1042','first_error_at':L[0].split()[0],"
                  "'affected_users':len({l.split('user=')[1].split()[0] for l in L})},open('output/report.json','w'))\"",
}


def check(task_dir: Path) -> bool:
    ok = True
    runs = {"oracle": f"bash {task_dir.resolve() / 'solution' / 'solve.sh'}", "do-nothing": "true", **SHORTCUTS}
    for name, cmd in runs.items():
        sb = LocalSandbox(task_dir)
        try:
            r = sb.run(cmd)
            v = verify(task_dir, sb)
        finally:
            sb.close()
        should_pass = name == "oracle"
        good = v["all_passed"] == should_pass
        ok &= good
        print(f"{'OK ' if good else 'BAD'}  {name:<11} exit={r.exit_code}  checks {v['passed']}/{v['total']}"
              f"  ({'should pass' if should_pass else 'should fail'})")
    return ok


if __name__ == "__main__":
    task = Path(sys.argv[1] if len(sys.argv) > 1 else "tasks/log-incident-report")
    sys.exit(0 if check(task) else 1)
