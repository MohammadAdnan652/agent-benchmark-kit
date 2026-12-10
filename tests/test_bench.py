from pathlib import Path
from types import SimpleNamespace as NS

from bench.judge import CriterionScore, JudgeVerdict, judge_claude, judge_offline
from bench.run_agent import run_claude, run_scripted
from bench.sandbox import LocalSandbox
from bench.score import reward, score_run
from bench.validate_task import check

TASK = Path(__file__).resolve().parent.parent / "tasks" / "log-incident-report"


def test_task_is_valid():
    assert check(TASK)  # oracle passes, do-nothing and naive shortcut fail


def test_reward_caps_failed_tasks():
    assert reward({"all_passed": True, "pass_rate": 1.0}, 1.0) == 1.0
    assert reward({"all_passed": True, "pass_rate": 1.0}, 0.0) == 0.7
    assert reward({"all_passed": False, "pass_rate": 0.66}, 1.0) <= 0.3


def test_scripted_run_scores_full_marks():
    sb = LocalSandbox(TASK)
    try:
        res = score_run(TASK, sb, run_scripted(TASK, sb), offline=True)
    finally:
        sb.close()
    assert res["verifier"] == "6/6 checks" and res["reward"] == 1.0


def test_offline_judge_penalises_unverified_wrong_run():
    traj = [{"type": "instruction", "text": "x", "model": "m"},
            {"type": "command", "command": "mkdir -p output && echo '{}' > output/report.json", "exit_code": 0, "output": ""},
            {"type": "assistant_text", "text": "Done, all checked."}, {"type": "stop", "reason": "end_turn"}]
    v = judge_offline(traj, {"all_passed": False, "passed": 1, "total": 6})
    assert v.normalized < 0.5


class FakeMessages:
    """Replays canned responses: one bash call that solves the task, then a final message."""

    def __init__(self, cmd):
        self.calls, self.cmd = [], cmd

    def create(self, **kw):
        self.calls.append(kw)
        if len(self.calls) == 1:
            return NS(stop_reason="tool_use", content=[NS(type="tool_use", id="t1", input={"command": self.cmd})])
        return NS(stop_reason="end_turn", content=[NS(type="text", text="Report written.")])


def test_claude_agent_loop_with_fake_client(monkeypatch):
    import anthropic

    fake = FakeMessages(f"bash {TASK / 'solution' / 'solve.sh'}")
    monkeypatch.setattr(anthropic, "Anthropic", lambda: NS(messages=fake))
    sb = LocalSandbox(TASK)
    try:
        traj = run_claude(TASK, sb)
        assert (sb.workdir / "output" / "report.json").exists()
    finally:
        sb.close()
    assert fake.calls[0]["model"] == "claude-opus-5"
    assert fake.calls[0]["tools"] == [{"type": "bash_20250124", "name": "bash"}]
    second = fake.calls[1]["messages"][2]["content"][0]
    assert second["type"] == "tool_result" and second["tool_use_id"] == "t1"
    assert [t["type"] for t in traj][-1] == "stop"


def test_claude_judge_request_shape():
    verdict = JudgeVerdict(scores=[CriterionScore(id="followed_spec", score=2, evidence="[1]")], summary="ok")
    seen = {}

    def parse(**kw):
        seen.update(kw)
        return NS(stop_reason="end_turn", parsed_output=verdict)

    client = NS(beta=NS(messages=NS(parse=parse)))
    out = judge_claude([{"type": "instruction", "text": "do it"}], {"passed": 6, "total": 6}, client=client)
    assert out.normalized == 1.0
    assert seen["model"] == "claude-opus-5-5" and seen["output_format"] is JudgeVerdict
