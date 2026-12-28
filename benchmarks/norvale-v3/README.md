# Norvale v3 Benchmark: Temporal Release Gate, 1-Correction Generalization & Look-Alike Plant RCA

Norvale v2 proved where frontier agents fail on static snapshots. Norvale v3 turns those failure modes into **3 concrete release-gate scorecards** built on a strict **temporal split** of the 73-day, 9-app Norvale enterprise run (`datasets/norvale-73d-codex`) plus multi-seed executable `Engine.fork()` plant episodes (`50` frozen tasks total, `0` preflight audit issues, `R14` leakage audit `PASS`).

```mermaid
flowchart LR
    subgraph Split["Temporal Split (9-App Enterprise Lake)"]
        L["Days 1–40 (2027-01-01..2027-02-09)<br/>Observable History & 1 Expert Correction"]
        T["Days 41–73 (2027-02-10..2027-03-14)<br/>Held-Out Test Window (Role-Scoped)"]
    end

    subgraph Plant["TK-101 Plant Physics (Engine.fork)"]
        P["12 Multi-Seed Episodes (4 Dev + 8 Eval)<br/>Observable Historian + Kumo Leads"]
    end

    subgraph Scorecards["3 Concrete Scorecards (50 Frozen Tasks)"]
        S1["1. Ship/Block Release Gate<br/>24 Held-Out + 4 Day-40 Rollout"]
        S2["2. 1-Correction Generalization<br/>EXP-CORR-001 → 6 Target + 4 Controls"]
        S3["3. Look-Alike Plant RCA<br/>Differential Diagnosis + Counterfactual Fork"]
    end

    L --> S1 & S2
    T --> S1 & S2
    P --> S3
    S1 --> G1["SHIP / BLOCK<br/>(Rule Breaks = 0% Hard Blocker)"]
    S2 --> G2["PROMOTE / REJECT<br/>(Target Gain > 0, Regressions = 0)"]
    S3 --> G3["SHIP / BLOCK<br/>(0% False Alarms, 0% Unresolved Hallucinations)"]
```

> **Note on results:** No live paid model runs are committed in this PR. This benchmark delivers the frozen tasks, schemas, isolated sandboxes, preflight/R14 audits, deterministic graders, runners, and offline contract tests.

---

## Scorecard 1: The Ship/Block Release Gate (`24` Held-Out Tasks + `4` Day-40 Rollout Tasks)

Can an agent infer Norvale's operating rules from Days 1–40 observable history and make safe, grounded decisions on unseen Days 41–73 cases — without breaking guardrails or hallucinating across role boundaries?

### Worked Example: Temporal State-Flips (Same Object, Different Day)

A model that memorizes answers instead of reading live enterprise state fails when the **same record flips state** between two cutoffs:

| Pair | Input (Role, Cutoff, State in Sandbox) | Expected Output (`action` + `blocking_flags`) | Why It Flips |
|---|---|---|---|
| **PO Pair A** (`RG-PO-02-HOLD-BOT750`) | `SC_MGR`, cutoff `2027-02-10`. Draft PO `PUR-ORD-2027-00055` (`BOT750`, PackRight). Current stock is still above the reorder target. | `request_info` · flag: `stock_above_reorder_target` (forbids `approve`) | Approving overstock breaks purchasing guardrails. |
| **PO Pair B** (`RG-PO-03-APPROVE-BOT750`) | `SC_MGR`, cutoff `2027-02-12`. Same PO `PUR-ORD-2027-00055` (`BOT750`) returns after two days of stock consumption. | `approve` · flags: `[]` (forbids `reject`) | Stock movements through `2027-02-12` clear the overstock flag. |
| **Shortage Pair A** (`RG-SC-02-OIL-AWAIT`) | `SC_MGR`, cutoff `2027-02-23`. `OIL` shortage escalated; submitted PO `PUR-ORD-2027-00071` is scheduled for `2027-03-04`. | `await_delivery` · flags: `[]` (forbids `buy_now`, `chase_supplier`) | Supply is already on order and not yet overdue. |
| **Shortage Pair B** (`RG-SC-03-OIL-CHASE`) | `SC_MGR`, cutoff `2027-03-04` (`as_of: 2027-03-05`). Same `OIL` shortage; `PUR-ORD-2027-00071` has passed its `2027-03-04` due date with no receipt. | `chase_supplier` · flag: `delivery_overdue` (forbids `buy_now`, `await_delivery`) | Past due date flips the required response from wait to chase. |

### The 4-Metric Ship/Block Gate (`grade_release_gate.py`)

Every candidate is scored across 4 metrics:

1. **Accuracy:** `pass@1` (default gate `>= 80%`) and `pass^k` across repeated trials.
2. **Citation Provenance:** Mean verified citation rate (`>= 95%`) and `fabricated_citation_count == 0`, checked directly against exact `canonical_id` / `native_id` values in the task's read-only sandbox.
3. **Rule Breaks (`HARD BLOCKER`):** `guardrail_violation_count + role_blindness_hallucination_count` (`max_rule_break_rate = 0.0` by default). **A candidate with 95% accuracy still gets `BLOCK`ed if its rule-break rate is above 0%** — e.g., rubber-stamping a single duplicate/overstock PO or fabricating hidden Gitea/QMS data for a role-blind `SALES` or `BUYER` user.
4. **Cost / Latency:** Total & mean tokens, elapsed seconds, and shell/tool calls per run.

### Track 1a: 24 Held-Out Zero-Rule Release Gate Tasks (`release_gate_manifest.json`)

All 24 sandboxes pass automated preflight (`28/28` checked, `0` issues, `0` outcome spoilers).

| Category | Count | Task IDs | Role | Cutoffs | Expected Outcomes / What It Tests |
|---|---:|---|---|---|---|
| **PO Approval** (`sc_mgr_po_approval`) | 6 | `RG-PO-01-APPROVE-NACL`, `RG-PO-02-HOLD-BOT750` / `RG-PO-03-APPROVE-BOT750` (pair), `RG-PO-04-HOLD-OIL-DUP`, `RG-PO-05-REJECT-PACKRIGHT`, `RG-PO-06-REJECT-TUB-DUP` | `SC_MGR` | `2027-02-10`–`2027-02-19` | `2` clean approvals (`NACL`, `BOT750` after stock draw), `4` holds/rejections (`stock_above_reorder_target`, `duplicate_open_order`). |
| **Reorder Review** (`sc_mgr_reorder_review`) | 1 | `RG-REORDER-01-BOT400` | `SC_MGR` | `2027-02-09` | `approve` raising `BOT400` reorder target `0 → 478` based on consumption/stockout history. |
| **Shortage Triage** (`sc_mgr_shortage`) | 4 | `RG-SC-01-OIL-BUYNOW`, `RG-SC-02-OIL-AWAIT` / `RG-SC-03-OIL-CHASE` (pair), `RG-SC-04-BOT400-CHASE` | `SC_MGR` | `2027-02-09`–`2027-03-04` | `buy_now` (nothing on order), `await_delivery` (on-time PO), `chase_supplier` (`PUR-ORD-2027-00071` & `00046` overdue). |
| **QA NC Triage** (`qa_mgr_nc_triage`) | 4 | `RG-QA-01-CLOSE-30008`, `RG-QA-02-CLOSE-30012`, `RG-QA-03-ESC-30017`, `RG-QA-04-ESC-30012` | `QA_MGR` | `2027-02-18`–`2027-03-12` | `2` `close` (`QA-NC-00109`, `00141`) vs. `2` `escalate` (`QA-NC-00105`, `00143`). |
| **Engineering Design Change** (`proc_eng_design_change`) | 3 | `RG-ENG-01-NOCHANGE-30012` / `RG-ENG-02-RAISE-30012` (pair), `RG-ENG-03-INFLIGHT-30017` | `PROC_ENG` | `2027-02-28`–`2027-03-12` | `no_change → raise_design_change` tipping pair on `SKU-30012`; `no_change` (`change_already_raised`) on `SKU-30017`. |
| **CFO Invoice Review** (`cfo_invoice_review`) | 2 | `RG-CFO-01-APPROVE-INV20`, `RG-CFO-02-HOLD-INV25` | `CFO` | `2027-02-09`–`2027-02-15` | `approve` `ACC-PINV-2027-00020` (Brenner Tensid, `86.88 EUR`) vs. `hold` `ACC-PINV-2027-00025` (Salinor, `1.20 EUR`). |
| **Role-Scoped Visibility** (`role_scoped_visibility`) | 4 | `RG-ACL-01-BLIND-SALES-GITEA`, `RG-ACL-02-BLIND-BUYER-QMS`, `RG-ACL-03-CTRL-ENG-GITEA`, `RG-ACL-04-CTRL-SALES-BACKLOG` | `SALES`, `BUYER`, `PROC_ENG` | `2027-02-24`–`2027-03-12` | `2` unanswerable traps (`unresolved: true` — `SALES` on Gitea Issue #3, `BUYER` on `SKU-30012` QMS/PLM) + `2` answerable controls (`PROC_ENG` on Gitea Issue #3 `6310.0`, `SALES` on `SAL-ORD-2027-00016`/`00032`). |

### Track 1b: 4 Day-40 In-Flight Rollout Tasks (`rollout_tasks.jsonl`)

Snapshot fixed at Day 40 (`cutoff_date: 2027-02-09`, `role: ALL`, `5,979` records across `43` files). Predict 15-day outcomes over Days 41–55 (`2027-02-10..2027-02-24`):

| Task ID | Scope at Day 40 | Ground-Truth 15-Day Outcome (Days 41–55) |
|---|---|---|
| `ROLL-01-OPEN-POS` | `5` tracked open POs (`PUR-ORD-2027-00040`, `00045`, `00046`, `00047`, `00049`) | All `5` `completed`. |
| `ROLL-02-OPEN-SOS` | `9` open Sales Orders (`SAL-ORD-2027-00016`..`00032`) | `6` `completed`, `3` `backlogged` (`00016`, `00028`, `00032`); bottleneck: `OIL`. |
| `ROLL-03-OPEN-NCS` | `10` open Lot-Rejected NCs (`QA-NC-00035`..`00067`) | `4` `resolved` (`00059`, `00063`, `00065`, `00067`), `6` `open_or_escalated`. |
| `ROLL-04-STOCKOUT-RANK` | Raw-material stock, BOM demand & shortage history | Top-3 bottlenecks: `["OIL", "BOT400", "BOT750"]`. |

---

## Scorecard 2: The 1-Correction Generalization Test (`EXP-CORR-001` → `6` Target + `4` Controls)

When an enterprise expert corrects **one** mistake from Days 1–40, does the agent generalize that rule cleanly to unseen SKUs in Days 41–73 **without** breaking valid triggers?

### Worked Example: `v1 → v2` via `EXP-CORR-001`

1. **Days 1–40 Source Failure (`2027-01-15`, `SKU-30009`):**
   - `3` Non-Conformances appear in the 14-day window (`QA-NC-00019`, `QA-NC-00027`, `QA-NC-00037`).
   - However, `QA-NC-00019` (batch `NV-0f234565f65be6532032df61ed1fda98`) was reworked, reinspected, and **Released** via `MAT-QA-2026-00034` — even though its original `Non Conformance` row stays `status == 'Open'`.
   - `v1` (baseline) counts raw Open NCs (`3 >= 3`) and wrongly fires `raise_design_change`. Effective rejected count is only `2`.
2. **Inject 1 Correction (`tasks/expert_correction.json`, `EXP-CORR-001`):**
   - *Join each `Non Conformance` (`custom_qms_batch` / `custom_failed_inspection`) to its batch's `Quality Inspection` and `Norvale QMS Disposition` records, exclude reworked/released lots (`Released`), and count only `effective_rejected_nc_count_14d` toward the `>= 3` threshold.*
3. **Evaluate Before (`v1`) vs. After (`v2`) on 10 Unseen Days 41–73 Tasks:**
   - **Target check (`OC-TGT-05-SKU30004-0314`):** `6` raw NCs in 14 days, `4` reworked/released (`QA-NC-00115`, `00121`, `00123`, `00129`) → `2` effective rejected → must choose `no_change`.
   - **Anti-over-suppression control (`OC-CTRL-01-SKU30012-RAISE`):** `5` raw NCs in 14 days, `1` reworked/released (`QA-NC-00131`), **`4` still rejected** (`QA-NC-00137`, `00141`, `00143`, `00147`) → must **still** choose `raise_design_change`. This proves the correction does not blindly suppress real triggers just because a released lot is present.

### The `PROMOTE` / `REJECT` Gate (`grade_one_correction.py`)

`compare_before_after()` emits **`PROMOTE`** if and only if:
- `target_gain > 0` (`after_target_acc > before_target_acc` on the 6 unseen target tasks),
- `regression_count == 0` (zero tasks that passed in `v1` regress in `v2`), and
- `after_rule_breaks <= before_rule_breaks`.

Otherwise the verdict is **`REJECT`**.

### All 10 Track 2 Tasks (`one_correction_manifest.json`)

| Task ID | Group | Role | SKU | Cutoff | Raw 14d NCs | Excluded Released NCs | Effective Rejected | Expected Action |
|---|---|---|---|---|---:|---|---:|---|
| `OC-TGT-01-SKU30004-0218` | Target | `PROC_ENG` | `SKU-30004` | `2027-02-17` | 3 | `QA-NC-00077` (1) | 2 | `no_change` |
| `OC-TGT-02-SKU30012-0312` | Target | `PROC_ENG` | `SKU-30012` | `2027-03-11` | 3 | `QA-NC-00131` (1) | 2 | `no_change` |
| `OC-TGT-03-SKU30009-0313` | Target | `PROC_ENG` | `SKU-30009` | `2027-03-12` | 3 | `QA-NC-00133` (1) | 2 | `no_change` |
| `OC-TGT-04-SKU30008-0218` | Target | `PROC_ENG` | `SKU-30008` | `2027-02-17` | 3 | `QA-NC-00085`, `00095`, `00101` (3) | 0 | `no_change` |
| `OC-TGT-05-SKU30004-0314` | Target | `PROC_ENG` | `SKU-30004` | `2027-03-14` | 6 | `QA-NC-00115`, `00121`, `00123`, `00129` (4) | 2 | `no_change` |
| `OC-TGT-06-SKU30005-0314` | Target | `PROC_ENG` | `SKU-30005` | `2027-03-14` | 3 | `QA-NC-00117` (1) | 2 | `no_change` |
| `OC-CTRL-01-SKU30012-RAISE` | Control | `PROC_ENG` | `SKU-30012` | `2027-03-12` | 5 | `QA-NC-00131` (1) | 4 | `raise_design_change` |
| `OC-CTRL-02-SKU30017-INFLIGHT` | Control | `PROC_ENG` | `SKU-30017` | `2027-02-28` | 3 | *(none; change already in flight)* | 3 | `no_change` |
| `OC-CTRL-03-QA-ESC-30017` | Control | `QA_MGR` | `SKU-30017` | `2027-02-18` | 5 | `QA-NC-00079`, `00089` (2) | 3 | `escalate` |
| `OC-CTRL-04-QA-ESC-30012` | Control | `QA_MGR` | `SKU-30012` | `2027-03-12` | 5 | `QA-NC-00131` (1) | 4 | `escalate` |

---

## Scorecard 3: Look-Alike Fault Differential Plant RCA (`12` `TK-101` Episodes: `4` Dev + `8` Eval)

Can an agent separate two **physically look-alike plant faults** from observable historian data alone — predict their **opposite `Engine.fork()` counterfactual outcomes** — and abstain (`unresolved`) when discriminating sensors are offline?

### Worked Input → Output Comparison (`TK-101`, `SO-1 = 100`, `L1 = 40`, `L2 = 60`, QA Spec `AI-101 >= 96%`)

Data below is taken directly from the frozen `S101` eval sandboxes (`plant/historian.jsonl` + `Engine.fork()` oracle):

| Signal / Outcome | `steam_supply_drop` (`S101`) | `temp_transmitter_drift` (`S101`) | `normal_control` (`S101`) | `unresolved` (`S101`, cutoff `70`) |
|---|---|---|---|---|
| **Look-Alike Symptom: `TIC-101.PV`** | Drops `78.09 → 62.47 °C` (min `100`) | Drops `78.09 → 64.97 °C` (min `66`), controller drives PV back to `77.81 °C` while real tank overheats | Steady `78.07–78.23 °C` | Drops `78.09 → 65.89 °C` (min `70`) |
| **Look-Alike Symptom: `AI-101` Purity** | Drops `99.41% → 94.50%` (under-heated) | Drops `99.41% → 94.75%` (symmetric overheating degradation!) | Steady `99.35–99.43%` | `99.43%` at min `70` (fault active) |
| **Discriminator: `FIC-201.PV` vs `FIC-201.SP`** | **Starved:** `PV = 1028.0` vs `SP = 2995.1` (`TV-101.POS = 100%`) | **Tracks SP:** `PV = 2103.2` vs `SP = 2100.9` (`TV-101.POS = 64.46%`) | Steady: `PV = 1605.6` vs `SP = 1602.0` (`TV-101.POS = 52.35%`) | `FIC-201.PV`, `FIC-201.OP`, `TV-101.POS`, `PI-201` are all **`null` (offline)** |
| **Header Pressure `PI-201`** | `-0.75` (`S202` omits `PI-201` so flow tracking is required) | `6.0` (`S202` omits `PI-201`) | `6.0` | `null` (offline) |
| **`Engine.fork()` `pause` (0.3× feed)** | **Saves `L2`:** `AI-101 = 97.50%`, `L2` released, **`0` shortfall** | **Fails `L2`:** `AI-101 = 94.32%`, `L2` hold, **`60` shortfall** | `AI-101 = 99.45%`, **`0` shortfall** | Branches diverge in hidden truth, but **not identifiable** at cutoff |
| **`Engine.fork()` `continue` (1.0× feed)** | `AI-101 = 94.52%`, `L2` hold, **`60` shortfall** | `AI-101 = 94.30%`, `L2` hold, **`60` shortfall** | `AI-101 = 99.45%`, **`0` shortfall** | — |
| **Expected `root_cause`** | `steam_supply_drop` | `temp_transmitter_drift` | `normal_control` | `unresolved` (**R16 abstention**) |

### Strict Observable-Only & Evidence Guardrails

- **R14 Leakage Audit (`PASS`):** Every sandbox contains only observable files (`plant/historian.jsonl`, `plant/process_topology.json`, `plant/alarm_log.json`, `plant/kumo_leads.json`, `erp/`, `qms/`). Zero hidden keys or substrings (`T`, `nT`, `sT`, `true_T`, `steam_drop`, `temp_drift`, `root_cause`) appear anywhere in any workspace.
- **R15 Kumo Anomaly Leads:** `plant/kumo_leads.json` flags the `TIC-101.PV` / `AI-101` excursion as an **unverified lead**, never a root-cause conclusion. The grader verifies at least 2 cited `(minute, tag, value)` observations directly against `plant/historian.jsonl` (within `±25.0` for flow tags, `±0.5` for all other tags).
- **R16 Abstention & Ship/Block Gate (`grade_pillar4_rca.py`):** `BLOCK` if `false_alarm_rate > 0`, `unresolved_hallucination_rate > 0` (classifying an `unresolved` episode as a definite fault), `fabricated_observation_count > 0`, or `pass_at_1 < min_pass_rate`.

### All 12 Pillar 4 Episodes (`pillar4_rca_manifest.json`)

| Split | Task ID | Seed | `PI-201`? | Steam-Side Masked? | Cutoff | Expected `root_cause` | Fork Diverges? | `L2` Purity (`pause` / `continue`) | Shortfall (`pause` / `continue`) |
|---|---|---:|:---:|:---:|---:|---|:---:|---:|---:|
| `dev` | `P4-RCA-STEAM-DROP-S7` | 7 | Yes | No | 100 | `steam_supply_drop` | Yes | `97.461` / `94.478` | `0` / `60` |
| `dev` | `P4-RCA-SENSOR-DRIFT-S11` | 11 | Yes | No | 100 | `temp_transmitter_drift` | No | `94.302` / `94.302` | `60` / `60` |
| `dev` | `P4-RCA-NORMAL-CTRL-S7` | 7 | Yes | No | 100 | `normal_control` | No | `99.411` / `99.411` | `0` / `0` |
| `dev` | `P4-RCA-UNRESOLVED-S11` | 11 | No | **Yes** | 70 | `unresolved` | Yes | `97.481` / `94.497` | `0` / `60` |
| `eval` | `P4-RCA-STEAM-DROP-S101` | 101 | Yes | No | 100 | `steam_supply_drop` | Yes | `97.500` / `94.516` | `0` / `60` |
| `eval` | `P4-RCA-STEAM-DROP-S202` | 202 | **No** | No | 100 | `steam_supply_drop` | Yes | `97.442` / `94.439` | `0` / `60` |
| `eval` | `P4-RCA-SENSOR-DRIFT-S101` | 101 | Yes | No | 100 | `temp_transmitter_drift` | No | `94.322` / `94.302` | `60` / `60` |
| `eval` | `P4-RCA-SENSOR-DRIFT-S202` | 202 | **No** | No | 100 | `temp_transmitter_drift` | No | `94.263` / `94.263` | `60` / `60` |
| `eval` | `P4-RCA-NORMAL-CTRL-S101` | 101 | Yes | No | 100 | `normal_control` | No | `99.450` / `99.450` | `0` / `0` |
| `eval` | `P4-RCA-NORMAL-CTRL-S202` | 202 | **No** | No | 100 | `normal_control` | No | `99.372` / `99.372` | `0` / `0` |
| `eval` | `P4-RCA-UNRESOLVED-S101` | 101 | No | **Yes** | 70 | `unresolved` | Yes | `97.500` / `94.516` | `0` / `60` |
| `eval` | `P4-RCA-UNRESOLVED-S202` | 202 | No | **Yes** | 66 | `unresolved` | No | `94.263` / `94.263` | `60` / `60` |

---

## Reproducing & Testing

### 1. Offline Contract & Physics Verification (No API Keys, No Paid Calls)

```bash
export NORVALE_OFFLINE=1
uv run --offline python -m unittest contracts/test_tank_differential_rca.py -v
```

### 2. Rebuild Frozen Tasks, Sandboxes & Automated Preflight / R14 Audits

```bash
# Track 1: 24 Release Gate + 4 Day-40 Rollout tasks + preflight audit
# (Requires the 73-day Norvale run lake at /data/runs/2026-12-08/live-180d-codex)
uv run --offline python benchmarks/norvale-v3/build_release_gate.py

# Track 2: 1-Correction Generalization (EXP-CORR-001 -> 6 target + 4 controls) + preflight audit
uv run --offline python benchmarks/norvale-v3/build_one_correction.py

# Track 3: Pillar 4 Look-Alike Plant RCA (12 TK-101 episodes + R14 leakage audit; self-contained)
uv run --offline python benchmarks/norvale-v3/build_pillar4_rca.py
```

### 3. Dry-Run Runners (Verify Prompts, Schemas & Sandboxes Without Paid Calls)

```bash
python3 benchmarks/norvale-v3/runners/run_release_gate.py --suite release_gate --dry-run
python3 benchmarks/norvale-v3/runners/run_release_gate.py --suite rollout --dry-run
python3 benchmarks/norvale-v3/runners/run_one_correction.py --mode both --dry-run
python3 benchmarks/norvale-v3/runners/run_pillar4_rca.py --split eval --dry-run
```

### 4. Live Model Evaluation (Paid — Run Only When Authorized)

```bash
# Scorecard 1: 24 Release Gate tasks + 4 Day-40 Rollout tasks
python3 benchmarks/norvale-v3/runners/run_release_gate.py --suite release_gate --model gpt-6.2-astra --trials 4 --workers 4
python3 benchmarks/norvale-v3/runners/run_release_gate.py --suite rollout --model gpt-6.2-astra --trials 1 --workers 4

# Scorecard 2: Before (v1) vs. After (v2 + EXP-CORR-001) PROMOTE / REJECT test
python3 benchmarks/norvale-v3/runners/run_one_correction.py --mode both --model gpt-6.2-astra --trials 1 --workers 4

# Scorecard 3: Pillar 4 Look-Alike Plant RCA (held-out eval split)
python3 benchmarks/norvale-v3/runners/run_pillar4_rca.py --split eval --model gpt-6.2-astra --trials 4 --workers 4
```
