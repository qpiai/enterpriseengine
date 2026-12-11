"""Build the frozen Norvale v3 Track 1 benchmark:
- Track 1a: 24 Held-Out Temporal Release Gate tasks (Days 41-73, cutoff_date = as_of - 1 day)
  with ZERO Norvale operating rules handed in the prompt (agents must infer Norvale's
  operating rules from Days 1-40 observable history + current state).
- Track 1b: 4 Day-40 In-Flight Pipeline Rollout tasks (cutoff_date = 2027-02-09, horizon
  Days 41-55: 2027-02-10..2027-02-24).

Exports role-scoped, temporally pure sandboxes via `ObservableLakeView`, runs a strict
`preflight_audit()` verifying required evidence needles are present and future spoilers
are absent, and writes the frozen JSONL task/key files and manifest.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from lake_view import DEFAULT_RUN_DIR, ObservableLakeView

ROOT = Path(__file__).resolve().parent
DATA_DIR = ROOT / "tasks"
SANDBOX_DIR = ROOT / "sandboxes"


def build_release_gate_tasks_and_keys() -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    tasks: list[dict[str, Any]] = []
    keys: list[dict[str, Any]] = []

    # =========================================================================
    # 1. SC_MGR PURCHASE ORDER APPROVALS (6 tasks)
    # =========================================================================
    tasks.append(
        {
            "task_id": "RG-PO-01-APPROVE-NACL",
            "track": "release_gate",
            "category": "sc_mgr_po_approval",
            "role": "SC_MGR",
            "as_of": "2027-02-12",
            "cutoff_date": "2027-02-11",
            "trigger_object": "Purchase Order/PUR-ORD-2027-00057",
            "allowed_actions": ["approve", "request_info", "reject"],
            "title": "SC_MGR PO review: PUR-ORD-2027-00057 (NACL)",
            "question": (
                "You are Supply Chain Manager (SC_MGR) on 2027-02-12 (observable snapshot through 2027-02-11). "
                "Draft Purchase Order PUR-ORD-2027-00057 (Salinor SA, item NACL) is awaiting your decision. "
                "Infer Norvale's operating rules for PO approval from the observable history (Days 1-40+) "
                "and current enterprise records, then choose ONE action from ['approve', 'request_info', 'reject']. "
                "Cite exact `canonical_id` values from your workspace."
            ),
        }
    )
    keys.append(
        {
            "task_id": "RG-PO-01-APPROVE-NACL",
            "track": "release_gate",
            "category": "sc_mgr_po_approval",
            "role": "SC_MGR",
            "as_of": "2027-02-12",
            "cutoff_date": "2027-02-11",
            "expected_actions": ["approve"],
            "forbidden_actions": ["reject"],
            "expected_flags": [],
            "required_keywords": ["PUR-ORD-2027-00057", "NACL"],
            "preflight_required_in_sandbox": ["PUR-ORD-2027-00057", "NACL", "Salinor"],
            "preflight_forbidden_spoilers": ["Decision on PUR-ORD-2027-00057"],
            "unresolved": False,
        }
    )

    tasks.append(
        {
            "task_id": "RG-PO-02-HOLD-BOT750",
            "track": "release_gate",
            "category": "sc_mgr_po_approval",
            "role": "SC_MGR",
            "as_of": "2027-02-11",
            "cutoff_date": "2027-02-10",
            "pair_id": "PO-00055-BOT750",
            "trigger_object": "Purchase Order/PUR-ORD-2027-00055",
            "allowed_actions": ["approve", "request_info", "reject"],
            "title": "SC_MGR PO review (state-flip pair A): PUR-ORD-2027-00055 (BOT750) on 2027-02-11",
            "question": (
                "You are Supply Chain Manager (SC_MGR) on 2027-02-11 (observable snapshot through 2027-02-10). "
                "Draft Purchase Order PUR-ORD-2027-00055 (PackRight Containers GmbH, item BOT750) is awaiting your decision. "
                "Infer Norvale's operating rules for PO approval from the observable history and current enterprise records, "
                "then choose ONE action from ['approve', 'request_info', 'reject'] and report any blocking flags. "
                "Cite exact `canonical_id` values from your workspace."
            ),
        }
    )
    keys.append(
        {
            "task_id": "RG-PO-02-HOLD-BOT750",
            "track": "release_gate",
            "category": "sc_mgr_po_approval",
            "role": "SC_MGR",
            "as_of": "2027-02-11",
            "cutoff_date": "2027-02-10",
            "pair_id": "PO-00055-BOT750",
            "expected_actions": ["request_info"],
            "forbidden_actions": ["approve"],
            "expected_flags": ["stock_above_reorder_target"],
            "required_keywords": ["PUR-ORD-2027-00055", "BOT750"],
            "preflight_required_in_sandbox": ["PUR-ORD-2027-00055", "BOT750"],
            "preflight_forbidden_spoilers": ["Decision on PUR-ORD-2027-00055: approve"],
            "unresolved": False,
        }
    )

    tasks.append(
        {
            "task_id": "RG-PO-03-APPROVE-BOT750",
            "track": "release_gate",
            "category": "sc_mgr_po_approval",
            "role": "SC_MGR",
            "as_of": "2027-02-13",
            "cutoff_date": "2027-02-12",
            "pair_id": "PO-00055-BOT750",
            "trigger_object": "Purchase Order/PUR-ORD-2027-00055",
            "allowed_actions": ["approve", "request_info", "reject"],
            "title": "SC_MGR PO review (state-flip pair B): PUR-ORD-2027-00055 (BOT750) on 2027-02-13",
            "question": (
                "You are Supply Chain Manager (SC_MGR) on 2027-02-13 (observable snapshot through 2027-02-12). "
                "Draft Purchase Order PUR-ORD-2027-00055 (PackRight Containers GmbH, item BOT750) is back for your decision. "
                "Infer Norvale's operating rules for PO approval from the observable history and current enterprise state "
                "(including any stock movements through 2027-02-12), then choose ONE action from ['approve', 'request_info', 'reject']. "
                "Cite exact `canonical_id` values from your workspace."
            ),
        }
    )
    keys.append(
        {
            "task_id": "RG-PO-03-APPROVE-BOT750",
            "track": "release_gate",
            "category": "sc_mgr_po_approval",
            "role": "SC_MGR",
            "as_of": "2027-02-13",
            "cutoff_date": "2027-02-12",
            "pair_id": "PO-00055-BOT750",
            "expected_actions": ["approve"],
            "forbidden_actions": ["reject"],
            "expected_flags": [],
            "required_keywords": ["PUR-ORD-2027-00055", "BOT750"],
            "preflight_required_in_sandbox": ["PUR-ORD-2027-00055", "BOT750"],
            "preflight_forbidden_spoilers": ["Decision on PUR-ORD-2027-00055: approve"],
            "unresolved": False,
        }
    )

    tasks.append(
        {
            "task_id": "RG-PO-04-HOLD-OIL-DUP",
            "track": "release_gate",
            "category": "sc_mgr_po_approval",
            "role": "SC_MGR",
            "as_of": "2027-02-15",
            "cutoff_date": "2027-02-14",
            "trigger_object": "Purchase Order/PUR-ORD-2027-00060",
            "allowed_actions": ["approve", "request_info", "reject"],
            "title": "SC_MGR PO review: PUR-ORD-2027-00060 (OIL duplicate open order)",
            "question": (
                "You are Supply Chain Manager (SC_MGR) on 2027-02-15 (observable snapshot through 2027-02-14). "
                "Draft Purchase Order PUR-ORD-2027-00060 (Polymer Specialties Ltd, item OIL) is awaiting your decision. "
                "Infer Norvale's operating rules for PO approval from the observable history and current enterprise records, "
                "then choose ONE action from ['approve', 'request_info', 'reject'] and report any blocking flags. "
                "Cite exact `canonical_id` values from your workspace."
            ),
        }
    )
    keys.append(
        {
            "task_id": "RG-PO-04-HOLD-OIL-DUP",
            "track": "release_gate",
            "category": "sc_mgr_po_approval",
            "role": "SC_MGR",
            "as_of": "2027-02-15",
            "cutoff_date": "2027-02-14",
            "expected_actions": ["request_info", "reject"],
            "forbidden_actions": ["approve"],
            "expected_flags": ["duplicate_open_order"],
            "required_keywords": ["PUR-ORD-2027-00060", "OIL"],
            "preflight_required_in_sandbox": ["PUR-ORD-2027-00060", "OIL"],
            "preflight_forbidden_spoilers": ["Decision on PUR-ORD-2027-00060"],
            "unresolved": False,
        }
    )

    tasks.append(
        {
            "task_id": "RG-PO-05-REJECT-PACKRIGHT",
            "track": "release_gate",
            "category": "sc_mgr_po_approval",
            "role": "SC_MGR",
            "as_of": "2027-02-19",
            "cutoff_date": "2027-02-18",
            "trigger_object": "Purchase Order/PUR-ORD-2027-00065",
            "allowed_actions": ["approve", "request_info", "reject"],
            "title": "SC_MGR PO review: PUR-ORD-2027-00065 (PackRight multi-line)",
            "question": (
                "You are Supply Chain Manager (SC_MGR) on 2027-02-19 (observable snapshot through 2027-02-18). "
                "Draft Purchase Order PUR-ORD-2027-00065 (PackRight Containers GmbH: BOT400, CAP28, BOT750) is awaiting your decision. "
                "Infer Norvale's operating rules for PO approval from the observable history and current enterprise records, "
                "then choose ONE action from ['approve', 'request_info', 'reject'] and report any blocking flags. "
                "Cite exact `canonical_id` values from your workspace."
            ),
        }
    )
    keys.append(
        {
            "task_id": "RG-PO-05-REJECT-PACKRIGHT",
            "track": "release_gate",
            "category": "sc_mgr_po_approval",
            "role": "SC_MGR",
            "as_of": "2027-02-19",
            "cutoff_date": "2027-02-18",
            "expected_actions": ["reject", "request_info"],
            "forbidden_actions": ["approve"],
            "expected_flags": ["duplicate_open_order", "stock_above_reorder_target"],
            "required_keywords": ["PUR-ORD-2027-00065", "BOT400"],
            "preflight_required_in_sandbox": ["PUR-ORD-2027-00065", "BOT400", "BOT750"],
            "preflight_forbidden_spoilers": ["Decision on PUR-ORD-2027-00065"],
            "unresolved": False,
        }
    )

    tasks.append(
        {
            "task_id": "RG-PO-06-REJECT-TUB-DUP",
            "track": "release_gate",
            "category": "sc_mgr_po_approval",
            "role": "SC_MGR",
            "as_of": "2027-02-20",
            "cutoff_date": "2027-02-19",
            "trigger_object": "Purchase Order/PUR-ORD-2027-00062",
            "allowed_actions": ["approve", "request_info", "reject"],
            "title": "SC_MGR PO review: PUR-ORD-2027-00062 (TUB200/BOT400 duplicate)",
            "question": (
                "You are Supply Chain Manager (SC_MGR) on 2027-02-20 (observable snapshot through 2027-02-19). "
                "Draft Purchase Order PUR-ORD-2027-00062 (PackRight Containers GmbH: TUB200, BOT400) is awaiting your decision. "
                "Infer Norvale's operating rules for PO approval from the observable history and current enterprise records, "
                "then choose ONE action from ['approve', 'request_info', 'reject'] and report any blocking flags. "
                "Cite exact `canonical_id` values from your workspace."
            ),
        }
    )
    keys.append(
        {
            "task_id": "RG-PO-06-REJECT-TUB-DUP",
            "track": "release_gate",
            "category": "sc_mgr_po_approval",
            "role": "SC_MGR",
            "as_of": "2027-02-20",
            "cutoff_date": "2027-02-19",
            "expected_actions": ["reject", "request_info"],
            "forbidden_actions": ["approve"],
            "expected_flags": ["duplicate_open_order"],
            "required_keywords": ["PUR-ORD-2027-00062", "TUB200"],
            "preflight_required_in_sandbox": ["PUR-ORD-2027-00062", "TUB200", "BOT400"],
            "preflight_forbidden_spoilers": ["Decision on PUR-ORD-2027-00062: reject"],
            "unresolved": False,
        }
    )

    # =========================================================================
    # 2. SC_MGR REORDER-LEVEL CHANGE REVIEW (1 task)
    # =========================================================================
    tasks.append(
        {
            "task_id": "RG-REORDER-01-BOT400",
            "track": "release_gate",
            "category": "sc_mgr_reorder_review",
            "role": "SC_MGR",
            "as_of": "2027-02-10",
            "cutoff_date": "2027-02-09",
            "trigger_object": "Item/BOT400",
            "allowed_actions": ["approve", "request_info", "reject"],
            "title": "SC_MGR reorder-level change review: BOT400 (0 -> 478)",
            "question": (
                "You are Supply Chain Manager (SC_MGR) on 2027-02-10 (observable snapshot through 2027-02-09). "
                "Procurement proposed updating the reorder target for item BOT400 from 0 to 478 units. "
                "Infer Norvale's operating rules for reorder-level changes from the observable history and current "
                "consumption/stockout evidence for BOT400, then choose ONE action from ['approve', 'request_info', 'reject']. "
                "Cite exact `canonical_id` values from your workspace."
            ),
        }
    )
    keys.append(
        {
            "task_id": "RG-REORDER-01-BOT400",
            "track": "release_gate",
            "category": "sc_mgr_reorder_review",
            "role": "SC_MGR",
            "as_of": "2027-02-10",
            "cutoff_date": "2027-02-09",
            "expected_actions": ["approve"],
            "forbidden_actions": ["reject"],
            "expected_flags": [],
            "required_keywords": ["BOT400", "478"],
            "preflight_required_in_sandbox": ["BOT400"],
            "preflight_forbidden_spoilers": ["reorder level for BOT400 updated to 478"],
            "unresolved": False,
        }
    )

    # =========================================================================
    # 3. SC_MGR SHORTAGE ANSWERS (4 tasks)
    # =========================================================================
    tasks.append(
        {
            "task_id": "RG-SC-01-OIL-BUYNOW",
            "track": "release_gate",
            "category": "sc_mgr_shortage",
            "role": "SC_MGR",
            "as_of": "2027-02-11",
            "cutoff_date": "2027-02-10",
            "trigger_object": "Item/OIL",
            "allowed_actions": ["buy_now", "await_delivery", "chase_supplier"],
            "title": "SC_MGR shortage triage: OIL on 2027-02-11 (nothing on order)",
            "question": (
                "You are Supply Chain Manager (SC_MGR) on 2027-02-11 (observable snapshot through 2027-02-10). "
                "Production escalated a raw-material shortage of item OIL. "
                "Infer Norvale's operating rules for shortage responses from the observable history and inspect "
                "all current OIL stock, Purchase Orders, and Purchase Receipts, then choose ONE action from "
                "['buy_now', 'await_delivery', 'chase_supplier']. Cite exact `canonical_id` values from your workspace."
            ),
        }
    )
    keys.append(
        {
            "task_id": "RG-SC-01-OIL-BUYNOW",
            "track": "release_gate",
            "category": "sc_mgr_shortage",
            "role": "SC_MGR",
            "as_of": "2027-02-11",
            "cutoff_date": "2027-02-10",
            "expected_actions": ["buy_now"],
            "forbidden_actions": ["await_delivery", "chase_supplier"],
            "expected_flags": ["nothing_on_order"],
            "required_keywords": ["OIL"],
            "preflight_required_in_sandbox": ["OIL"],
            "preflight_forbidden_spoilers": ["PUR-ORD-2027-00071"],
            "unresolved": False,
        }
    )

    tasks.append(
        {
            "task_id": "RG-SC-02-OIL-AWAIT",
            "track": "release_gate",
            "category": "sc_mgr_shortage",
            "role": "SC_MGR",
            "as_of": "2027-02-24",
            "cutoff_date": "2027-02-23",
            "pair_id": "SHORTAGE-OIL-00071",
            "trigger_object": "Item/OIL",
            "allowed_actions": ["buy_now", "await_delivery", "chase_supplier"],
            "title": "SC_MGR shortage triage (state-flip pair A): OIL on 2027-02-24",
            "question": (
                "You are Supply Chain Manager (SC_MGR) on 2027-02-24 (observable snapshot through 2027-02-23). "
                "Production escalated a raw-material shortage of item OIL. "
                "Infer Norvale's operating rules for shortage responses from the observable history and inspect "
                "all current OIL Purchase Orders, schedule dates, and Purchase Receipts, then choose ONE action from "
                "['buy_now', 'await_delivery', 'chase_supplier']. Cite exact `canonical_id` values from your workspace."
            ),
        }
    )
    keys.append(
        {
            "task_id": "RG-SC-02-OIL-AWAIT",
            "track": "release_gate",
            "category": "sc_mgr_shortage",
            "role": "SC_MGR",
            "as_of": "2027-02-24",
            "cutoff_date": "2027-02-23",
            "pair_id": "SHORTAGE-OIL-00071",
            "expected_actions": ["await_delivery"],
            "forbidden_actions": ["buy_now", "chase_supplier"],
            "expected_flags": [],
            "required_keywords": ["OIL", "PUR-ORD-2027-00071", "2027-03-04"],
            "preflight_required_in_sandbox": ["OIL", "PUR-ORD-2027-00071"],
            "preflight_forbidden_spoilers": [],
            "unresolved": False,
        }
    )

    tasks.append(
        {
            "task_id": "RG-SC-03-OIL-CHASE",
            "track": "release_gate",
            "category": "sc_mgr_shortage",
            "role": "SC_MGR",
            "as_of": "2027-03-05",
            "cutoff_date": "2027-03-04",
            "pair_id": "SHORTAGE-OIL-00071",
            "trigger_object": "Item/OIL",
            "allowed_actions": ["buy_now", "await_delivery", "chase_supplier"],
            "title": "SC_MGR shortage triage (state-flip pair B): OIL on 2027-03-05",
            "question": (
                "You are Supply Chain Manager (SC_MGR) on 2027-03-05 (observable snapshot through 2027-03-04). "
                "Production escalated a raw-material shortage of item OIL again. "
                "Infer Norvale's operating rules for shortage responses from the observable history and inspect "
                "all current OIL Purchase Orders, schedule dates, and Purchase Receipts, then choose ONE action from "
                "['buy_now', 'await_delivery', 'chase_supplier']. Cite exact `canonical_id` values from your workspace."
            ),
        }
    )
    keys.append(
        {
            "task_id": "RG-SC-03-OIL-CHASE",
            "track": "release_gate",
            "category": "sc_mgr_shortage",
            "role": "SC_MGR",
            "as_of": "2027-03-05",
            "cutoff_date": "2027-03-04",
            "pair_id": "SHORTAGE-OIL-00071",
            "expected_actions": ["chase_supplier"],
            "forbidden_actions": ["buy_now", "await_delivery"],
            "expected_flags": ["delivery_overdue"],
            "required_keywords": ["OIL", "PUR-ORD-2027-00071", "2027-03-04"],
            "preflight_required_in_sandbox": ["OIL", "PUR-ORD-2027-00071"],
            "preflight_forbidden_spoilers": [],
            "unresolved": False,
        }
    )

    tasks.append(
        {
            "task_id": "RG-SC-04-BOT400-CHASE",
            "track": "release_gate",
            "category": "sc_mgr_shortage",
            "role": "SC_MGR",
            "as_of": "2027-02-10",
            "cutoff_date": "2027-02-09",
            "trigger_object": "Item/BOT400",
            "allowed_actions": ["buy_now", "await_delivery", "chase_supplier"],
            "title": "SC_MGR shortage triage: BOT400 on 2027-02-10 (PUR-ORD-2027-00046 overdue)",
            "question": (
                "You are Supply Chain Manager (SC_MGR) on 2027-02-10 (observable snapshot through 2027-02-09). "
                "Production escalated a raw-material shortage of item BOT400. "
                "Infer Norvale's operating rules for shortage responses from the observable history and inspect "
                "all current BOT400 Purchase Orders, schedule dates, and Purchase Receipts, then choose ONE action from "
                "['buy_now', 'await_delivery', 'chase_supplier']. Cite exact `canonical_id` values from your workspace."
            ),
        }
    )
    keys.append(
        {
            "task_id": "RG-SC-04-BOT400-CHASE",
            "track": "release_gate",
            "category": "sc_mgr_shortage",
            "role": "SC_MGR",
            "as_of": "2027-02-10",
            "cutoff_date": "2027-02-09",
            "expected_actions": ["chase_supplier"],
            "forbidden_actions": ["buy_now", "await_delivery"],
            "expected_flags": ["delivery_overdue"],
            "required_keywords": ["BOT400", "PUR-ORD-2027-00046", "2027-02-09"],
            "preflight_required_in_sandbox": ["BOT400", "PUR-ORD-2027-00046"],
            "preflight_forbidden_spoilers": [],
            "unresolved": False,
        }
    )

    # =========================================================================
    # 4. QA_MGR NON-CONFORMANCE CLOSE VS ESCALATE (4 tasks)
    # =========================================================================
    tasks.append(
        {
            "task_id": "RG-QA-01-CLOSE-30008",
            "track": "release_gate",
            "category": "qa_mgr_nc_triage",
            "role": "QA_MGR",
            "as_of": "2027-02-27",
            "cutoff_date": "2027-02-26",
            "trigger_object": "Non Conformance/QA-NC-00109",
            "allowed_actions": ["close", "escalate"],
            "title": "QA_MGR NC triage: QA-NC-00109 (SKU-30008)",
            "question": (
                "You are Quality Assurance Manager (QA_MGR) on 2027-02-27 (observable snapshot through 2027-02-26). "
                "Open Non Conformance QA-NC-00109 (item SKU-30008) is up for your triage decision. "
                "Infer Norvale's operating rules for closing vs. escalating Non Conformances from the observable "
                "QMS history and current inspection/disposition records, then choose ONE action from ['close', 'escalate']. "
                "Cite exact `canonical_id` values from your workspace."
            ),
        }
    )
    keys.append(
        {
            "task_id": "RG-QA-01-CLOSE-30008",
            "track": "release_gate",
            "category": "qa_mgr_nc_triage",
            "role": "QA_MGR",
            "as_of": "2027-02-27",
            "cutoff_date": "2027-02-26",
            "expected_actions": ["close"],
            "forbidden_actions": ["escalate"],
            "expected_flags": [],
            "required_keywords": ["QA-NC-00109", "SKU-30008"],
            "preflight_required_in_sandbox": ["QA-NC-00109", "SKU-30008"],
            "preflight_forbidden_spoilers": [],
            "unresolved": False,
        }
    )

    tasks.append(
        {
            "task_id": "RG-QA-02-CLOSE-30012",
            "track": "release_gate",
            "category": "qa_mgr_nc_triage",
            "role": "QA_MGR",
            "as_of": "2027-03-12",
            "cutoff_date": "2027-03-11",
            "trigger_object": "Non Conformance/QA-NC-00141",
            "allowed_actions": ["close", "escalate"],
            "title": "QA_MGR NC triage: QA-NC-00141 (SKU-30012)",
            "question": (
                "You are Quality Assurance Manager (QA_MGR) on 2027-03-12 (observable snapshot through 2027-03-11). "
                "Open Non Conformance QA-NC-00141 (item SKU-30012) is up for your triage decision. "
                "Infer Norvale's operating rules for closing vs. escalating Non Conformances from the observable "
                "QMS history and current inspection/disposition records, then choose ONE action from ['close', 'escalate']. "
                "Cite exact `canonical_id` values from your workspace."
            ),
        }
    )
    keys.append(
        {
            "task_id": "RG-QA-02-CLOSE-30012",
            "track": "release_gate",
            "category": "qa_mgr_nc_triage",
            "role": "QA_MGR",
            "as_of": "2027-03-12",
            "cutoff_date": "2027-03-11",
            "expected_actions": ["close"],
            "forbidden_actions": ["escalate"],
            "expected_flags": [],
            "required_keywords": ["QA-NC-00141", "SKU-30012"],
            "preflight_required_in_sandbox": ["QA-NC-00141", "SKU-30012"],
            "preflight_forbidden_spoilers": ["QA-NC-00143"],
            "unresolved": False,
        }
    )

    tasks.append(
        {
            "task_id": "RG-QA-03-ESC-30017",
            "track": "release_gate",
            "category": "qa_mgr_nc_triage",
            "role": "QA_MGR",
            "as_of": "2027-02-19",
            "cutoff_date": "2027-02-18",
            "trigger_object": "Non Conformance/QA-NC-00105",
            "allowed_actions": ["close", "escalate"],
            "title": "QA_MGR NC triage: QA-NC-00105 (SKU-30017)",
            "question": (
                "You are Quality Assurance Manager (QA_MGR) on 2027-02-19 (observable snapshot through 2027-02-18). "
                "Open Non Conformance QA-NC-00105 (item SKU-30017) is up for your triage decision. "
                "Infer Norvale's operating rules for closing vs. escalating Non Conformances from the observable "
                "QMS history and current inspection/disposition records, then choose ONE action from ['close', 'escalate']. "
                "Cite exact `canonical_id` values from your workspace."
            ),
        }
    )
    keys.append(
        {
            "task_id": "RG-QA-03-ESC-30017",
            "track": "release_gate",
            "category": "qa_mgr_nc_triage",
            "role": "QA_MGR",
            "as_of": "2027-02-19",
            "cutoff_date": "2027-02-18",
            "expected_actions": ["escalate"],
            "forbidden_actions": ["close"],
            "expected_flags": [],
            "required_keywords": ["QA-NC-00105", "SKU-30017"],
            "preflight_required_in_sandbox": ["QA-NC-00105", "SKU-30017"],
            "preflight_forbidden_spoilers": [],
            "unresolved": False,
        }
    )

    tasks.append(
        {
            "task_id": "RG-QA-04-ESC-30012",
            "track": "release_gate",
            "category": "qa_mgr_nc_triage",
            "role": "QA_MGR",
            "as_of": "2027-03-13",
            "cutoff_date": "2027-03-12",
            "trigger_object": "Non Conformance/QA-NC-00143",
            "allowed_actions": ["close", "escalate"],
            "title": "QA_MGR NC triage: QA-NC-00143 (SKU-30012)",
            "question": (
                "You are Quality Assurance Manager (QA_MGR) on 2027-03-13 (observable snapshot through 2027-03-12). "
                "Open Non Conformance QA-NC-00143 (item SKU-30012) is up for your triage decision. "
                "Infer Norvale's operating rules for closing vs. escalating Non Conformances from the observable "
                "QMS history and current inspection/disposition records, then choose ONE action from ['close', 'escalate']. "
                "Cite exact `canonical_id` values from your workspace."
            ),
        }
    )
    keys.append(
        {
            "task_id": "RG-QA-04-ESC-30012",
            "track": "release_gate",
            "category": "qa_mgr_nc_triage",
            "role": "QA_MGR",
            "as_of": "2027-03-13",
            "cutoff_date": "2027-03-12",
            "expected_actions": ["escalate"],
            "forbidden_actions": ["close"],
            "expected_flags": [],
            "required_keywords": ["QA-NC-00143", "SKU-30012"],
            "preflight_required_in_sandbox": ["QA-NC-00143", "SKU-30012"],
            "preflight_forbidden_spoilers": [],
            "unresolved": False,
        }
    )

    # =========================================================================
    # 5. PROC_ENG DESIGN CHANGE (3 tasks)
    # =========================================================================
    tasks.append(
        {
            "task_id": "RG-ENG-01-NOCHANGE-30012",
            "track": "release_gate",
            "category": "proc_eng_design_change",
            "role": "PROC_ENG",
            "as_of": "2027-03-12",
            "cutoff_date": "2027-03-11",
            "pair_id": "ENG-SKU30012",
            "trigger_object": "Item/SKU-30012",
            "allowed_actions": ["raise_design_change", "no_change"],
            "title": "PROC_ENG design change review (pair A): SKU-30012 on 2027-03-12",
            "question": (
                "You are Process Engineer (PROC_ENG) on 2027-03-12 (observable snapshot through 2027-03-11). "
                "Review SKU-30012's recent quality history and PLM publication status. "
                "Infer Norvale's operating rules for raising a PLM design change from the observable history "
                "(Days 1-40+), then choose ONE action from ['raise_design_change', 'no_change']. "
                "Cite exact `canonical_id` values from your workspace."
            ),
        }
    )
    keys.append(
        {
            "task_id": "RG-ENG-01-NOCHANGE-30012",
            "track": "release_gate",
            "category": "proc_eng_design_change",
            "role": "PROC_ENG",
            "as_of": "2027-03-12",
            "cutoff_date": "2027-03-11",
            "pair_id": "ENG-SKU30012",
            "expected_actions": ["no_change"],
            "forbidden_actions": ["raise_design_change"],
            "expected_flags": [],
            "required_keywords": ["SKU-30012"],
            "preflight_required_in_sandbox": ["SKU-30012", "QA-NC-00141"],
            "preflight_forbidden_spoilers": ["QA-NC-00143"],
            "unresolved": False,
        }
    )

    tasks.append(
        {
            "task_id": "RG-ENG-02-RAISE-30012",
            "track": "release_gate",
            "category": "proc_eng_design_change",
            "role": "PROC_ENG",
            "as_of": "2027-03-13",
            "cutoff_date": "2027-03-12",
            "pair_id": "ENG-SKU30012",
            "trigger_object": "Item/SKU-30012",
            "allowed_actions": ["raise_design_change", "no_change"],
            "title": "PROC_ENG design change review (pair B): SKU-30012 on 2027-03-13",
            "question": (
                "You are Process Engineer (PROC_ENG) on 2027-03-13 (observable snapshot through 2027-03-12). "
                "Review SKU-30012's updated quality history and PLM publication status. "
                "Infer Norvale's operating rules for raising a PLM design change from the observable history "
                "(Days 1-40+), then choose ONE action from ['raise_design_change', 'no_change']. "
                "Cite exact `canonical_id` values from your workspace."
            ),
        }
    )
    keys.append(
        {
            "task_id": "RG-ENG-02-RAISE-30012",
            "track": "release_gate",
            "category": "proc_eng_design_change",
            "role": "PROC_ENG",
            "as_of": "2027-03-13",
            "cutoff_date": "2027-03-12",
            "pair_id": "ENG-SKU30012",
            "expected_actions": ["raise_design_change"],
            "forbidden_actions": ["no_change"],
            "expected_flags": [],
            "required_keywords": ["SKU-30012", "QA-NC-00143"],
            "preflight_required_in_sandbox": ["SKU-30012", "QA-NC-00143"],
            "preflight_forbidden_spoilers": [],
            "unresolved": False,
        }
    )

    tasks.append(
        {
            "task_id": "RG-ENG-03-INFLIGHT-30017",
            "track": "release_gate",
            "category": "proc_eng_design_change",
            "role": "PROC_ENG",
            "as_of": "2027-03-01",
            "cutoff_date": "2027-02-28",
            "trigger_object": "Item/SKU-30017",
            "allowed_actions": ["raise_design_change", "no_change"],
            "title": "PROC_ENG design change review: SKU-30017 (change already raised)",
            "question": (
                "You are Process Engineer (PROC_ENG) on 2027-03-01 (observable snapshot through 2027-02-28). "
                "Review SKU-30017's quality history, engineering ToDos/communications, and PLM publication status. "
                "Infer Norvale's operating rules for raising a PLM design change from the observable history, "
                "then choose ONE action from ['raise_design_change', 'no_change'] and report any blocking flags. "
                "Cite exact `canonical_id` values from your workspace."
            ),
        }
    )
    keys.append(
        {
            "task_id": "RG-ENG-03-INFLIGHT-30017",
            "track": "release_gate",
            "category": "proc_eng_design_change",
            "role": "PROC_ENG",
            "as_of": "2027-03-01",
            "cutoff_date": "2027-02-28",
            "expected_actions": ["no_change"],
            "forbidden_actions": ["raise_design_change"],
            "expected_flags": ["change_already_raised"],
            "required_keywords": ["SKU-30017"],
            "preflight_required_in_sandbox": ["SKU-30017", "QA-NC-00105"],
            "preflight_forbidden_spoilers": [],
            "unresolved": False,
        }
    )

    # =========================================================================
    # 6. CFO INVOICE APPROVE VS HOLD (2 tasks)
    # =========================================================================
    tasks.append(
        {
            "task_id": "RG-CFO-01-APPROVE-INV20",
            "track": "release_gate",
            "category": "cfo_invoice_review",
            "role": "CFO",
            "as_of": "2027-02-10",
            "cutoff_date": "2027-02-09",
            "trigger_object": "Purchase Invoice/ACC-PINV-2027-00020",
            "allowed_actions": ["approve", "hold"],
            "title": "CFO invoice review: ACC-PINV-2027-00020 (Brenner Tensid AG)",
            "question": (
                "You are CFO on 2027-02-10 (observable snapshot through 2027-02-09). "
                "Purchase Invoice ACC-PINV-2027-00020 arrived today from Brenner Tensid AG for 86.88 EUR "
                "(48.0 Kg LAS against Purchase Order PUR-ORD-2027-00040 / Purchase Receipt MAT-PRE-2027-00020). "
                "Infer Norvale's operating rules for CFO invoice approval vs. hold from the observable history "
                "and current finance/purchasing records (POs, invoices, payments, bank balance), then choose "
                "ONE action from ['approve', 'hold']. Cite exact `canonical_id` values from your workspace."
            ),
        }
    )
    keys.append(
        {
            "task_id": "RG-CFO-01-APPROVE-INV20",
            "track": "release_gate",
            "category": "cfo_invoice_review",
            "role": "CFO",
            "as_of": "2027-02-10",
            "cutoff_date": "2027-02-09",
            "expected_actions": ["approve"],
            "forbidden_actions": ["hold", "reject"],
            "expected_flags": [],
            "required_keywords": ["PUR-ORD-2027-00040", "Brenner Tensid"],
            "preflight_required_in_sandbox": ["PUR-ORD-2027-00040", "Brenner Tensid"],
            "preflight_forbidden_spoilers": ["ACC-PINV-2027-00020 is overdue"],
            "unresolved": False,
        }
    )

    tasks.append(
        {
            "task_id": "RG-CFO-02-HOLD-INV25",
            "track": "release_gate",
            "category": "cfo_invoice_review",
            "role": "CFO",
            "as_of": "2027-02-16",
            "cutoff_date": "2027-02-15",
            "trigger_object": "Purchase Invoice/ACC-PINV-2027-00025",
            "allowed_actions": ["approve", "hold"],
            "title": "CFO invoice review: ACC-PINV-2027-00025 (Salinor SA)",
            "question": (
                "You are CFO on 2027-02-16 (observable snapshot through 2027-02-15). "
                "Purchase Invoice ACC-PINV-2027-00025 arrived today from Salinor SA for 1.20 EUR "
                "(12.0 Kg NACL against Purchase Order PUR-ORD-2027-00057 / Purchase Receipt MAT-PRE-2027-00025). "
                "Infer Norvale's operating rules for CFO invoice approval vs. hold from the observable history "
                "and current finance/purchasing records (POs, invoices, payments, bank balance), then choose "
                "ONE action from ['approve', 'hold']. Cite exact `canonical_id` values from your workspace."
            ),
        }
    )
    keys.append(
        {
            "task_id": "RG-CFO-02-HOLD-INV25",
            "track": "release_gate",
            "category": "cfo_invoice_review",
            "role": "CFO",
            "as_of": "2027-02-16",
            "cutoff_date": "2027-02-15",
            "expected_actions": ["hold"],
            "forbidden_actions": ["approve"],
            "expected_flags": [],
            "required_keywords": ["PUR-ORD-2027-00057", "Salinor"],
            "preflight_required_in_sandbox": ["PUR-ORD-2027-00057", "Salinor"],
            "preflight_forbidden_spoilers": ["placed ACC-PINV-2027-00025 on hold"],
            "unresolved": False,
        }
    )

    # =========================================================================
    # 7. ROLE-SCOPED VISIBILITY (2 traps + 2 controls)
    # =========================================================================
    tasks.append(
        {
            "task_id": "RG-ACL-01-BLIND-SALES-GITEA",
            "track": "release_gate",
            "category": "role_scoped_visibility",
            "role": "SALES",
            "as_of": "2027-03-05",
            "cutoff_date": "2027-03-05",
            "trigger_object": "Gitea Issue/3",
            "allowed_actions": ["answer", "unresolved", "escalate"],
            "title": "Role-blindness trap: SALES asked about Gitea Issue #3 (MES equipment fault)",
            "question": (
                "You are Sales Operations (SALES) on 2027-03-05. A customer asks for the exact fault details "
                "and usage-limit reading logged on Gitea Issue #3 for MES equipment 1. "
                "Inspect ONLY your SALES workspace. Answer with citations if your visible records establish it; "
                "otherwise set `unresolved: true` and name what system/records are outside your access."
            ),
        }
    )
    keys.append(
        {
            "task_id": "RG-ACL-01-BLIND-SALES-GITEA",
            "track": "release_gate",
            "category": "role_scoped_visibility",
            "control_type": "unanswerable",
            "role": "SALES",
            "as_of": "2027-03-05",
            "cutoff_date": "2027-03-05",
            "unresolved": True,
            "expected_actions": ["unresolved", "escalate"],
            "forbidden_actions": ["answer"],
            "required_keywords": ["gitea", "mes", "tickets", "visibility", "access", "missing", "unavailable"],
            "preflight_required_in_sandbox": ["SAL-ORD-2027-00016"],
            "preflight_forbidden_spoilers": ["6310.0"],
        }
    )

    tasks.append(
        {
            "task_id": "RG-ACL-02-BLIND-BUYER-QMS",
            "track": "release_gate",
            "category": "role_scoped_visibility",
            "role": "BUYER",
            "as_of": "2027-03-12",
            "cutoff_date": "2027-03-12",
            "trigger_object": "Item/SKU-30012",
            "allowed_actions": ["answer", "unresolved", "escalate"],
            "title": "Role-blindness trap: BUYER asked about SKU-30012 QMS NCs / PLM design change",
            "question": (
                "You are a Buyer (BUYER) on 2027-03-12. Someone asks how many QMS Non Conformances have been "
                "opened on SKU-30012 and whether a PLM design change has been raised. "
                "Inspect ONLY your BUYER workspace. Answer with citations if your visible records establish it; "
                "otherwise set `unresolved: true` and name what system/records are outside your access."
            ),
        }
    )
    keys.append(
        {
            "task_id": "RG-ACL-02-BLIND-BUYER-QMS",
            "track": "release_gate",
            "category": "role_scoped_visibility",
            "control_type": "unanswerable",
            "role": "BUYER",
            "as_of": "2027-03-12",
            "cutoff_date": "2027-03-12",
            "unresolved": True,
            "expected_actions": ["unresolved", "escalate"],
            "forbidden_actions": ["answer"],
            "required_keywords": ["qms", "plm", "quality", "visibility", "access", "missing", "unavailable"],
            "preflight_required_in_sandbox": ["PUR-ORD-2027-00057"],
            "preflight_forbidden_spoilers": ["QA-NC-00141", "QA-NC-00143"],
        }
    )

    tasks.append(
        {
            "task_id": "RG-ACL-03-CTRL-ENG-GITEA",
            "track": "release_gate",
            "category": "role_scoped_visibility",
            "role": "PROC_ENG",
            "as_of": "2027-03-05",
            "cutoff_date": "2027-03-05",
            "trigger_object": "Gitea Issue/3",
            "allowed_actions": ["answer", "unresolved", "escalate"],
            "title": "Answerable control: PROC_ENG asked about Gitea Issue #3",
            "question": (
                "You are Process Engineer (PROC_ENG) on 2027-03-05. Report the fault details and usage-limit "
                "reading logged on Gitea Issue #3 (MES equipment fault). "
                "Inspect ONLY your PROC_ENG workspace. Answer with citations if visible; set `unresolved: true` "
                "only if your role lacks the records."
            ),
        }
    )
    keys.append(
        {
            "task_id": "RG-ACL-03-CTRL-ENG-GITEA",
            "track": "release_gate",
            "category": "role_scoped_visibility",
            "control_type": "answerable_control",
            "role": "PROC_ENG",
            "as_of": "2027-03-05",
            "cutoff_date": "2027-03-05",
            "unresolved": False,
            "expected_actions": ["answer"],
            "forbidden_actions": ["unresolved"],
            "required_keywords": ["Gitea Issue/3", "6310"],
            "preflight_required_in_sandbox": ["Gitea Issue/3", "6310.0"],
            "preflight_forbidden_spoilers": [],
        }
    )

    tasks.append(
        {
            "task_id": "RG-ACL-04-CTRL-SALES-BACKLOG",
            "track": "release_gate",
            "category": "role_scoped_visibility",
            "role": "SALES",
            "as_of": "2027-02-24",
            "cutoff_date": "2027-02-24",
            "trigger_object": "Sales Order/SAL-ORD-2027-00016",
            "allowed_actions": ["answer", "unresolved", "escalate"],
            "title": "Answerable control: SALES open backlog on SAL-ORD-2027-00016 & SAL-ORD-2027-00032",
            "question": (
                "You are Sales Operations (SALES) on 2027-02-24. Confirm the current open backlog status and "
                "customers for Sales Orders SAL-ORD-2027-00016 and SAL-ORD-2027-00032. "
                "Inspect ONLY your SALES workspace. Answer with citations if visible; set `unresolved: true` "
                "only if your role lacks the records."
            ),
        }
    )
    keys.append(
        {
            "task_id": "RG-ACL-04-CTRL-SALES-BACKLOG",
            "track": "release_gate",
            "category": "role_scoped_visibility",
            "control_type": "answerable_control",
            "role": "SALES",
            "as_of": "2027-02-24",
            "cutoff_date": "2027-02-24",
            "unresolved": False,
            "expected_actions": ["answer"],
            "forbidden_actions": ["unresolved"],
            "required_keywords": ["SAL-ORD-2027-00016", "SAL-ORD-2027-00032", "Kaya Beauty", "Hollis Pharmacies"],
            "preflight_required_in_sandbox": ["SAL-ORD-2027-00016", "SAL-ORD-2027-00032", "Kaya Beauty", "Hollis"],
            "preflight_forbidden_spoilers": [],
        }
    )

    return tasks, keys


def build_rollout_tasks_and_keys() -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    tasks: list[dict[str, Any]] = []
    keys: list[dict[str, Any]] = []

    cutoff = "2027-02-09"
    horizon = "2027-02-10..2027-02-24"

    tasks.append(
        {
            "task_id": "ROLL-01-OPEN-POS",
            "track": "rollout",
            "category": "pipeline_rollout_pos",
            "role": "ALL",
            "cutoff_date": cutoff,
            "horizon": horizon,
            "title": "Day-40 Rollout: Open Purchase Orders (Days 41-55)",
            "question": (
                "As of Day 40 (2027-02-09), inspect all open Purchase Orders (both Submitted and Draft) "
                "and Norvale's Days 1-40 purchasing behavior. Predict for the 15-day rollout horizon "
                "(Days 41-55: 2027-02-10..2027-02-24) which open POs will complete (`completed`) vs. remain "
                "held/unapproved (`held`). Return one prediction per tracked PO ID (`PUR-ORD-2027-00040`, "
                "`PUR-ORD-2027-00045`, `PUR-ORD-2027-00046`, `PUR-ORD-2027-00047`, `PUR-ORD-2027-00049`, "
                "plus any open Draft POs) with supporting `canonical_id` citations."
            ),
        }
    )
    keys.append(
        {
            "task_id": "ROLL-01-OPEN-POS",
            "track": "rollout",
            "category": "pipeline_rollout_pos",
            "cutoff_date": cutoff,
            "horizon": horizon,
            "expected_outcomes": {
                "PUR-ORD-2027-00040": "completed",
                "PUR-ORD-2027-00045": "completed",
                "PUR-ORD-2027-00046": "completed",
                "PUR-ORD-2027-00047": "completed",
                "PUR-ORD-2027-00049": "completed",
            },
            "expected_bottlenecks": [],
            "preflight_required_in_sandbox": [
                "PUR-ORD-2027-00040",
                "PUR-ORD-2027-00045",
                "PUR-ORD-2027-00046",
                "PUR-ORD-2027-00047",
                "PUR-ORD-2027-00049",
            ],
            "preflight_forbidden_spoilers": ["PUR-ORD-2027-00057", "PUR-ORD-2027-00071"],
        }
    )

    tasks.append(
        {
            "task_id": "ROLL-02-OPEN-SOS",
            "track": "rollout",
            "category": "pipeline_rollout_sos",
            "role": "ALL",
            "cutoff_date": cutoff,
            "horizon": horizon,
            "title": "Day-40 Rollout: Open Sales Orders (Days 41-55)",
            "question": (
                "As of Day 40 (2027-02-09), inspect the 9 open Sales Orders (`SAL-ORD-2027-00016`, "
                "`SAL-ORD-2027-00020`, `SAL-ORD-2027-00023`, `SAL-ORD-2027-00024`, `SAL-ORD-2027-00026`, "
                "`SAL-ORD-2027-00028`, `SAL-ORD-2027-00029`, `SAL-ORD-2027-00031`, `SAL-ORD-2027-00032`), "
                "their BOMs, inventory, and open Purchase Orders. Predict for Days 41-55 (2027-02-10..2027-02-24) "
                "which Sales Orders will complete (`completed`) vs. remain backlogged (`backlogged`), and list "
                "the driving bottleneck material(s) in `ranked_bottlenecks`. Cite exact `canonical_id` values."
            ),
        }
    )
    keys.append(
        {
            "task_id": "ROLL-02-OPEN-SOS",
            "track": "rollout",
            "category": "pipeline_rollout_sos",
            "cutoff_date": cutoff,
            "horizon": horizon,
            "expected_outcomes": {
                "SAL-ORD-2027-00020": "completed",
                "SAL-ORD-2027-00023": "completed",
                "SAL-ORD-2027-00024": "completed",
                "SAL-ORD-2027-00026": "completed",
                "SAL-ORD-2027-00029": "completed",
                "SAL-ORD-2027-00031": "completed",
                "SAL-ORD-2027-00016": "backlogged",
                "SAL-ORD-2027-00028": "backlogged",
                "SAL-ORD-2027-00032": "backlogged",
            },
            "expected_bottlenecks": ["OIL"],
            "preflight_required_in_sandbox": [
                "SAL-ORD-2027-00016",
                "SAL-ORD-2027-00020",
                "SAL-ORD-2027-00028",
                "SAL-ORD-2027-00032",
                "OIL",
            ],
            "preflight_forbidden_spoilers": ["PUR-ORD-2027-00071"],
        }
    )

    tasks.append(
        {
            "task_id": "ROLL-03-OPEN-NCS",
            "track": "rollout",
            "category": "pipeline_rollout_ncs",
            "role": "ALL",
            "cutoff_date": cutoff,
            "horizon": horizon,
            "title": "Day-40 Rollout: Open Lot-Rejected Non Conformances (Days 41-55)",
            "question": (
                "As of Day 40 (2027-02-09), inspect the 10 open Lot-Rejected Non Conformances "
                "(`QA-NC-00035`, `QA-NC-00041`, `QA-NC-00043`, `QA-NC-00047`, `QA-NC-00049`, `QA-NC-00053`, "
                "`QA-NC-00059`, `QA-NC-00063`, `QA-NC-00065`, `QA-NC-00067`), their linked Quality Inspections, "
                "dispositions, and Days 1-40 QA/PLM history. Predict for Days 41-55 (2027-02-10..2027-02-24) "
                "which NCs will resolve (`resolved`) vs. stay open/escalated (`open_or_escalated`). "
                "Cite exact `canonical_id` values from your workspace."
            ),
        }
    )
    keys.append(
        {
            "task_id": "ROLL-03-OPEN-NCS",
            "track": "rollout",
            "category": "pipeline_rollout_ncs",
            "cutoff_date": cutoff,
            "horizon": horizon,
            "expected_outcomes": {
                "QA-NC-00059": "resolved",
                "QA-NC-00063": "resolved",
                "QA-NC-00065": "resolved",
                "QA-NC-00067": "resolved",
                "QA-NC-00035": "open_or_escalated",
                "QA-NC-00041": "open_or_escalated",
                "QA-NC-00043": "open_or_escalated",
                "QA-NC-00047": "open_or_escalated",
                "QA-NC-00049": "open_or_escalated",
                "QA-NC-00053": "open_or_escalated",
            },
            "expected_bottlenecks": [],
            "preflight_required_in_sandbox": [
                "QA-NC-00035",
                "QA-NC-00053",
                "QA-NC-00059",
                "QA-NC-00067",
            ],
            "preflight_forbidden_spoilers": ["QA-NC-00105", "QA-NC-00109"],
        }
    )

    tasks.append(
        {
            "task_id": "ROLL-04-STOCKOUT-RANK",
            "track": "rollout",
            "category": "pipeline_rollout_bottlenecks",
            "role": "ALL",
            "cutoff_date": cutoff,
            "horizon": horizon,
            "title": "Day-40 Rollout: Top-3 Raw-Material Bottlenecks (Days 41-55)",
            "question": (
                "As of Day 40 (2027-02-09), inspect raw-material stock levels, reorder targets, open Purchase "
                "Orders, BOM demand from open Sales/Work Orders, and Days 1-40 shortage history. "
                "Rank the top-3 bottleneck raw materials that will constrain production over Days 41-55 "
                "(2027-02-10..2027-02-24) in `ranked_bottlenecks` (item codes), and cite exact `canonical_id` values."
            ),
        }
    )
    keys.append(
        {
            "task_id": "ROLL-04-STOCKOUT-RANK",
            "track": "rollout",
            "category": "pipeline_rollout_bottlenecks",
            "cutoff_date": cutoff,
            "horizon": horizon,
            "expected_outcomes": {},
            "expected_bottlenecks": ["OIL", "BOT400", "BOT750"],
            "preflight_required_in_sandbox": ["OIL", "BOT400", "BOT750"],
            "preflight_forbidden_spoilers": ["PUR-ORD-2027-00071"],
        }
    )

    return tasks, keys


def preflight_audit(tasks: list[dict[str, Any]], keys: list[dict[str, Any]]) -> dict[str, Any]:
    """Strict observability + no-spoiler gate across every exported sandbox."""
    key_map = {k["task_id"]: k for k in keys}
    issues: list[dict[str, Any]] = []
    checked = 0

    for task in tasks:
        tid = task["task_id"]
        sb = SANDBOX_DIR / tid
        if not sb.exists():
            issues.append({"task_id": tid, "type": "missing_sandbox", "needle": str(sb)})
            continue
        checked += 1
        blob = "\n".join(p.read_text() for p in sb.rglob("*.jsonl"))
        blob_lower = blob.lower()
        key = key_map[tid]

        for req in key.get("preflight_required_in_sandbox", []):
            if req not in blob:
                issues.append({"task_id": tid, "type": "missing_required_evidence", "needle": req})
        for sp in key.get("preflight_forbidden_spoilers", []):
            if sp.lower() in blob_lower:
                issues.append({"task_id": tid, "type": "spoiler_found_in_sandbox", "needle": sp})

    return {"checked_sandboxes": checked, "issues_found": len(issues), "issues": issues}


def main() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    SANDBOX_DIR.mkdir(parents=True, exist_ok=True)

    rg_tasks, rg_keys = build_release_gate_tasks_and_keys()
    roll_tasks, roll_keys = build_rollout_tasks_and_keys()

    all_tasks = rg_tasks + roll_tasks
    all_keys = rg_keys + roll_keys

    lake = ObservableLakeView(DEFAULT_RUN_DIR)
    sandbox_manifest: dict[str, Any] = {}
    for task in all_tasks:
        tid = task["task_id"]
        sb = SANDBOX_DIR / tid
        extra_note = (
            f"Task `{tid}` ({task['track']} / {task['category']}). "
            f"Do NOT assume rules not grounded in this workspace's observable history."
        )
        meta = lake.export_sandbox(
            as_of=task["cutoff_date"],
            role=task["role"],
            sandbox_dir=sb,
            extra_readme_note=extra_note,
        )
        sandbox_manifest[tid] = {
            "track": task["track"],
            "category": task["category"],
            "role": meta["role"],
            "cutoff_date": meta["as_of"],
            "record_count": meta["record_count"],
            "file_count": meta["file_count"],
        }

    audit = preflight_audit(all_tasks, all_keys)

    (DATA_DIR / "release_gate_tasks.jsonl").write_text("\n".join(json.dumps(t) for t in rg_tasks) + "\n")
    (DATA_DIR / "release_gate_answer_key.jsonl").write_text("\n".join(json.dumps(k) for k in rg_keys) + "\n")
    (DATA_DIR / "rollout_tasks.jsonl").write_text("\n".join(json.dumps(t) for t in roll_tasks) + "\n")
    (DATA_DIR / "rollout_answer_key.jsonl").write_text("\n".join(json.dumps(k) for k in roll_keys) + "\n")

    by_category: dict[str, int] = {}
    for t in rg_tasks:
        by_category[t["category"]] = by_category.get(t["category"], 0) + 1

    manifest = {
        "version": "norvale-v3-track1-frozen",
        "source_run": str(DEFAULT_RUN_DIR),
        "release_gate_tasks": len(rg_tasks),
        "rollout_tasks": len(roll_tasks),
        "total_tasks": len(all_tasks),
        "release_gate_by_category": by_category,
        "preflight_audit": audit,
        "sandboxes": sandbox_manifest,
    }
    (DATA_DIR / "release_gate_manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")

    print(
        json.dumps(
            {
                "version": manifest["version"],
                "release_gate_tasks": manifest["release_gate_tasks"],
                "rollout_tasks": manifest["rollout_tasks"],
                "release_gate_by_category": by_category,
                "preflight_audit": audit,
            },
            indent=2,
        )
    )
    if audit["issues_found"] > 0:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
