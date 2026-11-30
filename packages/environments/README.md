<div align="center">

# Environments

**Norvale: a small manufacturer that runs on real business software.**

![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-3776ab)
![environments 0.1.0](https://img.shields.io/badge/environments-0.1.0-76b900)
![Offline tests: no API keys](https://img.shields.io/badge/offline_tests-no_API_keys-76b900)

[Quickstart](#quickstart) · [How it works](#how-it-works) · [Status](#status) · [Main README](../../README.md)

<picture>
  <source media="(prefers-reduced-motion: reduce)" srcset="../../docs/assets/order-still.png">
  <img src="../../docs/assets/order.gif" alt="One customer order moves through six steps: Sales takes it in ERPNext, the planner uses an approved design published from InvenTree to ERPNext, the factory makes the batch in Odoo, Quality tests it in QMS, the warehouse ships it only after it passes, and Finance records the payment in ERPNext." width="900">
</picture>

<sub>An illustration of one order when everything goes well. QMS is the quality system.</sub>

</div>

Norvale sells, buys, makes, tests, ships and gets paid. Its records live in real applications, and its roles act under rules and permissions. This package holds the company: its people, what they may do, and the connections to its software.

It enables developers to:

- **Run:** start Norvale on its real applications and move it through its days.
- **Decide:** choose fixed rules or a model for each judgment, from a closed list of actions.
- **Check:** block actions that lack authority, stock or quality release.
- **Collect:** gather records from each system into one Delta lake (a folder of versioned tables), with their source IDs and versions.

## Quickstart

You need Python 3.11+ and [uv](https://docs.astral.sh/uv/). No Docker, API keys or model calls.

```bash
git clone https://github.com/qpiai/enterpriseengine.git && cd enterpriseengine
uv sync --locked --all-packages
```

### See the plan

This checks the inputs and prints the setup. It starts nothing:

```bash
uv run norvale-simulate --run ../norvale-run --plan
```

```text
{
  "scenario": {
    "version": 1,
    "seed": 42,
    "days": 90,
    ...
  "mode": "live",
  ...
```

The plan shows the seed, the number of days and the first customer orders. `"mode": "live"` means that a real run with these options would make **paid** model calls.

### Run the company

You need a Linux Docker host with enough memory for several business applications.

1. Build the images and fetch the clock library with [this one section](../../docs/GENERATING.md#prepare-images-and-the-shared-clock). Skip the rest of that guide: it makes **paid** model calls.

2. Point at the clock library:

   ```bash
   export NORVALE_CLOCK_LIB="$PWD/env-cache/lib"
   ```

3. Make a 14-day version of the scenario. The default is 90 days, and only 14-day runs have completed:

   ```bash
   sed 's/"days": 90/"days": 14/' packages/environments/src/environments/norvale/scenarios/norvale-q1.json > ../norvale-14.json
   ```

4. Run it with fixed rules and no model calls:

   ```bash
   uv run norvale-simulate --scenario ../norvale-14.json --run ../norvale-run --offline
   ```

Without `--offline`, the run makes **paid** calls with no built-in spending limit. These steps come from the code; this exact version has not had a full run.

## How it works

1. **A record needs attention.** Stock is low, a batch failed or an invoice arrived.
2. **Code gathers the facts** from the applications and the run's own state. Some reads use the role's own account; others do not yet.
3. **Someone chooses.** A rule handles routine work, and a model can handle judgment.
4. **The rules check the choice.** Limits, evidence, stock and release can stop it.
5. **The application records it.** The result is read back before the company moves on.

### Which software answers what

| Question | Software | Guide |
| --- | --- | --- |
| 🧾 What was ordered, bought, shipped and paid? (ERP: business records) | ERPNext | [Company run](src/environments/norvale/integrations/company_run/README.md) |
| 🧪 Is the batch, or lot, good? (QMS: quality) | ERPNext Quality, on its own site | [QMS](src/environments/norvale/integrations/qms/README.md) |
| 📐 What is the approved design? (PLM: product design) | InvenTree | [PLM](src/environments/norvale/integrations/plm/README.md) |
| 👷 What happened on the factory floor? (MES: production) | Odoo | [MES](src/environments/norvale/integrations/mes/README.md) |
| 🔁 How does a design reach ERPNext and Odoo? | A bridge | [Revisions](src/environments/norvale/integrations/revisions/README.md) |
| 🩹 What happens after a bad shipment? | ERPNext and QMS | [Quality feedback](src/environments/norvale/integrations/quality_feedback/README.md) |
| 💬 Who told whom? | Mail and Matrix chat | [Roles and software](../../docs/roles-and-software.md) |
| 🗂️ Where does the history go? | Delta tables | [Lake](src/environments/norvale/integrations/lake/README.md) |

### Find your way around

| Folder | Contents |
| --- | --- |
| `src/environments/norvale/simulate.py` | The command that runs the company |
| `src/environments/norvale/native` | Roles, rules and daily work |
| `src/environments/norvale/integrations` | One folder per connection |
| `src/environments/norvale/agents` | Messages, and the inbox for asking an expert |
| `src/environments/norvale/environment` | Containers, accounts and the shared clock |
| `src/environments/norvale/scenarios` | The company's starting point |
| `src/environments/consumers` | Consumers: work handlers for the engine, such as the tank |

## How the packages fit

| Package | Think of it as | What it does |
| --- | --- | --- |
| [engine](../engine/README.md) | The clock | Moves time, saves every step, copies a run |
| [components](../components/README.md) | The parts | Tanks, stock, demand and application clients |
| **environments** (this one) | The company | Norvale: its people, rules and real software |

`components` builds on `engine`. `environments` builds on both.

## Reference

- [Roles and software](../../docs/roles-and-software.md)
- [Behaviour standard](../../docs/BEHAVIOUR.md)
- [Changelog](CHANGELOG.md)

```bash
NORVALE_OFFLINE=1 uv run python -m unittest discover -s packages/environments/src/environments/norvale/integrations -t packages/environments/src
```

## Status

- Norvale has completed 14-day runs with fixed rules on earlier code. This exact version has not had a full-stack run.
- The quality, finance, planner and process-engineer roles are off by default (`NORVALE_BEHAVIOUR_ROLES=1`) and have not yet run in a full simulation. [Open findings](https://github.com/debsagar/enterpriseengine/issues/122) must be fixed before model-driven runs.
- The stack uses fixed development passwords. Never expose it to the internet.
