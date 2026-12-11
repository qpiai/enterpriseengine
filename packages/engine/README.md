<div align="center">

# Engine

**The company clock. Stop it, resume it, or copy it.**

![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-3776ab)
![engine 0.3.0](https://img.shields.io/badge/engine-0.3.0-76b900)
![Offline tests: no API keys](https://img.shields.io/badge/offline_tests-no_API_keys-76b900)

[Quickstart](#quickstart) · [How it works](#how-it-works) · [Reference](#reference) · [Main README](../../README.md)

<picture>
  <source media="(prefers-reduced-motion: reduce)" srcset="../../docs/assets/engine-still.png">
  <img src="../../docs/assets/engine.gif" alt="Two jobs arrive for one analyst. A goes first while B waits. The power is cut, and after a restart B finishes without A being redone. The day is copied, and job C is added only to the copy." width="900">
</picture>

<sub>The job times match the example below. There, the power cut is an error raised as B finishes.</sub>

</div>

The kernel is company-, process-, and component-agnostic. Because the `engine` only cares about time, all it needs is a clean clock throughout the process, along with scheduling, checkpoints, locking, and `Engine.fork()`. You bring the company and its behaviour; the engine runs the clock.

It enables developers to:

- **Schedule:** give work to roles with shifts, staff counts and queues.
- **Resume:** reopen a stopped run from its last committed event, with finished work kept.
- **Fork:** advance to a decision point, commit, and call `Engine.fork()` to copy the state, change one policy or decision, and let both timelines diverge.
- **Write:** send records to outside software, look them up after a crash, and read them back.
- **Inspect:** list the history, decisions and writes behind a run.

## Quickstart

You need Python 3.11+ and [uv](https://docs.astral.sh/uv/). No Docker, API keys or model calls.

```bash
git clone https://github.com/qpiai/enterpriseengine.git && cd enterpriseengine
uv sync --locked --all-packages
```

Save this as `desk.py` and run `uv run python desk.py`. It is the story in the animation:

```python
from time import monotonic
from enterpriseengine import Engine


class Desk:
    config = {}  # settings for your company; none here

    def __init__(self, power=True):
        self.power = power

    def handle(self, run, kind, payload):
        if payload["job"] == "B" and not self.power:
            raise RuntimeError("power cut")
        run.state.setdefault("done", []).append([payload["job"], run.event_started_at, run.now])


def open_run(path, power=True):
    # No outside software (native) or models (providers) in this example.
    return Engine(path, Desk(power), seed=1, native=None, providers=None, monotonic=monotonic)


run = open_run("runs/desk", power=False)
run.extend(
    "opening",
    roles={"analyst": {"shifts": [[540, 1020]], "staff": 1}},
    events=[
        {"id": job, "kind": "review", "at": 525, "duration": 10, "role": "analyst", "payload": {"job": job}}
        for job in "AB"
    ],
)
try:
    run.run(until=600)
except RuntimeError as error:
    print(error, run.state["done"])

run = open_run("runs/desk")  # same folder, power back
run.run(until=600, advance=True)  # move the clock to 10:00 even if nothing is left to do
print("resumed", run.state["done"])

copy = open_run(run.fork("runs/desk-copy"))
copy.schedule("C", "review", 600, payload={"job": "C"}, duration=10, role="analyst")
copy.run(until=700)
print("copy", copy.state["done"])
print("original", run.state["done"])
```

```text
power cut [['A', 540, 550]]
resumed [['A', 540, 550], ['B', 550, 560]]
copy [['A', 540, 550], ['B', 550, 560], ['C', 600, 610]]
original [['A', 540, 550], ['B', 550, 560]]
```

Times are minutes after midnight, so 540 is 09:00. Each row is the job, its start and its finish. Delete `runs/desk` and `runs/desk-copy` before running it again.

## How it works

1. **An event waits for its minute.** Earlier minutes go first, then lower priority numbers.
2. **A person must be free.** Work with a role waits for the shift and a free person.
3. **Your handler runs when the work finishes.** It changes state, schedules more work or writes to outside software.
4. **The step is saved at once.** Ordinary state, new events and history commit together in SQLite, a database in one file.
5. **A failed step runs again.** Its ordinary changes are dropped and the event stays pending. Two things can survive: component progress you saved on purpose, and the log of writes to outside software. Each write has a retry ID, so a repeat can find the first one.

| You want to | Call |
| --- | --- |
| Add roles and work | `run.extend(id, roles=..., events=...)` |
| Add one event | `run.schedule(id, kind, at, payload=...)` |
| Move time forward | `run.run(until=minute)` |
| Copy the run | `run.fork(new_directory)` |
| Write to outside software | `run.write(system, kind, fields)` |
| Give someone a duty with a deadline | `run.open_obligation(key, owner=..., due=..., evidence=...)` |
| See what happened | `run.history()` |

For runs that write to outside software, `python -m engine --run <run> --viewer <new file>.html` makes a private page of those records. The example above writes none, so use `print(run.history())` there.

`from enterpriseengine import Engine` and `from engine import Engine` give you the same class.

## How the packages fit

| Package | Think of it as | What it does |
| --- | --- | --- |
| **engine** (this one) | The clock | Moves time, saves every step, copies a run |
| [components](../components/README.md) | The parts | Tanks, stock, demand and application clients |
| [environments](../environments/README.md) | The company | Norvale: its people, rules and real software |

`components` builds on `engine`. `environments` builds on both.

## Reference

- [Full engine reference](src/engine/README.md): shifts, forks, obligations, recovery and storage
- [Architecture](../../docs/ARCHITECTURE.md)
- [Changelog](CHANGELOG.md)

```bash
uv run python -m unittest discover -s packages/engine/tests
```

## Limits

- `Engine.fork()` copies engine and registered component state at the current committed boundary (it rejects calls inside an active event handler). If external apps are attached, `fork()` locks the run and requires a snapshot hook at that boundary.
- The library supports Python 3.10+; this workspace setup needs 3.11+. It runs on POSIX systems.
