# Norvale 73-Day Multi-App Dataset (`norvale-73d-codex`)

Real enterprises do not live in a single flat event log. A single operational decision depends on current state scattered across relational databases, ERPs, manufacturing systems, quality logs, and unstructured emails and chats — where every role has different visibility, incentives, and authority.

`norvale-73d-codex` is the metadata and provenance manifest for the 73-business-day live Norvale run (`live-180d-codex`, `2027-01-01` through `2027-03-14`, commit `c0fe189`), executed across **9 real open-source applications** with JEV-routed multi-role decisions and LLM-drafted communications.

## What Is Inside the Run

| Application Silo | Source Namespace | Entity Types | Visible Records (Day 73) | Role in the Enterprise |
|---|---|---:|---:|---|
| **ERPNext** | `*-erp` | 23 | 6,142 | Sales Orders, Purchase Orders, Stock Ledger, Invoices, Payments, Bank |
| **Odoo MES** | `nvmes-*` | 5 | 1,562 | Manufacturing Orders, Workcenter Productivity, Stock Moves, MES BOMs |
| **QMS** | `*-qms` | 7 | 1,342 | Quality Inspections, Non-Conformances, Dispositions, Dispatch Leases |
| **Email** | `*-mail` | 1 | 557 | Role-to-role approval reviews, escalations, supplier & shortage comms |
| **Matrix Chat** | `*-matrix` | 1 | 432 | Operational room updates and cross-team status messages |
| **Calendar** | `*-calendar` | 1 | 219 | Scheduled reviews and operational milestones |
| **InvenTree PLM** | `*-plm` | 2 | 36 | Engineering revisions, parts, and published BOMs |
| **Master Directory** | `*-master` | 1 | 19 | Employee identities, corporate emails, and role assignments |
| **Gitea Tickets** | `*-tickets` | 2 | 12 | Equipment fault tickets, maintenance diagnosis, and verified restarts |
| **Total** | **9 apps** | **43** | **10,321** | **11,779 versioned Delta lake rows across 73 daily manifests** |

## Behavioural Telemetry (Days 1–73)

- **629 multi-role decisions** across 8 case types (`purchase`, `nonconformance`, `quality_answer`, `shortage`, `shortage_answer`, `invoice`, `design_change`, `reorder_change`).
- **80 approvals held by guardrails** (`73` for `stock_above_reorder_target`, `7` for `duplicate_open_order`).
- **133** production completions, **88** dispatches, **33** reworks, **85** bank payments reconciled, **6** PLM design changes raised, and **3** MES equipment faults.

## Privilege Boundary

```mermaid
flowchart LR
    A["9 Live Applications (ERP, MES, QMS, PLM, Mail, Matrix, Calendar, Gitea, Master)"] --> B["observable/lake (Daily Manifests + Delta Parquet)"]
    A --> C["private/truth + trace.jsonl (Hidden Event Clock)"]
    B --> D["Agents & Extraction Harnesses (Allowed Input)"]
    C --> E["Deterministic Answer Key & Grader Only (Never Exposed)"]
```

- **Raw Parquet files, mail archives, and `private/` state are never committed to Git.** Locally, the run lives at `/data/runs/2026-12-08/live-180d-codex` (and the 60-day read-only slice at `/data/enterpriseknowledge/datasets/norvale-60d-codex`).
- See [`summary.json`](summary.json) for machine-readable counts and known limits.

## Known Limits (Documented Honestly)

1. **Stopped at Day 73 of 180:** Hit an ERPNext GET request-line length limit (`HTTP 400: 4122 > 4094`) in `observed_usage()` on `2027-03-15`. Days 1–73 (`2027-01-01`..`2027-03-14`) have 73 complete, verified daily manifests with zero failed sources.
2. **CFO invoice-case closure excluded:** `finance@norvale.test` lacked ERPNext `Comment` write permission (`HTTP 403`), leaving CFO invoice role-cases unclosed (`0/35`). Excluded from [`benchmarks/norvale-v2`](../../benchmarks/norvale-v2/README.md).
3. **Matrix chat template fallback:** 411/432 Matrix drafts fell back to deterministic templates when the draft checker rejected omitted raw role IDs; all 557 email drafts passed.
4. **Daily snapshot granularity:** Manifests snapshot end-of-day state; minute-level intra-day cutoffs are planned for v3.
