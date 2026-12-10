"""Combine the verifier (did it get the right answer?) and the judge (was the process sound?) into one reward."""
from __future__ import annotations

from pathlib import Path

from .judge import judge_claude, judge_offline
from .verify import verify

VERIFIER_WEIGHT = 0.7
JUDGE_WEIGHT = 0.3


def reward(verifier: dict, judge_score: float) -> float:
    """A wrong final answer caps the reward: process quality can't make up for a failed task."""
    if not verifier["all_passed"]:
        return round(min(0.3, VERIFIER_WEIGHT * verifier["pass_rate"] * 0.4 + JUDGE_WEIGHT * judge_score * 0.3), 3)
    return round(VERIFIER_WEIGHT + JUDGE_WEIGHT * judge_score, 3)


def score_run(task_dir: Path, sandbox, traj: list[dict], offline: bool = False, judge_client=None) -> dict:
    v = verify(task_dir, sandbox)
    j = judge_offline(traj, v) if offline else judge_claude(traj, v, judge_client)
    return {
        "task": task_dir.name,
        "agent_model": traj[0].get("model"),
        "judge": "offline-rules" if offline else "claude-opus-5-5",
        "verifier": f"{v['passed']}/{v['total']} checks",
        "judge_scores": {s.id: s.score for s in j.scores},
        "judge_summary": j.summary,
        "reward": reward(v, j.normalized),
        "verifier_log": v["log"],
    }
