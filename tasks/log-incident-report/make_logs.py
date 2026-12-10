"""Regenerate the made-up service log for this task (deterministic)."""
import random
from datetime import datetime, timedelta
from pathlib import Path

rng = random.Random(2026)
t = datetime(2026, 11, 3, 8, 0, 0)
codes = ["E1042", "E2001", "E1042", "E3307", "E1042", "E2001"]
lines = []
for i in range(400):
    t += timedelta(seconds=rng.randint(1, 40))
    user = f"u{rng.randint(100, 160)}"
    r = rng.random()
    if r < 0.12:
        lines.append(f"{t.isoformat()}Z ERROR code={rng.choice(codes)} user={user} msg=\"request failed\"")
    elif r < 0.20:
        lines.append(f"{t.isoformat()}Z WARN code=W0{rng.randint(10, 99)} user={user} msg=\"slow response\"")
    else:
        lines.append(f"{t.isoformat()}Z INFO user={user} msg=\"ok\"")
    if rng.random() < 0.02:
        lines.append(f"{t.isoformat()}Z INFO user={user} msg=\"retrying after ERROR code=E9999\"")  # trap: not an error line
Path(__file__).with_name("environment").joinpath("logs", "service.log").write_text("\n".join(lines) + "\n")
