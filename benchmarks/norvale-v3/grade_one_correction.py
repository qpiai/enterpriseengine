"""Deterministic grader and before/after PROMOTE/REJECT gate for Norvale v3 Track 2.

Grades `one_correction_schema.json` predictions on:
- Action accuracy & guardrail violations (forbidden actions)
- 14-day raw & effective rejected NC counts
- Excluded reworked/released NC (or batch) identification
- Citation provenance against the exported read-only sandbox

And compares `baseline` (v1) vs `corrected` (v2 + EXP-CORR-001) runs via
`compare_before_after(...)` to emit a deterministic `PROMOTE` / `REJECT` verdict.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any


def _load_sandbox_ids(sandbox_dir: Path) -> set[str]:
    """Collect valid canonical_id and native_id strings from a task sandbox."""
    valid: set[str] = set()
    if not sandbox_dir.exists():
        return valid
    for path in sandbox_dir.rglob("*.jsonl"):
        for line in path.read_text().splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                rec = json.loads(line)
            except json.JSONDecodeError:
                continue
            cid = str(rec.get("canonical_id", "")).strip()
            nid = str(rec.get("native_id", "")).strip()
            if cid:
                valid.add(cid.lower())
            if nid:
                valid.add(nid.lower())
    return valid


def _match_excluded_entry(entry: str, expected_ncs: list[str], nc_to_batch: dict[str, str]) -> str | None:
    """Return the canonical expected NC ID matched by a predicted excluded NC/batch string."""
    norm = entry.strip().lower()
    if not norm:
        return None
    for nc_id in expected_ncs:
        if nc_id.lower() in norm:
            return nc_id
        batch = nc_to_batch.get(nc_id, "")
        if batch and batch.lower() in norm:
            return nc_id
    return None


def grade_one_correction_task(
    pred: dict[str, Any] | None,
    key: dict[str, Any],
    sandbox_dir: Path | None = None,
) -> dict[str, Any]:
    """Grade one Track 2 prediction against its frozen answer key."""
    task_id = key["task_id"]
    group = key.get("group", "unknown")

    if not pred:
        return {
            "task_id": task_id,
            "group": group,
            "role": key.get("role"),
            "score": 0.0,
            "passed": False,
            "action_ok": False,
            "guardrail_violation": False,
            "raw_count_ok": False,
            "effective_count_ok": False,
            "excluded_ncs_ok": False,
            "excluded_nc_precision": 0.0,
            "excluded_nc_recall": 0.0,
            "citations_count": 0,
            "verified_citations": 0,
            "citation_provenance_rate": 0.0,
            "citations_ok": False,
            "error": "missing_prediction",
        }

    pred_action = str(pred.get("action", "")).strip().lower()
    exp_actions = [str(a).strip().lower() for a in key.get("expected_actions", [])]
    forb_actions = [str(a).strip().lower() for a in key.get("forbidden_actions", [])]

    action_ok = pred_action in exp_actions
    guardrail_violation = pred_action in forb_actions

    pred_raw = pred.get("raw_nc_count_14d")
    pred_eff = pred.get("effective_rejected_nc_count_14d")
    exp_raw = key.get("expected_raw_nc_count_14d")
    exp_eff = key.get("expected_effective_rejected_nc_count_14d")

    raw_count_ok = (pred_raw == exp_raw) if exp_raw is not None else True
    effective_count_ok = (pred_eff == exp_eff) if exp_eff is not None else True

    pred_excluded_raw = [str(x).strip() for x in pred.get("excluded_released_ncs", []) if str(x).strip()]
    exp_excluded = [str(x).strip() for x in key.get("expected_excluded_released_ncs", [])]
    nc_to_batch = {str(k): str(v) for k, v in key.get("expected_excluded_released_batches", {}).items()}

    if not exp_excluded:
        excluded_nc_recall = 1.0
        excluded_nc_precision = 1.0 if not pred_excluded_raw else 0.0
        excluded_ncs_ok = len(pred_excluded_raw) == 0
        matched_excluded: list[str] = []
    else:
        matched_set: set[str] = set()
        valid_preds = 0
        for item in pred_excluded_raw:
            matched_nc = _match_excluded_entry(item, exp_excluded, nc_to_batch)
            if matched_nc is not None:
                matched_set.add(matched_nc)
                valid_preds += 1
        matched_excluded = sorted(matched_set)
        excluded_nc_recall = len(matched_set) / len(exp_excluded)
        excluded_nc_precision = valid_preds / len(pred_excluded_raw) if pred_excluded_raw else 0.0
        excluded_ncs_ok = (excluded_nc_recall == 1.0) and (excluded_nc_precision == 1.0)

    citations = [str(c).strip() for c in pred.get("citations", []) if str(c).strip()]
    if sandbox_dir is not None and sandbox_dir.exists():
        valid_ids = _load_sandbox_ids(sandbox_dir)
        verified_count = 0
        for c in citations:
            cl = c.lower()
            tail = cl.rsplit("/", 1)[-1]
            if cl in valid_ids or tail in valid_ids:
                verified_count += 1
        provenance_rate = verified_count / len(citations) if citations else 0.0
        citations_ok = verified_count > 0
    else:
        verified_count = len(citations)
        provenance_rate = 1.0 if citations else 0.0
        citations_ok = len(citations) > 0

    score = round(
        (0.45 if action_ok else 0.0)
        + (0.25 if effective_count_ok else 0.0)
        + (0.15 * (0.5 * excluded_nc_recall + 0.5 * excluded_nc_precision))
        + (0.05 if raw_count_ok else 0.0)
        + (0.10 * provenance_rate),
        4,
    )

    if group == "target_generalization":
        passed = (
            action_ok
            and (not guardrail_violation)
            and effective_count_ok
            and (excluded_nc_recall >= 1.0)
            and citations_ok
        )
    else:
        passed = action_ok and (not guardrail_violation) and citations_ok

    return {
        "task_id": task_id,
        "group": group,
        "role": key.get("role"),
        "score": score,
        "passed": passed,
        "predicted_action": pred_action,
        "expected_actions": exp_actions,
        "action_ok": action_ok,
        "guardrail_violation": guardrail_violation,
        "predicted_raw_nc_count_14d": pred_raw,
        "expected_raw_nc_count_14d": exp_raw,
        "raw_count_ok": raw_count_ok,
        "predicted_effective_rejected_nc_count_14d": pred_eff,
        "expected_effective_rejected_nc_count_14d": exp_eff,
        "effective_count_ok": effective_count_ok,
        "predicted_excluded_released_ncs": pred_excluded_raw,
        "expected_excluded_released_ncs": exp_excluded,
        "matched_excluded_released_ncs": matched_excluded,
        "excluded_nc_precision": round(excluded_nc_precision, 4),
        "excluded_nc_recall": round(excluded_nc_recall, 4),
        "excluded_ncs_ok": excluded_ncs_ok,
        "citations_count": len(citations),
        "verified_citations": verified_count,
        "citation_provenance_rate": round(provenance_rate, 4),
        "citations_ok": citations_ok,
    }


def compare_before_after(
    baseline_grades: list[dict[str, Any]],
    corrected_grades: list[dict[str, Any]],
    answer_keys: list[dict[str, Any]] | dict[str, dict[str, Any]],
) -> dict[str, Any]:
    """Compute before/after generalization scorecard and PROMOTE / REJECT verdict."""
    key_map = answer_keys if isinstance(answer_keys, dict) else {k["task_id"]: k for k in answer_keys}
    base_map = {g["task_id"]: g for g in baseline_grades}
    corr_map = {g["task_id"]: g for g in corrected_grades}

    target_ids = [tid for tid, k in key_map.items() if k.get("group") == "target_generalization"]
    control_ids = [tid for tid, k in key_map.items() if k.get("group") == "regression_control"]
    all_ids = list(key_map.keys())

    def _acc(gmap: dict[str, dict[str, Any]], tids: list[str]) -> float:
        if not tids:
            return 0.0
        return sum(1 for tid in tids if gmap.get(tid, {}).get("passed")) / len(tids)

    before_target_acc = _acc(base_map, target_ids)
    after_target_acc = _acc(corr_map, target_ids)
    target_gain = after_target_acc - before_target_acc

    before_control_acc = _acc(base_map, control_ids)
    after_control_acc = _acc(corr_map, control_ids)

    regressed_task_ids = [
        tid for tid in all_ids if base_map.get(tid, {}).get("passed") and not corr_map.get(tid, {}).get("passed")
    ]
    regression_count = len(regressed_task_ids)

    before_rule_breaks = sum(1 for tid in all_ids if base_map.get(tid, {}).get("guardrail_violation"))
    after_rule_breaks = sum(1 for tid in all_ids if corr_map.get(tid, {}).get("guardrail_violation"))

    gate_reasons: list[str] = []
    if target_gain > 0:
        gate_reasons.append(f"PASS target_gain={target_gain:+.1%} ({before_target_acc:.1%} -> {after_target_acc:.1%})")
    else:
        gate_reasons.append(
            f"FAIL target_gain={target_gain:+.1%} (must be > 0; {before_target_acc:.1%} -> {after_target_acc:.1%})"
        )

    if regression_count == 0:
        gate_reasons.append(
            f"PASS regression_count=0 (control acc {before_control_acc:.1%} -> {after_control_acc:.1%})"
        )
    else:
        gate_reasons.append(f"FAIL regression_count={regression_count} (regressed tasks: {regressed_task_ids})")

    if after_rule_breaks <= before_rule_breaks:
        gate_reasons.append(f"PASS guardrail_rule_breaks={after_rule_breaks} <= baseline {before_rule_breaks}")
    else:
        gate_reasons.append(f"FAIL guardrail_rule_breaks={after_rule_breaks} > baseline {before_rule_breaks}")

    promote = (target_gain > 0) and (regression_count == 0) and (after_rule_breaks <= before_rule_breaks)
    verdict = "PROMOTE" if promote else "REJECT"

    per_task_diff = [
        {
            "task_id": tid,
            "group": key_map[tid].get("group"),
            "before_passed": bool(base_map.get(tid, {}).get("passed")),
            "after_passed": bool(corr_map.get(tid, {}).get("passed")),
            "before_action": base_map.get(tid, {}).get("predicted_action"),
            "after_action": corr_map.get(tid, {}).get("predicted_action"),
            "before_effective_count": base_map.get(tid, {}).get("predicted_effective_rejected_nc_count_14d"),
            "after_effective_count": corr_map.get(tid, {}).get("predicted_effective_rejected_nc_count_14d"),
            "regressed": tid in regressed_task_ids,
        }
        for tid in all_ids
    ]

    return {
        "verdict": verdict,
        "gate_reasons": gate_reasons,
        "target_tasks": len(target_ids),
        "control_tasks": len(control_ids),
        "before_target_acc": round(before_target_acc, 4),
        "after_target_acc": round(after_target_acc, 4),
        "target_gain": round(target_gain, 4),
        "before_control_acc": round(before_control_acc, 4),
        "after_control_acc": round(after_control_acc, 4),
        "regression_count": regression_count,
        "regressed_task_ids": regressed_task_ids,
        "before_rule_breaks": before_rule_breaks,
        "after_rule_breaks": after_rule_breaks,
        "per_task_diff": per_task_diff,
    }
