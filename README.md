# Agent benchmark kit

A small, working harness for building and scoring AI-agent benchmark tasks:
a containerised task with a hidden verifier, a check that the task itself is sound,
an agent runner that records the full trajectory, an LLM judge that grades the process,
and a reward that combines both.

> This is a public demo I built from scratch, with a made-up task and made-up data. It shows how I
> approach agent benchmarking in my day job; it contains no code, tasks or data from any employer or client.

## The pipeline

```
task spec ─► validate task ─► agent run (Claude Opus 5) ─► verifier tests ─┐
 (instruction,   oracle must pass,   bash tool in a fresh          (did it get the   ├─► reward
  Dockerfile,    shortcuts must fail  container, every step logged   right answer?)  │
  tests, oracle)                                                                     │
                         trajectory ─► LLM judge (Claude Opus 5.5) ──────────────────┘
                                       (was the process sound? rubric with cited evidence)
```

- **Reward** = 0.7 × verifier + 0.3 × judge when every check passes. A failed task is capped at 0.3,
  so a tidy process can never make up for a wrong answer.
- **Validation before agents**: `bench/validate_task.py` runs the reference solution (must pass),
  an empty run and a plausible shortcut (both must fail). A task that a shortcut can pass is a broken task.

## The example task: `log-incident-report`

The agent reads a service log and writes a JSON incident report. The trap: some INFO lines mention
`ERROR` in their message text. A quick `grep ERROR` counts them and gets the wrong answer; the spec
says only the level field counts.

```
$ python -m bench.validate_task tasks/log-incident-report
OK   oracle      exit=0  checks 6/6  (should pass)
OK   do-nothing  exit=0  checks 1/6  (should fail)
OK   naive-grep  exit=0  checks 4/6  (should fail)
```

## Run it

```bash
pip install -r requirements.txt
python -m pytest -q                                              # 6 tests
python -m bench.validate_task tasks/log-incident-report
python -m bench.run_agent tasks/log-incident-report --scripted   # offline: scripted agent + rule-based judge
```

With Claude (sign in with `ant auth login`, or set `ANTHROPIC_API_KEY`):

```bash
python -m bench.run_agent tasks/log-incident-report --docker     # Opus 5 agent in Docker, Opus 5.5 judge
```

Each run writes `runs/<task>-<time>.trajectory.jsonl` and `.score.json`.
Use `--docker` for real agent runs: the agent's commands are untrusted model output, and the
Docker sandbox gives every run a fresh container with networking off.

## Layout

```
tasks/<task>/instruction.md        what the agent sees
tasks/<task>/task.toml             metadata: difficulty, tags, timeout
tasks/<task>/environment/          Dockerfile and data copied into the sandbox
tasks/<task>/solution/solve.sh     reference solution (oracle)
tasks/<task>/tests/                hidden verifier (pytest)
rubrics/trajectory.yaml            what the judge grades
bench/                             sandbox, runner, verifier, judge, reward
```

## Adding a task

1. Write `instruction.md` so that a careful reader can't misunderstand it, and put any trap in plain sight.
2. Write the verifier tests against exact expected values, then the oracle.
3. Add a plausible shortcut to `bench/validate_task.py` and make sure it fails.
4. Run a few agent attempts and read the trajectories before trusting the scores.
