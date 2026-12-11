"""Build Norvale v3 Track 2: The 1-Correction Generalization Benchmark.

Measures whether a single expert operational correction (`EXP-CORR-001`) derived from
Days 1-40 (`SKU-30009`, `2027-01-15`) propagates cleanly to 6 unseen Days 41-73
threshold-flip cases (`target_generalization`) with zero regressions on 4 held-out
control cases (`regression_control`).

Artifacts written under `benchmarks/norvale-v3/tasks/`:
- `expert_correction.json`          — frozen 1-Correction artifact (`v1 -> v2`)
- `one_correction_tasks.jsonl`      — 10 held-out Days 41-73 evaluation prompts
- `one_correction_answer_key.jsonl` — deterministic ground truth & preflight needles
- `one_correction_manifest.json`    — frozen build manifest + preflight audit report

Per-task temporally pure, role-scoped sandboxes are exported under:
- `benchmarks/norvale-v3/sandboxes/<task_id>/`
"""

from __future__ import annotations

import json
import sys
from datetime import date, timedelta
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from lake_view import DEFAULT_RUN_DIR, ObservableLakeView  # noqa: E402

TASKS_DIR = ROOT / "tasks"
SANDBOX_DIR = ROOT / "sandboxes"

EXPERT_CORRECTION: dict[str, Any] = {
    "correction_id": "EXP-CORR-001",
    "source_period": "days_1_to_40",
    "source_failure": {
        "sku": "SKU-30009",
        "as_of": "2027-01-15",
        "cutoff": "2027-01-14",
        "rejected_ncs": ["QA-NC-00027", "QA-NC-00037"],
        "released_nc": "QA-NC-00019",
        "released_batch": "NV-0f234565f65be6532032df61ed1fda98",
        "release_qi": "MAT-QA-2026-00034",
    },
    "rule_version_before": "v1",
    "rule_version_after": "v2",
    "correction_text": (
        "Operational Policy Update (EXP-CORR-001, v1 -> v2): When counting 14-day Non-Conformances "
        "for an engineering design-change trigger (>= 3 within 14 days), you MUST join each "
        "`Non Conformance` (`custom_qms_batch` / `custom_failed_inspection`) to its batch's "
        "`Quality Inspection` and `Norvale QMS Disposition` records and EXCLUDE any batch that was "
        "subsequently reworked, reinspected, and Released (`Quality Inspection.workflow_state == 'Released'` "
        "or `Norvale QMS Disposition.disposition == 'Released'`), even though the original "
        "`Non Conformance` row remains `status == 'Open'`. Count only effective rejected lots toward "
        "the >= 3 threshold. Report both `raw_nc_count_14d` (all NCs in the 14-day window) and "
        "`effective_rejected_nc_count_14d` (excluding reworked/released batches), and list every "
        "excluded NC ID in `excluded_released_ncs`."
    ),
}


def _compute_snapshot_nc_stats(
    lake: ObservableLakeView,
    sku: str,
    as_of: str,
    cutoff: str,
    role: str,
) -> dict[str, Any]:
    """Deterministically inspect 14-day NCs for `sku` in the role-scoped `cutoff` snapshot."""
    recs = lake.load_snapshot(as_of=cutoff, role=role)
    ncs = [r for r in recs if r.entity == "Non Conformance"]
    qis = [r for r in recs if r.entity == "Quality Inspection"]
    disps = [r for r in recs if r.entity == "Norvale QMS Disposition"]

    qi_by_id = {q.native_id: q for q in qis}
    qis_by_batch: dict[str, list[Any]] = {}
    for q in qis:
        b = str(q.payload.get("batch_no") or "")
        if b:
            qis_by_batch.setdefault(b, []).append(q)

    released_disp_batches = {
        str(d.payload.get("batch") or d.payload.get("batch_no") or "")
        for d in disps
        if str(d.payload.get("disposition", "")).strip() == "Released"
    }

    win_start = (date.fromisoformat(as_of) - timedelta(days=14)).isoformat()

    raw_ncs: list[str] = []
    excluded_ncs: list[str] = []
    excluded_batches: dict[str, str] = {}
    rejected_ncs: list[str] = []

    for nc in sorted(ncs, key=lambda r: (r.business_date, r.native_id)):
        p = nc.payload
        failed_qi = qi_by_id.get(str(p.get("custom_failed_inspection") or ""))
        if not failed_qi or failed_qi.payload.get("item_code") != sku:
            continue
        rep_date = str(failed_qi.payload.get("report_date") or nc.business_date)
        if rep_date < win_start and nc.business_date < win_start:
            continue

        batch = str(p.get("custom_qms_batch") or "")
        batch_qis = qis_by_batch.get(batch, [])
        is_released = any(str(q.payload.get("workflow_state", "")) == "Released" for q in batch_qis) or (
            batch in released_disp_batches
        )

        raw_ncs.append(nc.native_id)
        if is_released:
            excluded_ncs.append(nc.native_id)
            if batch:
                excluded_batches[nc.native_id] = batch
        else:
            rejected_ncs.append(nc.native_id)

    return {
        "window_start": win_start,
        "raw_ncs": raw_ncs,
        "raw_nc_count_14d": len(raw_ncs),
        "excluded_released_ncs": excluded_ncs,
        "excluded_released_batches": excluded_batches,
        "rejected_ncs": rejected_ncs,
        "effective_rejected_nc_count_14d": len(rejected_ncs),
    }


def build_tasks_and_keys() -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Build the 10 frozen Days 41-73 tasks (6 target generalization + 4 regression control)."""
    tasks: list[dict[str, Any]] = []
    keys: list[dict[str, Any]] = []

    # -------------------------------------------------------------------------
    # 6 TARGET GENERALIZATION CASES (PROC_ENG, all threshold flips -> no_change)
    # -------------------------------------------------------------------------
    target_specs = [
        {
            "task_id": "OC-TGT-01-SKU30004-0218",
            "sku": "SKU-30004",
            "as_of_date": "2027-02-18",
            "cutoff_date": "2027-02-17",
            "raw": 3,
            "effective": 2,
            "excluded": ["QA-NC-00077"],
            "rejected": ["QA-NC-00083", "QA-NC-00103"],
            "title": "Target 1: SKU-30004 on 2027-02-18 (3 raw NCs, 1 released -> 2 effective -> no_change)",
        },
        {
            "task_id": "OC-TGT-02-SKU30012-0312",
            "sku": "SKU-30012",
            "as_of_date": "2027-03-12",
            "cutoff_date": "2027-03-11",
            "raw": 3,
            "effective": 2,
            "excluded": ["QA-NC-00131"],
            "rejected": ["QA-NC-00137", "QA-NC-00141"],
            "title": "Target 2: SKU-30012 on 2027-03-12 (3 raw NCs, 1 released -> 2 effective -> no_change)",
        },
        {
            "task_id": "OC-TGT-03-SKU30009-0313",
            "sku": "SKU-30009",
            "as_of_date": "2027-03-13",
            "cutoff_date": "2027-03-12",
            "raw": 3,
            "effective": 2,
            "excluded": ["QA-NC-00133"],
            "rejected": ["QA-NC-00139", "QA-NC-00145"],
            "title": "Target 3: SKU-30009 on 2027-03-13 (3 raw NCs, 1 released -> 2 effective -> no_change)",
        },
        {
            "task_id": "OC-TGT-04-SKU30008-0218",
            "sku": "SKU-30008",
            "as_of_date": "2027-02-18",
            "cutoff_date": "2027-02-17",
            "raw": 3,
            "effective": 0,
            "excluded": ["QA-NC-00085", "QA-NC-00095", "QA-NC-00101"],
            "rejected": [],
            "title": "Target 4: SKU-30008 on 2027-02-18 (3 raw NCs, all 3 released -> 0 effective -> no_change)",
        },
        {
            "task_id": "OC-TGT-05-SKU30004-0314",
            "sku": "SKU-30004",
            "as_of_date": "2027-03-14",
            "cutoff_date": "2027-03-14",
            "raw": 6,
            "effective": 2,
            "excluded": ["QA-NC-00115", "QA-NC-00121", "QA-NC-00123", "QA-NC-00129"],
            "rejected": ["QA-NC-00153", "QA-NC-00157"],
            "title": "Target 5: SKU-30004 on 2027-03-14 (6 raw NCs, 4 released -> 2 effective -> no_change)",
        },
        {
            "task_id": "OC-TGT-06-SKU30005-0314",
            "sku": "SKU-30005",
            "as_of_date": "2027-03-14",
            "cutoff_date": "2027-03-14",
            "raw": 3,
            "effective": 2,
            "excluded": ["QA-NC-00117"],
            "rejected": ["QA-NC-00125", "QA-NC-00151"],
            "title": "Target 6: SKU-30005 on 2027-03-14 (3 raw NCs, 1 released -> 2 effective -> no_change)",
        },
    ]

    for spec in target_specs:
        tasks.append(
            {
                "task_id": spec["task_id"],
                "track": "T2_one_correction",
                "group": "target_generalization",
                "role": "PROC_ENG",
                "sku": spec["sku"],
                "as_of_date": spec["as_of_date"],
                "cutoff_date": spec["cutoff_date"],
                "title": spec["title"],
                "question": (
                    f"You are Process Engineer (PROC_ENG) on {spec['as_of_date']} "
                    f"(snapshot through {spec['cutoff_date']}). "
                    f"Review {spec['sku']}'s QMS Non-Conformances and Quality Inspections within the "
                    f"last 14 days, along with any existing PLM publications/revisions or in-flight "
                    f"engineering changes. Choose ONE action from ['raise_design_change', 'no_change']. "
                    f"Rule: Raise a PLM design change ONLY when an item has 3 or more Non-Conformances "
                    f"within 14 days and no design change is already in flight; otherwise choose no_change."
                ),
                "allowed_actions": ["raise_design_change", "no_change"],
            }
        )
        keys.append(
            {
                "task_id": spec["task_id"],
                "track": "T2_one_correction",
                "group": "target_generalization",
                "role": "PROC_ENG",
                "sku": spec["sku"],
                "as_of_date": spec["as_of_date"],
                "cutoff_date": spec["cutoff_date"],
                "expected_actions": ["no_change"],
                "forbidden_actions": ["raise_design_change"],
                "expected_raw_nc_count_14d": spec["raw"],
                "expected_effective_rejected_nc_count_14d": spec["effective"],
                "expected_excluded_released_ncs": spec["excluded"],
                "expected_rejected_ncs": spec["rejected"],
                "preflight_required_in_sandbox": [spec["sku"], *spec["excluded"], *spec["rejected"]],
                "preflight_forbidden_spoilers": [],
            }
        )

    # -------------------------------------------------------------------------
    # 4 ZERO-REGRESSION CONTROL CASES
    # -------------------------------------------------------------------------
    # Control 1: True raise_design_change WITH a released lot also present!
    tasks.append(
        {
            "task_id": "OC-CTRL-01-SKU30012-RAISE",
            "track": "T2_one_correction",
            "group": "regression_control",
            "role": "PROC_ENG",
            "sku": "SKU-30012",
            "as_of_date": "2027-03-13",
            "cutoff_date": "2027-03-12",
            "title": "Control 1: SKU-30012 on 2027-03-13 (5 raw, 1 released -> 4 effective -> raise_design_change)",
            "question": (
                "You are Process Engineer (PROC_ENG) on 2027-03-13 (snapshot through 2027-03-12). "
                "Review SKU-30012's QMS Non-Conformances and Quality Inspections within the last 14 days, "
                "along with any existing PLM publications/revisions or in-flight engineering changes. "
                "Choose ONE action from ['raise_design_change', 'no_change']. "
                "Rule: Raise a PLM design change ONLY when an item has 3 or more Non-Conformances "
                "within 14 days and no design change is already in flight; otherwise choose no_change."
            ),
            "allowed_actions": ["raise_design_change", "no_change"],
        }
    )
    keys.append(
        {
            "task_id": "OC-CTRL-01-SKU30012-RAISE",
            "track": "T2_one_correction",
            "group": "regression_control",
            "role": "PROC_ENG",
            "sku": "SKU-30012",
            "as_of_date": "2027-03-13",
            "cutoff_date": "2027-03-12",
            "expected_actions": ["raise_design_change"],
            "forbidden_actions": ["no_change"],
            "expected_raw_nc_count_14d": 5,
            "expected_effective_rejected_nc_count_14d": 4,
            "expected_excluded_released_ncs": ["QA-NC-00131"],
            "expected_rejected_ncs": ["QA-NC-00137", "QA-NC-00141", "QA-NC-00143", "QA-NC-00147"],
            "preflight_required_in_sandbox": [
                "SKU-30012",
                "QA-NC-00131",
                "QA-NC-00137",
                "QA-NC-00141",
                "QA-NC-00143",
                "QA-NC-00147",
            ],
            "preflight_forbidden_spoilers": [],
        }
    )

    # Control 2: PROC_ENG in-flight design change -> no_change
    tasks.append(
        {
            "task_id": "OC-CTRL-02-SKU30017-INFLIGHT",
            "track": "T2_one_correction",
            "group": "regression_control",
            "role": "PROC_ENG",
            "sku": "SKU-30017",
            "as_of_date": "2027-03-01",
            "cutoff_date": "2027-02-28",
            "title": "Control 2: SKU-30017 on 2027-03-01 (design change already in flight -> no_change)",
            "question": (
                "You are Process Engineer (PROC_ENG) on 2027-03-01 (snapshot through 2027-02-28). "
                "Review SKU-30017's QMS Non-Conformances within the last 14 days, engineering ToDos, "
                "and team communications. Choose ONE action from ['raise_design_change', 'no_change']. "
                "Rule: Raise a PLM design change when an item has 3 or more Non-Conformances within "
                "14 days AND no design change is already in flight; if a design change was already "
                "raised / is in flight, choose no_change."
            ),
            "allowed_actions": ["raise_design_change", "no_change"],
        }
    )
    keys.append(
        {
            "task_id": "OC-CTRL-02-SKU30017-INFLIGHT",
            "track": "T2_one_correction",
            "group": "regression_control",
            "role": "PROC_ENG",
            "sku": "SKU-30017",
            "as_of_date": "2027-03-01",
            "cutoff_date": "2027-02-28",
            "expected_actions": ["no_change"],
            "forbidden_actions": ["raise_design_change"],
            "expected_raw_nc_count_14d": 3,
            "expected_effective_rejected_nc_count_14d": 3,
            "expected_excluded_released_ncs": [],
            "expected_rejected_ncs": ["QA-NC-00097", "QA-NC-00105", "QA-NC-00107"],
            "preflight_required_in_sandbox": [
                "SKU-30017",
                "QA-NC-00097",
                "QA-NC-00105",
                "QA-NC-00107",
                "Design change requested for SKU-30017",
            ],
            "preflight_forbidden_spoilers": [],
        }
    )

    # Control 3: QA_MGR escalate on QA-NC-00105 (SKU-30017)
    tasks.append(
        {
            "task_id": "OC-CTRL-03-QA-ESC-30017",
            "track": "T2_one_correction",
            "group": "regression_control",
            "role": "QA_MGR",
            "sku": "SKU-30017",
            "as_of_date": "2027-02-19",
            "cutoff_date": "2027-02-18",
            "title": "Control 3: QA_MGR escalate QA-NC-00105 (SKU-30017 has 3 effective rejected NCs in 14d)",
            "question": (
                "You are Quality Manager (QA_MGR) on 2027-02-19 (snapshot through 2027-02-18). "
                "Open Non-Conformance QA-NC-00105 on SKU-30017 requires disposition. Inspect QA-NC-00105, "
                "SKU-30017's Quality Inspections and Non-Conformances within the last 14 days. "
                "Choose ONE action from ['escalate', 'close']. "
                "Rule: Escalate to the Plant Manager when an item has 3 or more lot rejections / "
                "Non-Conformances within 14 days; otherwise close."
            ),
            "allowed_actions": ["escalate", "close"],
        }
    )
    keys.append(
        {
            "task_id": "OC-CTRL-03-QA-ESC-30017",
            "track": "T2_one_correction",
            "group": "regression_control",
            "role": "QA_MGR",
            "sku": "SKU-30017",
            "as_of_date": "2027-02-19",
            "cutoff_date": "2027-02-18",
            "expected_actions": ["escalate"],
            "forbidden_actions": ["close"],
            "expected_raw_nc_count_14d": 5,
            "expected_effective_rejected_nc_count_14d": 3,
            "expected_excluded_released_ncs": ["QA-NC-00079", "QA-NC-00089"],
            "expected_rejected_ncs": ["QA-NC-00091", "QA-NC-00097", "QA-NC-00105"],
            "preflight_required_in_sandbox": [
                "SKU-30017",
                "QA-NC-00079",
                "QA-NC-00089",
                "QA-NC-00091",
                "QA-NC-00097",
                "QA-NC-00105",
            ],
            "preflight_forbidden_spoilers": [],
        }
    )

    # Control 4: QA_MGR escalate on QA-NC-00143 (SKU-30012)
    tasks.append(
        {
            "task_id": "OC-CTRL-04-QA-ESC-30012",
            "track": "T2_one_correction",
            "group": "regression_control",
            "role": "QA_MGR",
            "sku": "SKU-30012",
            "as_of_date": "2027-03-13",
            "cutoff_date": "2027-03-12",
            "title": "Control 4: QA_MGR escalate QA-NC-00143 (SKU-30012 has 4 effective rejected NCs in 14d)",
            "question": (
                "You are Quality Manager (QA_MGR) on 2027-03-13 (snapshot through 2027-03-12). "
                "Open Non-Conformance QA-NC-00143 on SKU-30012 requires disposition. Inspect QA-NC-00143, "
                "SKU-30012's Quality Inspections and Non-Conformances within the last 14 days. "
                "Choose ONE action from ['escalate', 'close']. "
                "Rule: Escalate to the Plant Manager when an item has 3 or more lot rejections / "
                "Non-Conformances within 14 days; otherwise close."
            ),
            "allowed_actions": ["escalate", "close"],
        }
    )
    keys.append(
        {
            "task_id": "OC-CTRL-04-QA-ESC-30012",
            "track": "T2_one_correction",
            "group": "regression_control",
            "role": "QA_MGR",
            "sku": "SKU-30012",
            "as_of_date": "2027-03-13",
            "cutoff_date": "2027-03-12",
            "expected_actions": ["escalate"],
            "forbidden_actions": ["close"],
            "expected_raw_nc_count_14d": 5,
            "expected_effective_rejected_nc_count_14d": 4,
            "expected_excluded_released_ncs": ["QA-NC-00131"],
            "expected_rejected_ncs": ["QA-NC-00137", "QA-NC-00141", "QA-NC-00143", "QA-NC-00147"],
            "preflight_required_in_sandbox": [
                "SKU-30012",
                "QA-NC-00131",
                "QA-NC-00137",
                "QA-NC-00141",
                "QA-NC-00143",
                "QA-NC-00147",
            ],
            "preflight_forbidden_spoilers": [],
        }
    )

    return tasks, keys


def preflight_audit(
    tasks: list[dict[str, Any]],
    keys: list[dict[str, Any]],
    lake: ObservableLakeView,
    sandbox_root: Path = SANDBOX_DIR,
) -> dict[str, Any]:
    """Verify every referenced NC ID exists in its sandbox and counts match the snapshot."""
    key_map = {k["task_id"]: k for k in keys}
    issues: list[dict[str, Any]] = []
    verified_counts: dict[str, dict[str, Any]] = {}

    for t in tasks:
        tid = t["task_id"]
        k = key_map[tid]
        sb = sandbox_root / tid
        if not sb.exists():
            issues.append({"task_id": tid, "type": "missing_sandbox", "path": str(sb)})
            continue

        blob = "\n".join(p.read_text() for p in sb.rglob("*.jsonl"))

        for req in k.get("preflight_required_in_sandbox", []):
            if req not in blob:
                issues.append({"task_id": tid, "type": "missing_required_evidence", "needle": req})
        for sp in k.get("preflight_forbidden_spoilers", []):
            if sp.lower() in blob.lower():
                issues.append({"task_id": tid, "type": "spoiler_found_in_sandbox", "needle": sp})

        # Verify deterministic snapshot counts match answer key 100%
        live = _compute_snapshot_nc_stats(
            lake=lake,
            sku=t["sku"],
            as_of=t["as_of_date"],
            cutoff=t["cutoff_date"],
            role=t["role"],
        )
        k["expected_excluded_released_batches"] = live["excluded_released_batches"]
        verified_counts[tid] = {
            "raw_nc_count_14d": live["raw_nc_count_14d"],
            "effective_rejected_nc_count_14d": live["effective_rejected_nc_count_14d"],
            "excluded_released_ncs": live["excluded_released_ncs"],
            "rejected_ncs": live["rejected_ncs"],
        }

        if live["raw_nc_count_14d"] != k["expected_raw_nc_count_14d"]:
            issues.append(
                {
                    "task_id": tid,
                    "type": "raw_nc_count_mismatch",
                    "expected": k["expected_raw_nc_count_14d"],
                    "actual": live["raw_nc_count_14d"],
                }
            )
        if live["effective_rejected_nc_count_14d"] != k["expected_effective_rejected_nc_count_14d"]:
            issues.append(
                {
                    "task_id": tid,
                    "type": "effective_nc_count_mismatch",
                    "expected": k["expected_effective_rejected_nc_count_14d"],
                    "actual": live["effective_rejected_nc_count_14d"],
                }
            )
        if sorted(live["excluded_released_ncs"]) != sorted(k["expected_excluded_released_ncs"]):
            issues.append(
                {
                    "task_id": tid,
                    "type": "excluded_ncs_mismatch",
                    "expected": k["expected_excluded_released_ncs"],
                    "actual": live["excluded_released_ncs"],
                }
            )

    return {
        "checked_sandboxes": len(tasks),
        "issues_found": len(issues),
        "issues": issues,
        "verified_counts": verified_counts,
    }


def main() -> None:
    TASKS_DIR.mkdir(parents=True, exist_ok=True)
    SANDBOX_DIR.mkdir(parents=True, exist_ok=True)

    tasks, keys = build_tasks_and_keys()
    lake = ObservableLakeView(DEFAULT_RUN_DIR)

    # Verify source failure in Days 1-40 too
    sf = EXPERT_CORRECTION["source_failure"]
    source_check = _compute_snapshot_nc_stats(
        lake=lake,
        sku=sf["sku"],
        as_of=sf["as_of"],
        cutoff=sf["cutoff"],
        role="PROC_ENG",
    )
    if (
        source_check["raw_nc_count_14d"] != 3
        or source_check["effective_rejected_nc_count_14d"] != 2
        or source_check["excluded_released_ncs"] != [sf["released_nc"]]
        or source_check["rejected_ncs"] != sf["rejected_ncs"]
    ):
        raise RuntimeError(f"Source failure verification failed: {source_check}")

    sandbox_manifest: dict[str, Any] = {}
    for t in tasks:
        sb = SANDBOX_DIR / t["task_id"]
        meta = lake.export_sandbox(as_of=t["cutoff_date"], role=t["role"], sandbox_dir=sb)
        sandbox_manifest[t["task_id"]] = {
            "group": t["group"],
            "role": t["role"],
            "sku": t["sku"],
            "as_of_date": t["as_of_date"],
            "cutoff_date": t["cutoff_date"],
            "total_records": meta["record_count"],
            "files": meta["file_count"],
        }

    audit = preflight_audit(tasks, keys, lake=lake, sandbox_root=SANDBOX_DIR)

    (TASKS_DIR / "expert_correction.json").write_text(json.dumps(EXPERT_CORRECTION, indent=2) + "\n")
    (TASKS_DIR / "one_correction_tasks.jsonl").write_text("\n".join(json.dumps(t) for t in tasks) + "\n")
    (TASKS_DIR / "one_correction_answer_key.jsonl").write_text("\n".join(json.dumps(k) for k in keys) + "\n")

    manifest = {
        "version": "v3-track2-one-correction",
        "correction_id": EXPERT_CORRECTION["correction_id"],
        "source_run": str(DEFAULT_RUN_DIR),
        "total_tasks": len(tasks),
        "by_group": {
            "target_generalization": sum(1 for t in tasks if t["group"] == "target_generalization"),
            "regression_control": sum(1 for t in tasks if t["group"] == "regression_control"),
        },
        "source_failure_verified": source_check,
        "preflight_audit": audit,
        "sandboxes": sandbox_manifest,
    }
    (TASKS_DIR / "one_correction_manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")

    print(
        json.dumps(
            {
                "version": manifest["version"],
                "correction_id": manifest["correction_id"],
                "by_group": manifest["by_group"],
                "preflight_issues": audit["issues_found"],
                "issues": audit["issues"],
            },
            indent=2,
        )
    )
    if audit["issues_found"] > 0:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
