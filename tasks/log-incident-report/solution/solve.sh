#!/usr/bin/env bash
# Reference (oracle) solution. Run from the task's working directory.
set -euo pipefail
mkdir -p output
python3 - <<'PY'
import json, collections
errs = []
for line in open("logs/service.log"):
    parts = line.split()
    if len(parts) > 1 and parts[1] == "ERROR":
        kv = dict(p.split("=", 1) for p in parts[2:] if "=" in p)
        errs.append((parts[0], kv["code"], kv["user"]))
codes = collections.Counter(c for _, c, _ in errs)
json.dump({
    "total_errors": len(errs),
    "top_error_code": codes.most_common(1)[0][0],
    "first_error_at": errs[0][0],
    "affected_users": len({u for _, _, u in errs}),
}, open("output/report.json", "w"), indent=2)
PY
