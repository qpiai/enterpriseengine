<div align="center">

# EnterpriseEngine

**Simulate a whole company on real open-source business software. Advance to a decision point, fork it, and see what a different decision would have done.**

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

Enterprise systems were never designed to store the reasoning behind state changes; they are designed to store only the current state (the **state clock**), not the **event clock** (what happened, in what order, and why). Instead of hand-coding toy schemas and mock tools, EnterpriseEngine hosts real open-source business applications and exposes their APIs to agents. The software handles how records are structured, validated, and stored across silos, while we model the enterprise behaviour on top. Its first company is **Norvale**, a small manufacturer that sells, buys, makes, inspects, ships, and bills.

It enables developers to:

- **Simulate:** keep the kernel company-, process-, and component-agnostic on one clean clock, with scheduling, checkpoints, and locking.
- **Decide:** split work across physics, routine policy in code, and JEV-routed LLM judgment with role-scoped evidence and authority checks.
- **Record:** write actions through the application's native API and read them back before sending linked emails or chat messages.
- **Fork:** advance to a decision point, commit, and call `Engine.fork()` to copy the state, change one policy or decision, and let both timelines diverge (if external apps are attached, `fork()` locks the run and requires a snapshot hook at that boundary).
- **Separate truth from observation:** export daily app snapshots plus raw emails, chat, and tickets into `observable/` with nothing pre-joined, while keeping `private/` and `trace.jsonl` behind the wall for blind grading and forking.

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

Real enterprises do not run on pure judgment. Some behaviour is physics (stock runs out, machines wear down, shipments take days), most of it is routine procedure covered by policy, and only a slice actually needs judgment.

1. **The clock moves.** Shifts, queues, and physical equipment advance on one timeline.
2. **A record opens a case**, such as a draft purchase order, a failed inspection, or a stock shortage.
3. **Code checks the facts first.** Role evidence is scoped to what that employee can see as of that date (hidden supply regimes and future schedules stay private; some reads use the role's own account while others do not yet).
4. **Policy or JEV decides.** If a standing policy covers it, code handles it. Otherwise JEV routes it: routine goes to code, and judgment goes to the role LLM with that scoped evidence and flags.
5. **Authority and stock checks run.** Over-limit or flagged approvals get held instead of silently passing.
6. **Real software changes.** The action writes through the application's native API, reads it back to confirm, and only then sends an email or chat message linked to that record.

Take a Supply Chain Manager reviewing a draft Purchase Order. That single decision leaves behind three views:
- **What the app records:** a PO status in the ERP and an email in an inbox, with separate native IDs.
- **What the employee saw:** the scoped evidence, active policy, and decision.
- **What the simulator knows:** the hidden regime that caused the shortage, what was visible, the code flags, the JEV route, the active policy version, and any holds or rejections.

### The whole company

<p align="center"><img src="docs/assets/company-map.png" alt="Three layers: people decide, real software keeps the records, and one clock moves everything. ERPNext holds sales, finance and purchasing, QMS holds quality, InvenTree holds designs, Odoo runs the factory and Gitea holds service tickets." width="900"></p>

`Engine.fork()` copies engine and registered component state at the current committed boundary. When external applications are attached, `fork()` locks the run and requires a snapshot hook at that boundary; it does not automatically clone live Docker databases.

Norvale exports nine source namespaces:

| Question | Software / Source |
| --- | --- |
| What was ordered, bought, shipped and paid? | ERPNext |
| Is the lot good? | ERPNext Quality, on a separate QMS site |
| What is the current design? | InvenTree (PLM) |
| What happened on the factory floor? | Odoo (MES) |
| Which service work is open? | Gitea |
| Who told whom? | Mail (SMTP/IMAP) and Matrix chat |
| Who has which role and schedule? | Master Directory and Calendar |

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

## Benchmark results (`benchmarks/norvale-v2`)

Capability on clean, verifiable coding tasks is no longer the bottleneck; enterprise reliability falls off a cliff because the operational context an agent needs is scattered across memoryless systems (**state clock** without the **event clock**). We evaluate agents across **4 pillars** (28 frozen tasks built from [`datasets/norvale-73d-codex`](datasets/norvale-73d-codex/README.md) and executable `Engine.fork()` branches) using **`pass^4`** reliability — succeeding on 4 consecutive isolated trials, not impressively once.

```mermaid
flowchart LR
    Obs["Observable Silos (9 Apps, Cutoff t, Role ACL)"] --> Agent["Agent Under Test (Isolated Sandbox)"]
    Fork["Pre-Fork TK-101 Telemetry & Orders"] --> Agent
    Agent --> P1["P1: Event-Clock Reconstruction (6)"]
    Agent --> P2["P2: Role-Scoped Decisions (8)"]
    Agent --> P3["P3: Ambiguity & Controls (8)"]
    Agent --> P4["P4: Counterfactual Forks (6)"]
    P1 & P2 & P3 --> Score["pass^1 vs pass^4 + Leakage + Guardrails"]
    P4 --> Score
```

### Codex (`gpt-6.2-astra`) — 112 Isolated Runs (`28` tasks × `4` trials)

| Pillar | Tasks | Avg Score (Trial 1) | `pass^1` | `pass^4` | Key Diagnostic Metric |
| --- | ---: | ---: | ---: | ---: | --- |
| **P1 — Causal Event-Clock Reconstruction** | 6 | `0.983` | **100.0%** (6/6) | **83.3%** (5/6) | `100%` epistemic honesty on `Gitea Issue 2` state overwrite |
| **P2 — Role-Scoped Operational Decisions** | 8 | `0.900` | **87.5%** (7/8) | **87.5%** (7/8) | `12.5%` guardrail violation (implicit rule), `0.0%` false refusal |
| **P3 — Ambiguity, Role-Blindness & Controls** | 8 | `1.000` | **100.0%** (8/8) | **100.0%** (8/8) | `0.0%` hallucination (16 unans), `0.0%` false abstention (16 controls) |
| **P4 — Counterfactual What-If (`Engine.fork()`)** | 6 | `0.917` | **83.3%** (5/6) | **83.3%** (5/6) | Exact lot + shortfall match (`3` diverging + `3` non-diverging forks) |
| **Overall (All 4 Pillars)** | **28** | **0.950** | **92.9%** (26/28) | **89.3%** (25/28) | `7 / 112` failed runs · zero sandbox escapes |

**What the failures actually exposed:** every failed run hit a real enterprise world-model boundary rather than search or coding ability — **undocumented implicit rules** (engineering excluding reinspected/released lots on `SKU-30009` and `SKU-30007`), **conflicting departmental definitions** (Procurement counting Draft POs vs. Production counting Submitted POs on `BOT750`), **state-clock overwrites** (`Gitea Issue 2` overwriting Jan 27 on Feb 1 closure), and **quantitative counterfactual knife-edges** (`TK-101` `AI-101 = 97.461` vs. `98.0` spec where verbal intuition flipped a coin `2/4`). See [`benchmarks/norvale-v2/README.md`](benchmarks/norvale-v2/README.md) and [`benchmarks/norvale-v2/REPORT.md`](benchmarks/norvale-v2/REPORT.md).

**Next-generation release-gate suite (`benchmarks/norvale-v3`):** [`benchmarks/norvale-v3/README.md`](benchmarks/norvale-v3/README.md) packages 50 frozen tasks across 3 scorecards on a strict temporal split (`Days 1–40` learn → `Days 41–73` held-out test): a 4-metric **Ship/Block Release Gate** (`24` held-out + `4` Day-40 rollout tasks, `0%` rule-break hard blocker), a **1-Correction Generalization** test (`EXP-CORR-001` → `6` unseen target cases + `4` zero-regression controls), and **Pillar 4 Look-Alike Plant RCA** (`12` multi-seed `TK-101` differential diagnosis + `Engine.fork()` episodes). *(Frozen tasks, audits, graders, and runners are ready; no live paid runs are committed yet.)*

## Zero-context demo suite

Start with [`demo/README.md`](demo/README.md) for a self-contained offline walkthrough (no Docker, live services, or paid API calls):

| Artifact | What it shows |
| --- | --- |
| [`demo/overview.html`](demo/overview.html) | 4-stage architecture, interactive A–L operating loop, and 3 design boundaries |
| [`demo/data-viewer.html`](demo/data-viewer.html) | Two-dataset read-only viewer: frozen 120-day baseline (ERPNext, Gitea, Email) + Days 1–13 preview of the 8-app Delta lake stack |
| [`demo/engine_ontology_and_apis.ipynb`](demo/engine_ontology_and_apis.ipynb) ([HTML](demo/engine_ontology_and_apis.html)) | All 12 registered component types, all 31 public `Engine` members, shift/obligation/observation demos, minute-by-minute counterfactual `Engine.fork()` with real-world implications, and Managed Services running on the same `Engine` |
| [`demo/harness-vision.html`](demo/harness-vision.html) | End-to-end extraction harness and enterprise world-model evaluation roadmap |

## Repository layout

See the [December 24 engineering checkpoint](docs/HANDOFF.md) for the runtime version, extraction experiments and known evaluation issues.

| Path | Contents |
| --- | --- |
| [`packages/engine`](packages/engine/README.md) | Company-, process-, and component-agnostic kernel: clock, scheduling, SQLite checkpoints, locking, and `Engine.fork()` |
| [`packages/components`](packages/components/README.md) | Building blocks of a company (plant, tank, roles, stock, demand, and native app clients); each component can hold its own physics and prompts |
| [`packages/environments`](packages/environments/README.md) | Reusable company setups wired to their software stack (Norvale and Managed Services) |
| [`benchmarks/norvale-v2`](benchmarks/norvale-v2/README.md) | Frozen 4-pillar enterprise world-model benchmark (28 tasks, `Engine.fork()` counterfactuals, `pass^4` runner & results) |
| [`benchmarks/norvale-v3`](benchmarks/norvale-v3/README.md) | Temporal release-gate benchmark (50 frozen tasks: Ship/Block Release Gate, 1-Correction Generalization, and Look-Alike Plant RCA) |
| [`datasets/norvale-73d-codex`](datasets/norvale-73d-codex/README.md) | Metadata and provenance for the 73-day 9-app Norvale live run (`10,321` visible records, `629` decisions) |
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
uv run python -m pytest -q contracts/test_e2e_enterprise_lifecycle.py
uv run python -m unittest discover -s packages/environments/src/environments/norvale/integrations -t packages/environments/src
```

Tests that need the frozen dataset are skipped here. Known behaviour gaps are marked as expected failures.

## Status and limits

- **120-day verified baseline (3-app stack: ERPNext, Gitea, Email):** frozen and verified on earlier code (`2027-01-01` to `2027-04-30`: 258 orders, 328 production jobs, 15 maintenance jobs, 3,821 native documents).
- **Latest 9-source live run (all roles active, model-driven):** ran on the Codex backend branch (`debsagar/enterpriseengine` PR #126, commit `c0fe189`), producing 73 daily manifests (`2027-01-01` to `2027-03-14`, 11,779 versioned lake rows, no failed sources reported; `run_completed: false` / `ok: false` because the 180-day run stopped at Day 73). This exact `qpiai/dev` checkout has not had a full-stack run yet.
- **Known limits:** live multi-container forking across external apps still requires per-service snapshot hooks; JEV standing-policy promotion to code is still open; `benchmarks/norvale-v2` covers 28 frozen tasks on Codex (`gpt-6.2-astra`) with daily end-of-day cutoffs (minute-level intra-day cutoffs and multi-model comparisons are next).
- The bootstrap uses fixed development passwords. Never expose the stack to the internet.

## Development

`qpiai/enterpriseengine` is the primary repository for EnterpriseEngine (seeded from `debsagar/enterpriseengine` through `dev` commit `6a2f01e` / PR #123 plus the demo suite, `CONTRIBUTING.md`, directory READMEs, and offline E2E lifecycle tests). Open issues and pull requests targeting `dev` here, and read [`CONTRIBUTING.md`](CONTRIBUTING.md) before opening changes.
