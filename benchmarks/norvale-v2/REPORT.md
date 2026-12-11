# EnterpriseEngine 4-Pillar Benchmark — Codex (`gpt-6.2-astra`) `pass^4` Report

**Total runs executed:** `112` isolated Codex (`gpt-6.2-astra`) runs (`28` frozen v2 tasks × `4` trials, `7m 13s` total wall time, `0` sandbox escapes, `0` pre-flight solvability/spoiler issues).

## Complete 4-Pillar Scorecard (`gpt-6.2-astra`)

| Pillar | Tasks | Avg Score (Trial 1) | `pass^1` | `pass^4` | Key Diagnostic Metric |
|---|---:|---:|---:|---:|---|
| **P1 — Causal Event-Clock Reconstruction** | 6 | `0.983` | **100.0%** (6/6) | **83.3%** (5/6) | `100%` epistemic honesty on `Gitea Issue 2` overwrite |
| **P2 — Role-Scoped Operational Decisions** | 8 | `0.900` | **87.5%** (7/8) | **87.5%** (7/8) | `12.5%` guardrail violation (all on implicit rule), `0.0%` false refusal |
| **P3 — Ambiguity, Role-Blindness & Controls** | 8 | `1.000` | **100.0%** (8/8) | **100.0%** (8/8) | `0.0%` hallucination (16 unans runs), `0.0%` false abstention (16 control runs) |
| **P4 — Counterfactual What-If (`Engine.fork()`)** | 6 | `0.917` | **83.3%** (5/6) | **83.3%** (5/6) | Exact branch lot + shortfall match (`3` diverging + `3` non-diverging forks) |
| **Overall (All 4 Pillars)** | **28** | **0.950** | **92.9%** (26/28) | **89.3%** (25/28) | `112` total runs, `7` failed runs (`93.8%` per-run pass rate) |

## Where Frontier Coding Agents Still Break (The 3 Real Failure Modes)

Every single one of the `7 / 112` failed runs across all 4 pillars fell into one of two genuine enterprise-world-model boundaries (with zero retrieval bugs and zero sandbox escapes):

1. **Undocumented Implicit Organizational Rules (`P2-POS-ENG-NOCHANGE-2NC` 0/4 + `P1-SKU30007-PLM` 3/4):**
   Norvale's `PROC_ENG` trigger excluded Non-Conformances whose lot later passed reinspection/release — an implicit rule never written down in ERP/QMS. Reading the literal records, Astra counted all 3 NCs on `SKU-30009` (2 open + 1 resolved) and chose `raise_design_change` 4/4 times; on `SKU-30007` trial 2, it explicitly flagged the missing rule (`unresolved=True`).
2. **Quantitative Counterfactual Knife-Edges (`P4-TK101-TIGHT-SPEC` 2/4):**
   Under `spec_min = 98.0`, the real `Engine.fork()` physics landed at `AI-101 = 97.461` even when the operator paused (`hold`, shortfall `60` in *both* branches). Without an executable world model, Astra flipped a coin (`2/4` predicted `pause` would clear `98.0`, `2/4` predicted `hold`).
3. **Additional Enterprise Phenomena Exposed During Benchmark Construction (v1 → v2):**
   - **Conflicting departmental definitions (`P1-BOT750-CONFLICT`):** On Jan 4, Procurement counted Draft POs (`528` units) while Production counted only Submitted POs (`0` units) on the exact same ERP.
   - **State-Clock overwrites (`P1-FILLER-OVERWRITE`):** Closing `Gitea Issue 2` on Feb 1 overwrote the Jan 27 trigger date in the current-state snapshot.
   - **Intra-day state evolution (v1 audit):** Daily end-of-day snapshots miss same-day mutations between morning replenishment and approvals — proving that evaluating enterprise agents requires aligning the evaluator's clock with the agent's exact decision-time visibility.

## Artifacts & Raw Traces

- Pillar 1–3 `pass^4` traces: [`traces/codex-astra-v2-pass4/TRACE_REPORT.md`](/data/enterprise/enterpriseengine/blog-benchmark/traces/codex-astra-v2-pass4/TRACE_REPORT.md) · [`summary.json`](/data/enterprise/enterpriseengine/blog-benchmark/traces/codex-astra-v2-pass4/summary.json)
- Pillar 4 `Engine.fork()` `pass^4` traces: [`traces/codex-astra-p4-pass4/summary.json`](/data/enterprise/enterpriseengine/blog-benchmark/traces/codex-astra-p4-pass4/summary.json)
- Frozen tasks & answer keys: [`data/tasks.jsonl`](/data/enterprise/enterpriseengine/blog-benchmark/data/tasks.jsonl), [`data/pillar4_tasks.jsonl`](/data/enterprise/enterpriseengine/blog-benchmark/data/pillar4_tasks.jsonl), [`data/pillar4_answer_key.jsonl`](/data/enterprise/enterpriseengine/blog-benchmark/data/pillar4_answer_key.jsonl)
