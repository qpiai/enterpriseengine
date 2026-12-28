# Norvale engineering checkpoint · 24 December 2026

## What this checkout contains

The QpiAI company simulator, the [73-day dataset summary](../datasets/norvale-73d-codex/README.md) and the [Norvale v2 decision benchmark](../benchmarks/norvale-v2/README.md) remain together. The runtime now includes the backend selection and mail readback fixes from the c0fe189 source used for that run. A model backend is optional. Do not start a simulation to inspect this project.

The companion [EnterpriseHarness snapshot](https://github.com/debsagar/enterpriseharness/tree/02c4786a4687934b311584119b59d4804742ddcf) lives separately. That link pins the code used at the end of this phase. The findings below concern its own prospective tasks, which have a different population and grader from Norvale v2.

## How the design changed

- **October.** A synthetic manufacturer made it possible to follow a supplier change across purchasing, production and quality. The extraction question was whether an agent could rebuild the company’s relationships from partial records.
- **November.** Early prototypes could disagree with the applications about stock and decisions. The recurring company loop moved writes and readbacks into native systems. The earlier 120-day trajectory and the later multi-application run have different provenance.
- **December.** The simulator produced 73 daily manifests before an oversized request interrupted the 180-day run. The harness learned to find candidate joins, aggregate signed ledgers, assemble timelines and expose dated rules. The team then tested whether altering the guidance improved decisions.

## Findings from the improvement loop

On T3-0013, a frozen v0.3.4 harness and three guidance variants each scored 0.5. All four identified the current review round and next review date. All missed the next action and whether the decision would be deferred. The baseline was retained. No variant advanced to transfer testing.

Three issues matter for interpreting earlier results.

1. **Tool parity.** An earlier runner omitted workspace tools. A separate BPI adapter lacked the baseline SQL tool. The workspace tools were restored. The SQL fix was checked offline against the same cutoff database. Compare the actual requests before interpreting score changes.
2. **Evidence quality.** A valid record ID can still be irrelevant to the answer. For instance, a draft order can remain visible after a negative review. The decision message matters when assessing supplier commitments.
3. **Comparability.** Historical runs differed in citation retries, model budgets and completion rates. Two interrupted eight-task Norvale runs each finished five tasks. Keep them separate from complete paired comparisons.

## Resume safely

Read the [operating loop](ARCHITECTURE.md), [role boundaries](roles-and-software.md) and [contribution workflow](../CONTRIBUTING.md). Preserve the frozen tasks, dataset metadata and results. Keep answer keys and private simulator state outside agent workspaces. Use offline tests first. No autonomous optimization is running.
