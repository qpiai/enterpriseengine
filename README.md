<div align="center">

# EnterpriseEngine

**Simulate a whole company on real business software. Fork it. See what a different decision would have done.**

![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-3776ab)
![Engine 0.3.0](https://img.shields.io/badge/engine-0.3.0-76b900)
![Offline tests: no API keys](https://img.shields.io/badge/offline_tests-no_API_keys-76b900)

[Quickstart](#quickstart) · [How it works](#how-it-works) · [Build your own](#build-your-own) · [Docs](docs) · [Status](#status-and-limits)

<picture>
  <source media="(prefers-reduced-motion: reduce)" srcset="docs/assets/fork-still.png">
  <img src="docs/assets/fork.gif" alt="A tank makes goods for an order of 100. Its steam fails. The engine copies the moment into two worlds. Slowing the feed passes the purity test and fills the order. Keeping the same feed fails the test and leaves the order 60 units short." width="900">
</picture>

<sub>Temperatures, purity and lot results come from a real engine run with scripted operator actions. Each box is 10 units. <a href="#fork-a-decision">Run it yourself</a>.</sub>

</div>

Company data is scattered across ERP, quality, engineering, factory, mail and chat systems, and real company data is rarely available to build against. EnterpriseEngine runs a simulated company through real business software, so the records it leaves behind are native, linked across systems and tied to the events that caused them. Its first company is **Norvale**, a small manufacturer that sells, buys, makes, inspects, ships and bills.

It enables developers to:

- **Simulate:** move a whole company forward on one shared clock, with shifts, queues and physical equipment.
- **Decide:** open cases for employee roles, with code-computed facts, a closed list of actions and authority checks.
- **Record:** write each action to the native application and read it back.
- **Fork:** copy the engine's timeline and registered component state at an event, and compare different decisions from the same history.
- **Export:** collect records into a Delta lake with source identities and versions.

## Quickstart

You need Python 3.11+ and [uv](https://docs.astral.sh/uv/). This part needs no Docker, API keys or model calls.

1. Clone and install:

   ```bash
   git clone https://github.com/QpiAI/enterpriseengine.git && cd enterpriseengine
   uv sync --locked --all-packages
   ```

2. Run a two-case example on the clock:

   ```bash
   uv run python docs/examples/first_run.py --run runs/first
   ```

   ```text
   [{"case": "A", "start": 540, "finish": 550}, {"case": "B", "start": 550, "finish": 560}]
   ```

   Both cases need the same person. B waits for A to finish. Times are minutes after midnight, so 540 is 09:00.

### Fork a decision

This is the experiment in the animation above:

```bash
uv run python docs/examples/fork_tank.py
```

```text
alarm at minute 71, detected and forked at 75
{"action": "pause", "purity_L2": 97.461, "released": 100, "short": 0}
{"action": "continue", "purity_L2": 94.4775, "released": 40, "short": 60}
```

Both branches copy the same clock, queue and plant state. One operator slows the feed and the order of 100 is filled. The other changes nothing: lot L2 misses its 96% purity limit, and 60 units are short.

### Run Norvale

Print the plan without starting anything:

```bash
uv run norvale-simulate --run ../norvale-run --plan
```

To run Norvale on its real software, you need a Linux Docker host and locally built images. Follow [these steps](packages/environments/README.md#run-the-company), which use fixed decision rules and no model calls. Runs without `--offline` make **paid** model calls and have no built-in spending limit.

## How it works

<div align="center">

<picture>
  <source media="(prefers-reduced-motion: reduce)" srcset="docs/assets/loop-still.png">
  <img src="docs/assets/loop.gif" alt="One purchase in six steps: stock runs low, the buyer asks, code checks the facts, the manager decides, the order is written to ERPNext and read back, and the goods arrive." width="900">
</picture>

<sub>An illustration of the purchasing flow.</sub>

</div>

1. **The clock moves.** Shifts, queues and physical equipment advance on one timeline.
2. **A record opens a case**, such as a failed inspection or a stock shortage.
3. **Someone decides.** Code computes the facts. A rule handles routine work, and a role model handles judgment.
4. **Authority is checked.** Approval limits, cited evidence, stock and timing can all block an action.
5. **Real software changes.** The action is written through the application's own API, then read back.

### The whole company

<p align="center"><img src="docs/assets/company-map.png" alt="Three layers: people decide, real software keeps the records, and one clock moves everything. ERPNext holds sales, finance and purchasing, QMS holds quality, InvenTree holds designs, Odoo runs the factory and Gitea holds service tickets." width="900"></p>

The fork copies engine and registered component state. It does not clone running business applications.

Norvale answers six questions, each with its own system:

| Question | Software |
| --- | --- |
| What was ordered, bought, shipped and paid? | ERPNext |
| Is the lot good? | ERPNext Quality, on a separate QMS site |
| What is the current design? | InvenTree (PLM) |
| What happened on the factory floor? | Odoo (MES) |
| Which service work is open? | Gitea |
| Who told whom? | Mail and Matrix chat |

## Build your own

A company is a handler, its roles and its events. This is a complete program:

```python
from time import monotonic
from enterpriseengine import Engine

class QualityDesk:
    config = {}

    def handle(self, run, kind, payload):
        result = "in range" if 5.0 <= payload["ph"] <= 6.0 else "out of range"
        run.state.setdefault("inspections", {})[payload["lot"]] = [run.now, result]

company = Engine("runs/quality", QualityDesk(), seed=42, native=None, providers=None, monotonic=monotonic)
company.extend(
    "opening",
    roles={"analyst": {"shifts": [[540, 1020]], "staff": 1}},
    events=[{"id": "sample-A", "kind": "inspect", "at": 525, "duration": 10, "role": "analyst",
             "payload": {"lot": "A", "ph": 7.2}}],
)
company.run(until=600)
print(company.state["inspections"])  # {'A': [550, 'out of range']}
```

The sample arrives at 08:45, waits for the analyst's 09:00 shift, and finishes at 09:10.

## Zero-context demo suite

Start with [`demo/README.md`](demo/README.md) for a self-contained offline walkthrough (no Docker, live services, or paid API calls):

| Artifact | What it shows |
| --- | --- |
| [`demo/overview.html`](demo/overview.html) | 4-stage architecture, interactive A–L operating loop, and 3 design boundaries |
| [`demo/data-viewer.html`](demo/data-viewer.html) | Two-dataset read-only viewer: frozen 120-day baseline (ERPNext, Gitea, Email) + Days 1–13 preview of the 8-app Delta lake stack |
| [`demo/engine_ontology_and_apis.ipynb`](demo/engine_ontology_and_apis.ipynb) ([HTML](demo/engine_ontology_and_apis.html)) | All 12 registered component types, all 31 public `Engine` members, shift/obligation/observation demos, minute-by-minute counterfactual `Engine.fork()` with real-world implications, and Managed Services running on the same `Engine` |

## Repository layout

| Path | Contents |
| --- | --- |
| [`packages/engine`](packages/engine/README.md) | Clock, event queue, SQLite checkpoints and forking. Knows nothing about any company |
| [`packages/components`](packages/components/README.md) | Reusable parts, such as a heated tank and application clients |
| [`packages/environments`](packages/environments/README.md) | Norvale and Managed Services: roles, rules, software integrations and lake |
| [`demo`](demo/README.md) | Offline zero-context demo suite (overview, 2-dataset viewer, Engine ontology notebook) |
| [`contracts`](contracts/README.md) | Cross-package contract and offline E2E lifecycle tests ([`test_e2e_enterprise_lifecycle.py`](contracts/test_e2e_enterprise_lifecycle.py)) |
| [`docs`](docs/README.md) | [Architecture](docs/ARCHITECTURE.md), [roles and software](docs/roles-and-software.md), [behaviour](docs/BEHAVIOUR.md), [generating a run](docs/GENERATING.md) |
| [`scripts`](scripts/README.md) | Offline checks, figure generation, and run utilities |
| [`CONTRIBUTING.md`](CONTRIBUTING.md) | PR workflow, A–L change contract, and testing standards (avoiding AI test anti-patterns) |

## Tests

```bash
export NORVALE_OFFLINE=1
uv run python -m unittest discover -s packages/engine/tests
uv run python -m unittest discover -s contracts
uv run python -m unittest discover -s packages/environments/src/environments/norvale/integrations -t packages/environments/src
```

Tests that need the frozen dataset are skipped here. Known behaviour gaps are marked as expected failures.

## Status and limits

- Norvale has completed 14-day runs with fixed rules on earlier code; one verified run collected 2,826 records. This exact version has not had a full-stack run.
- The quality, finance, planner and process-engineer roles are off by default (`NORVALE_BEHAVIOUR_ROLES=1`) and have not yet run in a full simulation. [Open findings](https://github.com/debsagar/enterpriseengine/issues/122) must be fixed before model-driven runs.
- The bootstrap uses fixed development passwords. Never expose the stack to the internet.

## Development

This is a minimal snapshot of [`debsagar/enterpriseengine`](https://github.com/debsagar/enterpriseengine) synced with `dev` commit `6a2f01e` (PR #123) plus the zero-context demo suite, `CONTRIBUTING.md`, directory READMEs, and offline E2E lifecycle tests (PR #125). Development happens there; see [`CONTRIBUTING.md`](CONTRIBUTING.md) before opening changes.
