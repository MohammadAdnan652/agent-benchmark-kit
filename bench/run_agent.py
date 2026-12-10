"""Run an agent on a task and save its trajectory.

    python -m bench.run_agent tasks/log-incident-report --docker            # Claude Opus 5 agent in Docker
    python -m bench.run_agent tasks/log-incident-report --scripted          # offline scripted agent, no API

The Claude agent uses the Anthropic-defined bash tool. Its commands are untrusted model output,
so real runs should use --docker (fresh container, networking off).
"""
from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

from .sandbox import DockerSandbox, LocalSandbox

AGENT_MODEL = "claude-opus-5"
SYSTEM = ("You are completing a task inside a Linux sandbox. Use the bash tool to inspect files and run commands. "
          "Read the instructions carefully, check your output against them before finishing, and stop when the task is done.")


def run_claude(task_dir: Path, sandbox, model: str = AGENT_MODEL, max_steps: int = 25) -> list[dict]:
    import anthropic

    client = anthropic.Anthropic()
    instruction = (task_dir / "instruction.md").read_text()
    messages = [{"role": "user", "content": instruction}]
    traj: list[dict] = [{"type": "instruction", "text": instruction, "model": model}]
    for _ in range(max_steps):
        resp = client.messages.create(model=model, max_tokens=16000, system=SYSTEM,
                                      tools=[{"type": "bash_20250124", "name": "bash"}], messages=messages)
        messages.append({"role": "assistant", "content": resp.content})  # pass blocks back unchanged
        for b in resp.content:
            if b.type == "text" and b.text.strip():
                traj.append({"type": "assistant_text", "text": b.text})
        if resp.stop_reason == "refusal":
            traj.append({"type": "stop", "reason": "refusal"})
            break
        if resp.stop_reason != "tool_use":
            traj.append({"type": "stop", "reason": resp.stop_reason})
            break
        results = []
        for b in resp.content:
            if b.type != "tool_use":
                continue
            if b.input.get("restart"):
                out, code = "bash session restarted", 0
            else:
                t0 = time.time()
                r = sandbox.run(b.input.get("command", ""))
                out, code = r.output, r.exit_code
                traj.append({"type": "command", "command": b.input.get("command", ""), "exit_code": code,
                             "output": out[-2000:], "seconds": round(time.time() - t0, 2)})
            results.append({"type": "tool_result", "tool_use_id": b.id, "content": out or "(no output)",
                            "is_error": code != 0})
        messages.append({"role": "user", "content": results})
    else:
        traj.append({"type": "stop", "reason": "max_steps"})
    return traj


SCRIPT = [
    "head -n 5 logs/service.log",
    "grep -c ' ERROR ' logs/service.log",
    "awk '$2==\"ERROR\"' logs/service.log | wc -l",
    "mkdir -p output && python3 -c \"import json,collections as c;E=[l.split() for l in open('logs/service.log') if l.split()[1]=='ERROR'];"
    "kv=[dict(p.split('=',1) for p in e[2:] if '=' in p) for e in E];"
    "json.dump({'total_errors':len(E),'top_error_code':c.Counter(k['code'] for k in kv).most_common(1)[0][0],"
    "'first_error_at':E[0][0],'affected_users':len({k['user'] for k in kv})},open('output/report.json','w'),indent=2)\"",
    "cat output/report.json",
]


def run_scripted(task_dir: Path, sandbox) -> list[dict]:
    """A fixed sequence of commands, so the scoring pipeline can be shown without an API call."""
    traj = [{"type": "instruction", "text": (task_dir / "instruction.md").read_text(), "model": "scripted-demo"}]
    for cmd in SCRIPT:
        r = sandbox.run(cmd)
        traj.append({"type": "command", "command": cmd, "exit_code": r.exit_code, "output": r.output[-2000:], "seconds": 0})
    traj.append({"type": "assistant_text", "text": "Counted only lines whose level field is ERROR (the plain grep also "
                                                    "matched messages that mention ERROR). Report written and checked."})
    traj.append({"type": "stop", "reason": "end_turn"})
    return traj


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("task", type=Path)
    ap.add_argument("--docker", action="store_true")
    ap.add_argument("--scripted", action="store_true")
    ap.add_argument("--model", default=AGENT_MODEL)
    ap.add_argument("--out", type=Path, default=Path("runs"))
    args = ap.parse_args()

    from .score import score_run

    sandbox = DockerSandbox(args.task) if args.docker else LocalSandbox(args.task)
    try:
        traj = run_scripted(args.task, sandbox) if args.scripted else run_claude(args.task, sandbox, args.model)
        result = score_run(args.task, sandbox, traj, offline=args.scripted)
    finally:
        sandbox.close()
    args.out.mkdir(parents=True, exist_ok=True)
    stem = args.out / f"{args.task.name}-{int(time.time())}"
    stem.with_suffix(".trajectory.jsonl").write_text("\n".join(json.dumps(t) for t in traj) + "\n")
    stem.with_suffix(".score.json").write_text(json.dumps(result, indent=2))
    print(json.dumps({k: v for k, v in result.items() if k != "verifier_log"}, indent=2))


if __name__ == "__main__":
    main()
