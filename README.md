# EnterpriseEngine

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

3. Print the Norvale plan without starting anything:

   ```bash
   uv run norvale-simulate --run runs/norvale --plan
   ```

To run Norvale on its real software, you need a Linux Docker host and locally built images. Follow [Generating a run](docs/GENERATING.md), then add `--offline` to use fixed decision rules with no model calls. Runs without `--offline` make **paid** model calls and have no built-in spending limit.

## How it works

```mermaid
flowchart LR
    C[Shared clock] --> T[Record opens a case]
    T --> F[Facts and flags computed by code]
    F --> D{Router}
    D -->|policy or routine| R[Rules]
    D -->|judgment| M[Role model]
    R --> A[Authority checks]
    M --> A
    A --> W[Native write and readback]
    W --> L[(Records and lake)]
    W --> C
```

Norvale answers six questions, each with its own system:

| Question | Software |
| --- | --- |
| What was ordered, bought, shipped and paid? | ERPNext |
| Is the lot good? | ERPNext Quality, on a separate QMS site |
| What is the current design? | InvenTree (PLM) |
| What happened on the factory floor? | Odoo (MES) |
| Which service work is open? | Gitea |
| Who told whom? | Mail and Matrix chat |

## Repository layout

| Path | Contents |
| --- | --- |
| `packages/engine` | Clock, event queue, SQLite checkpoints and forking. Knows nothing about any company |
| `packages/components` | Reusable parts, such as a heated tank and application clients |
| `packages/environments` | Norvale: roles, rules, software integrations and lake |
| `contracts` | Offline tests |
| `docs` | [Architecture](docs/ARCHITECTURE.md), [roles and software](docs/roles-and-software.md), [behaviour](docs/BEHAVIOUR.md), [generating a run](docs/GENERATING.md) |

## Tests

```bash
export NORVALE_OFFLINE=1
uv run python -m unittest discover -s packages/engine/tests
uv run python -m unittest discover -s contracts
uv run python -m unittest discover -s packages/environments/src/environments/norvale/integrations -t packages/environments/src
```

Tests that need the frozen dataset are skipped here. Known behaviour gaps are marked as expected failures.

## Status and limits

- Norvale has completed 14-day runs with fixed rules on earlier code. This exact version has not had a full-stack run.
- The quality, finance, planner and process-engineer roles are off by default (`NORVALE_BEHAVIOUR_ROLES=1`) and have not yet run in a full simulation. [Open findings](https://github.com/debsagar/enterpriseengine/issues/122) must be fixed before model-driven runs.
- The bootstrap uses fixed development passwords. Never expose the stack to the internet.

## Development

This is a minimal snapshot of [`debsagar/enterpriseengine`](https://github.com/debsagar/enterpriseengine) at `dev` commit `eeb2ed8`, without the dataset, notebooks and maintainer tooling. Development happens there; send changes and issues to that repository.
