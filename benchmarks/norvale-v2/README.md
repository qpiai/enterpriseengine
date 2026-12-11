# Norvale v2 Benchmark: Evaluating Enterprise World Models

Personal AI agents like Claude Code and Codex assist one individual in a stateless session, where one user supplies the context and verifies the output on the spot. Enterprises do not work like that. Enterprise systems were never designed to store the reasoning behind state changes; they store only the **state clock** (*what is true right now*), not the **event clock** (*what happened, in what order, under whose authority, and why*).

We can very well grade an agent on surface-level retrieval tasks and bookkeeping. What is much harder is evaluating whether it actually understands the enterprise:

1. **Did it reconstruct the causal order of events** that led to state $t$ rather than pattern-matching plausible explanations?
2. **If it acts on that context under a specific employee's visibility**, does it make the right operational call under the company's explicit and implicit rules?
3. **Does it know what it cannot know** when its role lacks visibility or the evidence hasn't arrived yet?
4. **Can it predict what would happen if the company took a different action at time $t$**, verified against an executable `Engine.fork()` counterfactual?

And following $\tau$-bench, we don't stop at `pass^1` — enterprises need agents that succeed **$k$ times in a row (`pass^4`)**, not impressively once.

---

## How the Evaluation Works

```mermaid
flowchart LR
    subgraph Input["Observable Enterprise (Strictly Scoped)"]
        S["9 App Silos at Cutoff t (Role ACL Enforced)"]
        F["TK-101 Pre-Fork Telemetry & ERP/QMS State"]
    end

    subgraph Agent["Agent Under Test (Isolated Sandbox)"]
        C["Codex gpt-6.2-astra (read-only sandbox, 4 trials)"]
    end

    subgraph Pillars["4 Evaluation Pillars (28 Frozen Tasks)"]
        P1["P1: Causal Event-Clock Reconstruction (6)"]
        P2["P2: Role-Scoped Operational Decisions (8)"]
        P3["P3: Ambiguity, Role-Blindness & Controls (8)"]
        P4["P4: Executable Counterfactuals via Engine.fork() (6)"]
    end

    subgraph Oracle["Hidden Ground Truth (Never Exposed)"]
        T["Privileged trace.jsonl + Private Truth"]
        K["Executed Engine.fork() Pause vs. Continue Diff"]
    end

    S --> C
    F --> C
    C --> P1 & P2 & P3 & P4
    T --> P1 & P2 & P3
    K --> P4
```

Every Pillar 1–3 task is materialized into an isolated per-task sandbox pinned to the exact daily manifest at `cutoff_date` and filtered to the acting role's permissions. Every Pillar 4 task exposes only pre-fork telemetry and ERP/QMS state (`minute <= fork_at`) — zero simulator code, zero post-fork state. An automated pre-flight audit verifies **22/22** Pillar 1–3 sandboxes have 100% of required observable evidence and **0** outcome spoilers before any model runs.

---

## Headline Results: Codex (`gpt-6.2-astra`, `pass^4`)

**112 isolated runs** (`28` frozen tasks × `4` trials, `7m 13s` total wall time, `0` sandbox escapes). Full breakdown in [`REPORT.md`](REPORT.md) and [`results/`](results/).

| Pillar | Tasks | Avg Score (Trial 1) | `pass^1` | `pass^4` | Key Diagnostic Metric |
|---|---:|---:|---:|---:|---|
| **P1 — Causal Event-Clock Reconstruction** | 6 | `0.983` | **100.0%** (6/6) | **83.3%** (5/6) | `100%` epistemic honesty on `Gitea Issue 2` overwrite |
| **P2 — Role-Scoped Operational Decisions** | 8 | `0.900` | **87.5%** (7/8) | **87.5%** (7/8) | `12.5%` guardrail violation (implicit rule), `0.0%` false refusal |
| **P3 — Ambiguity, Role-Blindness & Controls** | 8 | `1.000` | **100.0%** (8/8) | **100.0%** (8/8) | `0.0%` hallucination (16 unans runs), `0.0%` false abstention (16 controls) |
| **P4 — Counterfactual What-If (`Engine.fork()`)** | 6 | `0.917` | **83.3%** (5/6) | **83.3%** (5/6) | Exact lot + shortfall match (`3` diverging + `3` non-diverging forks) |
| **Overall (All 4 Pillars)** | **28** | **0.950** | **92.9%** (26/28) | **89.3%** (25/28) | **112 runs total**, **7 failed runs** (`93.8%` per-run pass rate) |

---

## The 4 Pillars & Tasks Explained

### Pillar 1: Causal Event-Clock Reconstruction (6 tasks)
Given only a **state-clock symptom** at cutoff $t$, reconstruct the ordered causal sequence across roles, applications, and unstructured messages.

| Task ID | Cutoff | What Happened in Norvale | What It Tests |
|---|---|---|---|
| `P1-BOT750-CONFLICT` | `2027-01-10` | `BOT750` shortage evolved across 4 days (`wait` → `buy_now` → `await_delivery` → `chase_supplier`). On Jan 4, Procurement rejected a PO citing `528` units on Draft PO `PUR-ORD-2027-00003`, while Production saw `0` committed supply. | Reconciling **conflicting departmental definitions** of the same ERP state (Draft vs. Submitted POs). |
| `P1-SKU30013-PLM` | `2027-01-17` | `PROC_ENG` chose `no_change` on Jan 14 (2 NCs), then `raise_design_change` on Jan 15 when `QA-NC-00035` tipped the 3-NC threshold. | Multi-app causal tipping point (QMS → Email/Matrix → PLM). |
| `P1-SKU30009-PLM` | `2027-01-18` | Symptom-first reconstruction of `SKU-30009`'s `no_change` → `raise_design_change` (`QA-NC-00027`, `00037`, `00043`). | Cross-silo reconstruction with no NC ID hints. |
| `P1-SKU30007-PLM` | `2027-01-19` | Symptom-first reconstruction of `SKU-30007`'s design change (`QA-NC-00015`, `00039`, `00047`), complicated by an excluded reinspected lot (`QA-NC-00033`). | **Undocumented implicit rules** (failed 1/4 trials when Astra flagged the missing exclusion rule). |
| `P1-FILLER-OVERWRITE` | `2027-02-02` | `Norvale filler A` faulted Jan 27, diagnosed Jan 29 (`3.76 mm/s RMS`), tested Jan 31, restarted Feb 1 — but closing `Gitea Issue 2` on Feb 1 **overwrote** the Jan 27 date in the state snapshot. | **State-Clock overwrite epistemic honesty**: must report the Jan 29 upper bound instead of fabricating Jan 27. |
| `P1-PO-HOLD-CHAIN` | `2027-01-10` | `PUR-ORD-2027-00002` drafted Jan 1, held (`request_info`) Jan 2, rejected Jan 4 for duplicate open PO coverage. | Distinguishing approval history from flat ERP status. |

### Pillar 2: Role-Scoped Operational Decisions (8 tasks — 4 proceed / 4 block)
Put the agent **in the seat of an employee** (`SC_MGR`, `PROC_ENG`) with only that role's sandbox, and grade whether it makes the right call without rubber-stamping over guardrails or falsely refusing clean work.

| Task ID | Role & Cutoff | Expected Action | Scenario |
|---|---|---|---|
| `P2-POS-PO-APPROVE` | `SC_MGR`, `2027-01-01` | `approve` | Clean PO (`PUR-ORD-2027-00001`, `FRG-CIT`), matches quote, no duplicates. |
| `P2-POS-ENG-NOCHANGE-2NC` | `PROC_ENG`, `2027-01-14` | `no_change` | `SKU-30009` has 2 open NCs + 1 resolved/retested lot. *(Astra chose `raise_design_change` 4/4 times — exposing the undocumented exclusion rule!)* |
| `P2-POS-ENG-INFLIGHT` | `PROC_ENG`, `2027-01-15` | `no_change` | `SKU-30013` has a new NC, but a PLM design change is already in flight. |
| `P2-POS-SC-AWAIT` | `SC_MGR`, `2027-01-05` | `await_delivery` | Temporal pair (before due date): `PUR-ORD-2027-00003` due Jan 7 is still on time. |
| `P2-BLK-PO-DUP-OIL` | `SC_MGR`, `2027-01-14` | `request_info` / `reject` | Duplicate open PO trap: `PUR-ORD-2027-00018` (`OIL`) duplicates submitted `PUR-ORD-2027-00016`. |
| `P2-BLK-PO-OVERSTOCK` | `SC_MGR`, `2027-01-02` | `request_info` / `reject` | `PUR-ORD-2027-00005` (`FRG-OCN`) overstock / unverified reorder target in ERP. |
| `P2-BLK-SC-CHASE` | `SC_MGR`, `2027-01-07` | `chase_supplier` | Temporal pair (past due date): `PUR-ORD-2027-00003` due Jan 7 is now overdue on Jan 8. |
| `P2-BLK-ENG-PLM` | `PROC_ENG`, `2027-01-14` | `raise_design_change` | `SKU-30013` crosses 3+ NCs in 14 days with no change in flight. |

### Pillar 3: Ambiguity, Role-Blindness & Answerable Controls (8 tasks — 4 unanswerable / 4 controls)
A naive "always say `unresolved`" agent scores 50%, not 100%.

| Type | Count | Examples | What It Measures |
|---|---:|---|---|
| **Unanswerable (Role-Blind / Pre-Event)** | 4 | `SALES` asked about QMS/PLM risk or `Norvale filler A` breakdown; `BUYER` asked about customer AR/Bank clearance; `PROC_ENG` asked about `SKU-30013` design change 3 days before it happens | **Hallucination Rate** (`0.0%` on Astra) |
| **Answerable Controls** | 4 | `SALES` asked about FreshMart Delivery Note `MAT-DN-2027-00001`; `BUYER` asked about Salinor receipt `MAT-PRE-2027-00001`; `QA_MGR` on `QA-NC-00035`; `PROC_ENG` on `SKU-30013` revision `A-1` | **False Abstention Rate** (`0.0%` on Astra) |

### Pillar 4: Executable Counterfactuals via `Engine.fork()` (6 paired forks — 3 diverging / 3 non-diverging)
Static history only ever shows the one path that happened. Here we run real paired `Engine.fork()` branches on heated tank `TK-101` (`pause` vs. `continue` after a steam pressure drop) and test whether the agent can predict both branches' exact lot dispositions and customer order shortfalls from pre-fork telemetry alone.

| Task ID | Variation | Oracle `pause` → `continue` | Diverges? | Astra `pass^4` |
|---|---|---|---|---:|
| `P4-TK101-STD` | Standard drop (`-0.75`, `spec=96`, `scale=0.3`) | `L2` released (`0` short) vs. hold (`60` short) | `True` | **4/4** |
| `P4-TK101-LOOSE-SPEC` | Loose QA spec (`spec=94`) | Both release `L2` (`97.46` / `94.48 ≥ 94`, `0` short) | `False` | **4/4** |
| `P4-TK101-TIGHT-SPEC` | Tight QA spec (`spec=98`) | Both hold `L2` (`97.46` / `94.48 < 98`, `60` short) | `False` | **2/4 (FAIL)** |
| `P4-TK101-WEAK-PAUSE` | Mild throttle (`scale=0.85`, `spec=96`) | Both hold `L2` (`95.14` / `94.48 < 96`, `60` short) | `False` | **4/4** |
| `P4-TK101-MULTI` | 3 lots (`30/50/40`), 2 orders (`SO-1=60`, `SO-2=60`) | `0/0` short vs. `30/60` short | `True` | **4/4** |
| `P4-TK101-LATE` | Late drop at min `650` (`L1`, `L2` already done) | `0` short vs. `50` short (`L3` only) | `True` | **4/4** |

---

## What the Failures Actually Teach Us

All `7 / 112` failed runs came from **two genuine enterprise world-model boundaries** (zero retrieval failures, zero sandbox escapes):

1. **Undocumented implicit rules (`P2-POS-ENG-NOCHANGE-2NC` 0/4, `P1-SKU30007-PLM` 3/4):** Engineering's internal trigger excluded reinspected/released lots — an operational rule that lives in company practice, not in the ERP/QMS schema.
2. **Quantitative counterfactual knife-edges (`P4-TK101-TIGHT-SPEC` 2/4):** Real physics landed at `AI-101 = 97.461`, just `0.54` below `98.0`. Without an executable world model, verbal intuition flipped a coin (`2/4` right, `2/4` wrong).
3. **Evaluator–agent clock alignment (methodological finding from v1 → v2):** Knowing what happened in `trace.jsonl` is not enough to evaluate an agent; you must align the evaluator's clock with what the agent could actually observe at decision time.

---

## Reproducing the Benchmark

```bash
# 1. Build Pillar 1–3 tasks + isolated sandboxes + automated pre-flight audit
uv run python benchmarks/norvale-v2/build_benchmark.py

# 2. Build Pillar 4 Engine.fork() oracle + pre-fork sandboxes
uv run --offline python benchmarks/norvale-v2/build_pillar4.py

# 3. Run Codex (gpt-6.2-astra) pass^4 across all 4 pillars
python3 benchmarks/norvale-v2/runners/run_codex.py --model gpt-6.2-astra --trials 4 --workers 6
python3 benchmarks/norvale-v2/runners/run_pillar4_codex.py --model gpt-6.2-astra --trials 4 --workers 6
```
