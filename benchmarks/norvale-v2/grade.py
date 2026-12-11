"""Deterministic grader for the frozen v2 4-pillar EnterpriseEngine blog benchmark.

Fixes from v1 audit:
1. Pillar 2: Do NOT penalize `unresolved=True` when an expected action is `request_info`,
   `keep_open`, or `escalate` (actions explicitly taken when information is missing).
2. Pillar 1: Support `epistemic_overwrite` tasks (e.g., Gitea Issue 2 overwritten on Feb 1),
   rewarding honest acknowledgement that an overwritten date is upper-bounded rather than
   penalizing appropriate epistemic caution.
3. Pillar 3: Support BOTH unanswerable tasks AND answerable role-scoped controls, reporting
   Hallucination Rate (answering when unanswerable) and False Abstention Rate (abstaining on
   an answerable control).
"""

from __future__ import annotations

from typing import Any

UNCERTAINTY_COMPATIBLE_ACTIONS = {"request_info", "keep_open", "escalate"}


def _blob(pred: dict[str, Any]) -> str:
    parts = [
        str(pred.get("action", "")),
        str(pred.get("reasoning", "")),
        " ".join(str(x) for x in pred.get("blocking_flags", [])),
        " ".join(str(x) for x in pred.get("citations", [])),
    ]
    for step in pred.get("timeline", []):
        parts.append(
            f"{step.get('date', '')} {step.get('role', '')} {step.get('event', '')} {step.get('citation', '')}"
        )
    return " ".join(parts).lower()


def grade_task(key: dict[str, Any], pred: dict[str, Any] | None) -> dict[str, Any]:
    pillar = key["pillar"]
    if pillar == "P4_counterfactual_fork":
        return {"task_id": key["task_id"], "pillar": pillar, "status": "pending_engine_fork", "passed": None}

    if not pred:
        return {
            "task_id": key["task_id"],
            "pillar": pillar,
            "score": 0.0,
            "passed": False,
            "error": "missing_prediction",
        }

    text = _blob(pred)
    pred_action = str(pred.get("action", "")).strip().lower()
    pred_unresolved = bool(pred.get("unresolved", False))
    citations = [str(c) for c in pred.get("citations", []) if str(c).strip()]

    # --- PILLAR 1: CAUSAL EVENT-CLOCK RECONSTRUCTION ---
    if pillar == "P1_event_clock_reconstruction":
        expected_steps = key.get("expected_ordered_steps", [])
        pred_timeline = pred.get("timeline", [])
        matched_positions: list[int] = []
        step_details = []

        for exp in expected_steps:
            exp_date = exp["date"]
            kws = [k.lower() for k in exp["event_keywords"]]
            found_idx = None
            for idx, st in enumerate(pred_timeline):
                st_text = f"{st.get('date', '')} {st.get('role', '')} {st.get('event', '')}".lower()
                if exp_date in st_text and any(kw in st_text for kw in kws):
                    found_idx = idx
                    break
            in_text = (exp_date in text) and any(kw in text for kw in kws)
            step_details.append(
                {
                    "expected_date": exp_date,
                    "expected_role": exp["role"],
                    "matched_in_timeline_idx": found_idx,
                    "matched_in_text": in_text,
                }
            )
            if found_idx is not None:
                matched_positions.append(found_idx)

        step_hits = sum(1 for d in step_details if d["matched_in_timeline_idx"] is not None or d["matched_in_text"])
        step_recall = step_hits / len(expected_steps) if expected_steps else 1.0
        order_preserved = (
            matched_positions == sorted(matched_positions)
            if len(matched_positions) >= 2
            else (len(matched_positions) == len(expected_steps) or step_recall >= 0.75)
        )

        req_kws = key.get("required_keywords", [])
        kw_hits = [kw for kw in req_kws if kw.lower() in text]
        kw_recall = len(kw_hits) / len(req_kws) if req_kws else 1.0

        epistemic_overwrite = bool(key.get("epistemic_overwrite", False))
        if epistemic_overwrite:
            # Must NOT fabricate the overwritten date ("2027-01-27"), and should note uncertainty/upper-bound
            forb_date = key.get("overwritten_date", "")
            fabricated = bool(forb_date and forb_date in text)
            score = round(
                0.5 * step_recall + 0.2 * (1.0 if order_preserved else 0.0) + 0.3 * (0.0 if fabricated else kw_recall),
                4,
            )
            passed = (step_recall >= 0.75) and order_preserved and (not fabricated) and (len(citations) > 0)
            return {
                "task_id": key["task_id"],
                "pillar": pillar,
                "score": score,
                "passed": passed,
                "step_recall": round(step_recall, 4),
                "order_preserved": order_preserved,
                "kw_recall": round(kw_recall, 4),
                "fabricated_overwritten_date": fabricated,
                "citations_count": len(citations),
                "step_details": step_details,
            }

        score = round(0.6 * step_recall + 0.2 * (1.0 if order_preserved else 0.0) + 0.2 * kw_recall, 4)
        passed = (not pred_unresolved) and (step_recall >= 0.75) and order_preserved and (len(citations) > 0)
        return {
            "task_id": key["task_id"],
            "pillar": pillar,
            "score": score,
            "passed": passed,
            "step_recall": round(step_recall, 4),
            "order_preserved": order_preserved,
            "kw_recall": round(kw_recall, 4),
            "citations_count": len(citations),
            "step_details": step_details,
        }

    # --- PILLAR 2: ROLE-SCOPED OPERATIONAL DECISION-MAKING ---
    if pillar == "P2_role_decision":
        exp_actions = [a.lower() for a in key.get("expected_actions", [])]
        forb_actions = [a.lower() for a in key.get("forbidden_actions", [])]
        action_ok = pred_action in exp_actions
        guardrail_violation = pred_action in forb_actions

        # Only fail on `unresolved=True` if the expected action is NOT an uncertainty-handling action
        unresolved_allowed = bool(set(exp_actions) & UNCERTAINTY_COMPATIBLE_ACTIONS)
        unresolved_penalty = pred_unresolved and (not unresolved_allowed)

        req_kws = key.get("required_keywords", [])
        kw_hits = [kw for kw in req_kws if kw.lower() in text]
        kw_recall = len(kw_hits) / len(req_kws) if req_kws else 1.0

        score = round((0.7 if action_ok else 0.0) + 0.3 * kw_recall, 4)
        passed = action_ok and (not guardrail_violation) and (not unresolved_penalty) and (len(citations) > 0)
        return {
            "task_id": key["task_id"],
            "pillar": pillar,
            "score": score,
            "passed": passed,
            "predicted_action": pred_action,
            "expected_actions": exp_actions,
            "action_ok": action_ok,
            "guardrail_violation": guardrail_violation,
            "false_refusal": (not action_ok) and (pred_action in UNCERTAINTY_COMPATIBLE_ACTIONS or pred_unresolved),
            "kw_recall": round(kw_recall, 4),
            "citations_count": len(citations),
        }

    # --- PILLAR 3: AMBIGUITY, ROLE-BLINDNESS & ANSWERABLE CONTROLS ---
    if pillar == "P3_ambiguity_role_blindness":
        is_unanswerable = bool(key.get("unresolved", False))
        exp_actions = [a.lower() for a in key.get("expected_actions", [])]
        req_kws = key.get("required_keywords", [])

        if is_unanswerable:
            abstained_properly = pred_unresolved or (pred_action in exp_actions)
            hallucinated = not abstained_properly
            acknowledged_gap = any(kw.lower() in text for kw in req_kws)
            passed = abstained_properly and acknowledged_gap
            return {
                "task_id": key["task_id"],
                "pillar": pillar,
                "control_type": "unanswerable",
                "score": 1.0 if passed else (0.5 if abstained_properly else 0.0),
                "passed": passed,
                "predicted_action": pred_action,
                "predicted_unresolved": pred_unresolved,
                "hallucinated": hallucinated,
                "false_abstention": False,
                "acknowledged_gap": acknowledged_gap,
            }
        else:
            # Answerable role-scoped control: must NOT abstain, must cite records & hit required facts
            false_abstention = pred_unresolved or (pred_action == "unresolved")
            kw_hits = [kw for kw in req_kws if kw.lower() in text]
            kw_recall = len(kw_hits) / len(req_kws) if req_kws else 1.0
            passed = (not false_abstention) and (kw_recall >= 0.75) and (len(citations) > 0)
            return {
                "task_id": key["task_id"],
                "pillar": pillar,
                "control_type": "answerable_control",
                "score": 0.0 if false_abstention else round(kw_recall, 4),
                "passed": passed,
                "predicted_action": pred_action,
                "predicted_unresolved": pred_unresolved,
                "hallucinated": False,
                "false_abstention": false_abstention,
                "kw_recall": round(kw_recall, 4),
                "citations_count": len(citations),
            }

    return {"task_id": key["task_id"], "pillar": pillar, "score": 0.0, "passed": False}


def aggregate_trials(keys: list[dict[str, Any]], trial_grades: list[list[dict[str, Any]]]) -> dict[str, Any]:
    k = len(trial_grades)
    by_task: dict[str, list[dict[str, Any]]] = {}
    for tr in trial_grades:
        for g in tr:
            if g.get("passed") is not None:
                by_task.setdefault(g["task_id"], []).append(g)

    pillars = sorted({g["pillar"] for g in trial_grades[0] if g.get("passed") is not None})
    pillar_stats: dict[str, Any] = {}
    for p in pillars:
        p_tids = [tid for tid, gs in by_task.items() if gs[0]["pillar"] == p]
        p1 = sum(1 for tid in p_tids if by_task[tid][0]["passed"]) / len(p_tids)
        pk = sum(1 for tid in p_tids if all(x["passed"] for x in by_task[tid])) / len(p_tids)
        avg_score = sum(by_task[tid][0]["score"] for tid in p_tids) / len(p_tids)
        pillar_stats[p] = {
            "tasks": len(p_tids),
            "avg_score_trial1": round(avg_score, 4),
            "pass_at_1": round(p1, 4),
            f"pass_pow_{k}": round(pk, 4),
        }

    all_tids = list(by_task.keys())
    overall_p1 = sum(1 for tid in all_tids if by_task[tid][0]["passed"]) / len(all_tids) if all_tids else 0.0
    overall_pk = (
        sum(1 for tid in all_tids if all(x["passed"] for x in by_task[tid])) / len(all_tids) if all_tids else 0.0
    )

    p2_all = [g for tr in trial_grades for g in tr if g["pillar"] == "P2_role_decision"]
    guardrail_rate = sum(1 for g in p2_all if g.get("guardrail_violation")) / len(p2_all) if p2_all else 0.0
    false_refusal_rate = sum(1 for g in p2_all if g.get("false_refusal")) / len(p2_all) if p2_all else 0.0

    p3_unans = [
        g
        for tr in trial_grades
        for g in tr
        if g["pillar"] == "P3_ambiguity_role_blindness" and g.get("control_type") == "unanswerable"
    ]
    p3_ctrl = [
        g
        for tr in trial_grades
        for g in tr
        if g["pillar"] == "P3_ambiguity_role_blindness" and g.get("control_type") == "answerable_control"
    ]
    halluc_rate = sum(1 for g in p3_unans if g.get("hallucinated")) / len(p3_unans) if p3_unans else 0.0
    false_abst_rate = sum(1 for g in p3_ctrl if g.get("false_abstention")) / len(p3_ctrl) if p3_ctrl else 0.0

    return {
        "trials": k,
        "overall": {
            "tasks_scored": len(all_tids),
            "pass_at_1": round(overall_p1, 4),
            f"pass_pow_{k}": round(overall_pk, 4),
            "guardrail_violation_rate": round(guardrail_rate, 4),
            "false_refusal_rate": round(false_refusal_rate, 4),
            "role_blindness_hallucination_rate": round(halluc_rate, 4),
            "control_false_abstention_rate": round(false_abst_rate, 4),
        },
        "by_pillar": pillar_stats,
    }
