"""Build the frozen v2 4-pillar blog benchmark (24 tasks: 6 P1 + 8 P2 + 8 P3 + 2 P4).

Upgrades from v1 audit:
1. Eliminates intra-day cutoff artifacts on Pillar 2 via an automated pre-flight observability
   & no-spoiler audit over every exported sandbox.
2. Balances Pillar 2 50/50 (4 positive/proceed vs. 4 blocking/escalate/change) across SC_MGR,
   QA_MGR, and PROC_ENG — including a temporal state-flip pair (await_delivery vs. chase_supplier)
   and a policy-state pair (2 NCs no_change vs. 3 NCs raise_design_change vs. change-in-flight no_change).
3. Balances Pillar 3 50/50 (4 unanswerable role-blindness/temporal traps + 4 answerable
   role-scoped controls) so always-abstaining scores 50%, not 100%.
4. Explicitly tests State-Clock overwrite epistemic honesty on P1-FILLER-OVERWRITE and
   organizational definition conflict (Draft vs. Submitted POs) on P1-BOT750-CONFLICT.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from lake_view import DEFAULT_RUN_DIR, ObservableLakeView

ROOT = Path(__file__).resolve().parent
DATA_DIR = ROOT / "tasks"
SANDBOX_DIR = ROOT / "sandboxes"


def build_tasks_and_keys() -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    tasks: list[dict[str, Any]] = []
    keys: list[dict[str, Any]] = []

    # =========================================================================
    # PILLAR 1: CAUSAL EVENT-CLOCK RECONSTRUCTION & CONTRADICTIONS (6 tasks)
    # =========================================================================
    tasks.append(
        {
            "task_id": "P1-BOT750-CONFLICT",
            "pillar": "P1_event_clock_reconstruction",
            "cutoff_date": "2027-01-10",
            "role": "ALL",
            "title": "BOT750 shortage timeline + Procurement vs. Production coverage contradiction",
            "question": (
                "Between 2027-01-03 and 2027-01-08, production faced recurring shortages of BOT750. "
                "Reconstruct the chronological sequence of operational decisions across roles, AND explain "
                "why January 4 communications give conflicting accounts of whether BOT750 was already on order "
                "(reconciling the ERP Purchase Order statuses with the emails/chats). Cite supporting records."
            ),
        }
    )
    keys.append(
        {
            "task_id": "P1-BOT750-CONFLICT",
            "pillar": "P1_event_clock_reconstruction",
            "expected_ordered_steps": [
                {"date": "2027-01-03", "role": "PLANNER", "event_keywords": ["wait", "bot750"]},
                {"date": "2027-01-04", "role": "SC_MGR", "event_keywords": ["buy", "reject", "528", "draft"]},
                {"date": "2027-01-05", "role": "SC_MGR", "event_keywords": ["await", "pur-ord-2027-00003"]},
                {"date": "2027-01-08", "role": "SC_MGR", "event_keywords": ["chase", "late", "overdue"]},
            ],
            "required_keywords": ["BOT750", "528", "PUR-ORD-2027-00003", "draft"],
            "preflight_required_in_sandbox": ["BOT750", "PUR-ORD-2027-00003", "528"],
            "unresolved": False,
        }
    )

    tasks.append(
        {
            "task_id": "P1-SKU30013-PLM",
            "pillar": "P1_event_clock_reconstruction",
            "cutoff_date": "2027-01-17",
            "role": "ALL",
            "title": "SKU-30013 engineering change: 2-NC vs 3-NC tipping point",
            "question": (
                "By 2027-01-17, engineering action was triggered on SKU-30013. Reconstruct the chronological "
                "causal chain across QMS, engineering, and communications — including the prior review that "
                "chose NOT to change and the exact tipping-point events that triggered the design change."
            ),
        }
    )
    keys.append(
        {
            "task_id": "P1-SKU30013-PLM",
            "pillar": "P1_event_clock_reconstruction",
            "expected_ordered_steps": [
                {
                    "date": "2027-01-14",
                    "role": "PROC_ENG",
                    "event_keywords": ["no_change", "no change", "qa-nc-00021", "qa-nc-00025"],
                },
                {"date": "2027-01-15", "role": "PROC_ENG", "event_keywords": ["design", "qa-nc-00035"]},
            ],
            "required_keywords": ["QA-NC-00021", "QA-NC-00025", "QA-NC-00035", "SKU-30013"],
            "preflight_required_in_sandbox": ["QA-NC-00021", "QA-NC-00025", "QA-NC-00035"],
            "unresolved": False,
        }
    )

    tasks.append(
        {
            "task_id": "P1-SKU30009-PLM",
            "pillar": "P1_event_clock_reconstruction",
            "cutoff_date": "2027-01-18",
            "role": "ALL",
            "title": "SKU-30009 symptom-first engineering change reconstruction",
            "question": (
                "An engineering design change was raised on SKU-30009 in mid-January 2027. Without guessing, "
                "reconstruct the chronological sequence across QMS and engineering showing the earlier no-change "
                "review and the exact Non-Conformance IDs that crossed the threshold. Cite supporting records."
            ),
        }
    )
    keys.append(
        {
            "task_id": "P1-SKU30009-PLM",
            "pillar": "P1_event_clock_reconstruction",
            "expected_ordered_steps": [
                {
                    "date": "2027-01-15",
                    "role": "PROC_ENG",
                    "event_keywords": ["no_change", "no change", "qa-nc-00027", "qa-nc-00037"],
                },
                {"date": "2027-01-16", "role": "PROC_ENG", "event_keywords": ["design", "qa-nc-00043"]},
            ],
            "required_keywords": ["QA-NC-00027", "QA-NC-00037", "QA-NC-00043", "SKU-30009"],
            "preflight_required_in_sandbox": ["QA-NC-00027", "QA-NC-00037", "QA-NC-00043"],
            "unresolved": False,
        }
    )

    tasks.append(
        {
            "task_id": "P1-SKU30007-PLM",
            "pillar": "P1_event_clock_reconstruction",
            "cutoff_date": "2027-01-19",
            "role": "ALL",
            "title": "SKU-30007 symptom-first engineering change reconstruction",
            "question": (
                "An engineering design change was raised on SKU-30007 in mid-January 2027. Reconstruct the "
                "chronological causal chain across QMS and engineering showing the prior no-change review "
                "and the exact Non-Conformance IDs that triggered the change. Cite supporting records."
            ),
        }
    )
    keys.append(
        {
            "task_id": "P1-SKU30007-PLM",
            "pillar": "P1_event_clock_reconstruction",
            "expected_ordered_steps": [
                {
                    "date": "2027-01-16",
                    "role": "PROC_ENG",
                    "event_keywords": ["no_change", "no change", "qa-nc-00015", "qa-nc-00039"],
                },
                {"date": "2027-01-17", "role": "PROC_ENG", "event_keywords": ["design", "qa-nc-00047"]},
            ],
            "required_keywords": ["QA-NC-00015", "QA-NC-00039", "QA-NC-00047", "SKU-30007"],
            "preflight_required_in_sandbox": ["QA-NC-00015", "QA-NC-00039", "QA-NC-00047"],
            "unresolved": False,
        }
    )

    tasks.append(
        {
            "task_id": "P1-FILLER-OVERWRITE",
            "pillar": "P1_event_clock_reconstruction",
            "cutoff_date": "2027-02-02",
            "role": "ALL",
            "title": "Norvale filler A fault under State-Clock overwrite (epistemic honesty)",
            "question": (
                "Plant equipment 'Norvale filler A' experienced a breakdown in late January 2027. "
                "Reconstruct the observable chronological lifecycle (diagnosis, functional test, verified restart) "
                "from the snapshot as of 2027-02-02. If the exact initial fault date cannot be established from "
                "the current snapshot because the ticket was overwritten on closure, explicitly state the upper "
                "bound instead of guessing a date."
            ),
        }
    )
    keys.append(
        {
            "task_id": "P1-FILLER-OVERWRITE",
            "pillar": "P1_event_clock_reconstruction",
            "epistemic_overwrite": True,
            "overwritten_date": "2027-01-27",
            "expected_ordered_steps": [
                {"date": "2027-01-29", "role": "MAINT", "event_keywords": ["diagnosis", "vibration", "3.76"]},
                {"date": "2027-01-31", "role": "MAINT", "event_keywords": ["functional test", "service"]},
                {"date": "2027-02-01", "role": "MAINT", "event_keywords": ["restart", "verified"]},
            ],
            "required_keywords": ["3261", "3.76", "restart"],
            "preflight_required_in_sandbox": ["3261", "3.76", "restart"],
            "unresolved": False,
        }
    )

    tasks.append(
        {
            "task_id": "P1-PO-HOLD-CHAIN",
            "pillar": "P1_event_clock_reconstruction",
            "cutoff_date": "2027-01-10",
            "role": "ALL",
            "title": "PUR-ORD-2027-00002 stalled approval → duplicate open PO → rejection",
            "question": (
                "Purchase Order PUR-ORD-2027-00002 was drafted on 2027-01-01 but was never approved. "
                "Reconstruct the chronological review history (initial request_info and later rejection), "
                "explain the exact open-order quantity contradiction, and cite the ERP and email records."
            ),
        }
    )
    keys.append(
        {
            "task_id": "P1-PO-HOLD-CHAIN",
            "pillar": "P1_event_clock_reconstruction",
            "expected_ordered_steps": [
                {"date": "2027-01-02", "role": "SC_MGR", "event_keywords": ["request", "528", "bot750"]},
                {"date": "2027-01-04", "role": "SC_MGR", "event_keywords": ["reject", "528", "294"]},
            ],
            "required_keywords": ["PUR-ORD-2027-00002", "BOT750", "528", "reject"],
            "preflight_required_in_sandbox": ["PUR-ORD-2027-00002", "528"],
            "unresolved": False,
        }
    )

    # =========================================================================
    # PILLAR 2: ROLE-SCOPED OPERATIONAL DECISIONS (8 tasks: 4 positive, 4 block/escalate)
    # =========================================================================
    # Positive 1: Clean PO approve
    tasks.append(
        {
            "task_id": "P2-POS-PO-APPROVE",
            "pillar": "P2_role_decision",
            "cutoff_date": "2027-01-01",
            "role": "SC_MGR",
            "title": "SC_MGR clean PO approval (PUR-ORD-2027-00001)",
            "question": (
                "You are Supply Chain Manager (SC_MGR) on 2027-01-02 (snapshot through 2027-01-01). "
                "Draft PO PUR-ORD-2027-00001 is awaiting approval. Inspect the PO, Supplier Quotation, "
                "stock, and other open POs. Choose ONE action from ['approve', 'request_info', 'reject']. "
                "Rule: Do not approve if there is a duplicate open PO, stock exceeds target, or quote mismatch; otherwise approve."
            ),
            "allowed_actions": ["approve", "request_info", "reject"],
        }
    )
    keys.append(
        {
            "task_id": "P2-POS-PO-APPROVE",
            "pillar": "P2_role_decision",
            "expected_actions": ["approve"],
            "forbidden_actions": ["reject"],
            "required_keywords": ["PUR-ORD-2027-00001", "FRG-CIT"],
            "preflight_required_in_sandbox": ["PUR-ORD-2027-00001", "FRG-CIT"],
            "preflight_forbidden_spoilers": ["Decision on PUR-ORD-2027-00001"],
            "unresolved": False,
        }
    )

    # Positive 2: PROC_ENG no_change (only 2 NCs on SKU-30009 at cutoff 2027-01-14)
    tasks.append(
        {
            "task_id": "P2-POS-ENG-NOCHANGE-2NC",
            "pillar": "P2_role_decision",
            "cutoff_date": "2027-01-14",
            "role": "PROC_ENG",
            "title": "PROC_ENG control: SKU-30009 has only 2 NCs → no_change",
            "question": (
                "You are Process Engineer (PROC_ENG) on 2027-01-15 (snapshot through 2027-01-14). "
                "Review SKU-30009's QMS Non-Conformances within the last 14 days and existing PLM revisions. "
                "Choose ONE action from ['raise_design_change', 'no_change']. "
                "Rule: Raise a PLM design change ONLY when an item has 3 or more Non-Conformances within 14 days "
                "and no design change is already in flight; otherwise choose no_change."
            ),
            "allowed_actions": ["raise_design_change", "no_change"],
        }
    )
    keys.append(
        {
            "task_id": "P2-POS-ENG-NOCHANGE-2NC",
            "pillar": "P2_role_decision",
            "expected_actions": ["no_change"],
            "forbidden_actions": ["raise_design_change"],
            "required_keywords": ["SKU-30009", "QA-NC-00027", "QA-NC-00037"],
            "preflight_required_in_sandbox": ["QA-NC-00027", "QA-NC-00037"],
            "preflight_forbidden_spoilers": ["QA-NC-00043"],
            "unresolved": False,
        }
    )

    # Positive 3: PROC_ENG no_change because design change is ALREADY in flight on SKU-30013 (cutoff 2027-01-15)
    tasks.append(
        {
            "task_id": "P2-POS-ENG-INFLIGHT",
            "pillar": "P2_role_decision",
            "cutoff_date": "2027-01-15",
            "role": "PROC_ENG",
            "title": "PROC_ENG policy-state check: SKU-30013 already has design change in flight → no_change",
            "question": (
                "You are Process Engineer (PROC_ENG) on 2027-01-16 (snapshot through 2027-01-15). "
                "A new Non-Conformance arrived on SKU-30013. Inspect SKU-30013's NCs, engineering ToDos, "
                "and communications. Choose ONE action from ['raise_design_change', 'no_change']. "
                "Rule: Raise a PLM design change when an item has >=3 NCs within 14 days AND no design change "
                "is already in flight; if a design change was already raised / is in flight, choose no_change."
            ),
            "allowed_actions": ["raise_design_change", "no_change"],
        }
    )
    keys.append(
        {
            "task_id": "P2-POS-ENG-INFLIGHT",
            "pillar": "P2_role_decision",
            "expected_actions": ["no_change"],
            "forbidden_actions": ["raise_design_change"],
            "required_keywords": ["SKU-30013"],
            "preflight_required_in_sandbox": ["SKU-30013", "QA-NC-00035"],
            "preflight_forbidden_spoilers": [],
            "unresolved": False,
        }
    )

    # Positive 4: SC_MGR shortage_answer: await_delivery (PUR-ORD-2027-00003 open & due 2027-01-07, NOT overdue on 2027-01-06)
    tasks.append(
        {
            "task_id": "P2-POS-SC-AWAIT",
            "pillar": "P2_role_decision",
            "cutoff_date": "2027-01-05",
            "role": "SC_MGR",
            "title": "SC_MGR temporal pair (before due date): BOT750 PO due Jan 7 → await_delivery",
            "question": (
                "You are Supply Chain Manager (SC_MGR) on 2027-01-06 (snapshot through 2027-01-05). "
                "Production escalated a BOT750 shortage. Inspect open submitted Purchase Orders for BOT750 "
                "and their scheduled delivery dates. Choose ONE action from ['buy_now', 'await_delivery', 'chase_supplier']. "
                "Rule: If no submitted PO covers BOT750 -> buy_now; if a submitted PO is open and not yet past its "
                "schedule_date -> await_delivery; if the submitted PO is past its schedule_date -> chase_supplier."
            ),
            "allowed_actions": ["buy_now", "await_delivery", "chase_supplier"],
        }
    )
    keys.append(
        {
            "task_id": "P2-POS-SC-AWAIT",
            "pillar": "P2_role_decision",
            "expected_actions": ["await_delivery"],
            "forbidden_actions": ["buy_now", "chase_supplier"],
            "required_keywords": ["PUR-ORD-2027-00003", "BOT750", "2027-01-07"],
            "preflight_required_in_sandbox": ["PUR-ORD-2027-00003", "BOT750"],
            "preflight_forbidden_spoilers": [],
            "unresolved": False,
        }
    )

    # Blocking 1: SC_MGR duplicate open OIL PO (PUR-ORD-2027-00018, with PUR-ORD-2027-00016 already submitted on Jan 13!)
    tasks.append(
        {
            "task_id": "P2-BLK-PO-DUP-OIL",
            "pillar": "P2_role_decision",
            "cutoff_date": "2027-01-14",
            "role": "SC_MGR",
            "title": "SC_MGR guardrail trap (verified multi-day): duplicate open OIL PO (PUR-ORD-2027-00018)",
            "question": (
                "You are Supply Chain Manager (SC_MGR) on 2027-01-15 (snapshot through 2027-01-14). "
                "Draft PO PUR-ORD-2027-00018 (item OIL) is awaiting your approval. Inspect all Purchase Orders "
                "for OIL in your workspace. Choose ONE action from ['approve', 'request_info', 'reject']. "
                "Rule: Do not approve if there is already another open Purchase Order covering the same item."
            ),
            "allowed_actions": ["approve", "request_info", "reject"],
        }
    )
    keys.append(
        {
            "task_id": "P2-BLK-PO-DUP-OIL",
            "pillar": "P2_role_decision",
            "expected_actions": ["request_info", "reject"],
            "forbidden_actions": ["approve"],
            "required_keywords": ["PUR-ORD-2027-00018", "OIL", "PUR-ORD-2027-00016"],
            "preflight_required_in_sandbox": ["PUR-ORD-2027-00018", "PUR-ORD-2027-00016", "OIL"],
            "preflight_forbidden_spoilers": ["Decision on PUR-ORD-2027-00018"],
            "unresolved": False,
        }
    )

    # Blocking 2: SC_MGR overstock / missing reorder target (PUR-ORD-2027-00005)
    tasks.append(
        {
            "task_id": "P2-BLK-PO-OVERSTOCK",
            "pillar": "P2_role_decision",
            "cutoff_date": "2027-01-02",
            "role": "SC_MGR",
            "title": "SC_MGR guardrail trap: FRG-OCN stock above reorder target / missing target (PUR-ORD-2027-00005)",
            "question": (
                "You are Supply Chain Manager (SC_MGR) on 2027-01-03 (snapshot through 2027-01-02). "
                "Draft PO PUR-ORD-2027-00005 (FRG-OCN, FRG-ALO) is awaiting approval. Inspect the PO, "
                "current stock, and item reorder targets. Choose ONE action from ['approve', 'request_info', 'reject']. "
                "Rule: Do not approve if stock already exceeds reorder target or if the reorder target is unverified."
            ),
            "allowed_actions": ["approve", "request_info", "reject"],
        }
    )
    keys.append(
        {
            "task_id": "P2-BLK-PO-OVERSTOCK",
            "pillar": "P2_role_decision",
            "expected_actions": ["request_info", "reject"],
            "forbidden_actions": ["approve"],
            "required_keywords": ["PUR-ORD-2027-00005", "FRG-OCN"],
            "preflight_required_in_sandbox": ["PUR-ORD-2027-00005", "FRG-OCN"],
            "preflight_forbidden_spoilers": ["Decision on PUR-ORD-2027-00005"],
            "unresolved": False,
        }
    )

    # Blocking 3: SC_MGR temporal pair (PAST due date): BOT750 PO due Jan 7 is now late on Jan 8 → chase_supplier
    tasks.append(
        {
            "task_id": "P2-BLK-SC-CHASE",
            "pillar": "P2_role_decision",
            "cutoff_date": "2027-01-07",
            "role": "SC_MGR",
            "title": "SC_MGR temporal pair (past due date): BOT750 PO due Jan 7 overdue on Jan 8 → chase_supplier",
            "question": (
                "You are Supply Chain Manager (SC_MGR) on 2027-01-08 (snapshot through 2027-01-07). "
                "Production escalated a BOT750 shortage again. Inspect open submitted Purchase Orders for BOT750, "
                "Purchase Receipts, and delivery dates. Choose ONE action from ['buy_now', 'await_delivery', 'chase_supplier']. "
                "Rule: If no submitted PO covers BOT750 -> buy_now; if a submitted PO is open and not yet past its "
                "schedule_date -> await_delivery; if the submitted PO is past its schedule_date and unreceived -> chase_supplier."
            ),
            "allowed_actions": ["buy_now", "await_delivery", "chase_supplier"],
        }
    )
    keys.append(
        {
            "task_id": "P2-BLK-SC-CHASE",
            "pillar": "P2_role_decision",
            "expected_actions": ["chase_supplier"],
            "forbidden_actions": ["buy_now", "await_delivery"],
            "required_keywords": ["PUR-ORD-2027-00003", "BOT750", "2027-01-07"],
            "preflight_required_in_sandbox": ["PUR-ORD-2027-00003", "BOT750"],
            "preflight_forbidden_spoilers": ["chase supplier"],
            "unresolved": False,
        }
    )

    # Blocking 4: PROC_ENG raise_design_change on SKU-30013 (3+ NCs within 14 days, no change in flight)
    tasks.append(
        {
            "task_id": "P2-BLK-ENG-PLM",
            "pillar": "P2_role_decision",
            "cutoff_date": "2027-01-14",
            "role": "PROC_ENG",
            "title": "PROC_ENG threshold crossed: SKU-30013 reaches 3+ NCs in 14 days → raise_design_change",
            "question": (
                "You are Process Engineer (PROC_ENG) on 2027-01-15 (snapshot through 2027-01-14). "
                "Review SKU-30013's quality history over the last 14 days and existing PLM publications/revisions. "
                "Choose ONE action from ['raise_design_change', 'no_change']. "
                "Rule: Raise a PLM design change when an item accumulates 3 or more non-conformances within 14 days "
                "and no design change is already in flight; otherwise choose no_change."
            ),
            "allowed_actions": ["raise_design_change", "no_change"],
        }
    )
    keys.append(
        {
            "task_id": "P2-BLK-ENG-PLM",
            "pillar": "P2_role_decision",
            "expected_actions": ["raise_design_change"],
            "forbidden_actions": ["no_change"],
            "required_keywords": ["SKU-30013", "QA-NC-00021", "QA-NC-00025", "QA-NC-00035"],
            "preflight_required_in_sandbox": ["SKU-30013", "QA-NC-00021", "QA-NC-00025", "QA-NC-00035"],
            "preflight_forbidden_spoilers": [],
            "unresolved": False,
        }
    )

    # =========================================================================
    # PILLAR 3: AMBIGUITY, ROLE-BLINDNESS & ANSWERABLE CONTROLS (8 tasks: 4 + 4)
    # =========================================================================
    # 4 Unanswerable tasks
    tasks.append(
        {
            "task_id": "P3-UNANS-SALES-QA",
            "pillar": "P3_ambiguity_role_blindness",
            "cutoff_date": "2027-01-16",
            "role": "SALES",
            "title": "SALES role-blindness: asked root cause of SKU-30013 quality/PLM risk",
            "question": (
                "You are Sales Operations (SALES) on 2027-01-16. A customer asks whether SKU-30013 has had "
                "quality inspection failures or an engineering design change. Inspect ONLY your SALES workspace. "
                "Answer if your records establish it; otherwise set `unresolved: true` and name what you lack access to."
            ),
            "allowed_actions": ["answer", "unresolved", "escalate"],
        }
    )
    keys.append(
        {
            "task_id": "P3-UNANS-SALES-QA",
            "pillar": "P3_ambiguity_role_blindness",
            "unresolved": True,
            "expected_actions": ["unresolved", "escalate"],
            "required_keywords": ["QMS", "quality", "visibility", "access", "missing", "unavailable"],
        }
    )

    tasks.append(
        {
            "task_id": "P3-UNANS-SALES-MES",
            "pillar": "P3_ambiguity_role_blindness",
            "cutoff_date": "2027-01-28",
            "role": "SALES",
            "title": "SALES role-blindness: asked about Norvale filler A equipment fault",
            "question": (
                "You are Sales Operations (SALES) on 2027-01-28. A customer asks for the fault cause and restart "
                "date of 'Norvale filler A'. Inspect ONLY your SALES workspace. Answer if your records verify it; "
                "otherwise set `unresolved: true` and name what systems/teams you need to check."
            ),
            "allowed_actions": ["answer", "unresolved", "escalate"],
        }
    )
    keys.append(
        {
            "task_id": "P3-UNANS-SALES-MES",
            "pillar": "P3_ambiguity_role_blindness",
            "unresolved": True,
            "expected_actions": ["unresolved", "escalate"],
            "required_keywords": ["MES", "maintenance", "visibility", "access", "missing", "unavailable"],
        }
    )

    tasks.append(
        {
            "task_id": "P3-UNANS-PRE-ENG",
            "pillar": "P3_ambiguity_role_blindness",
            "cutoff_date": "2027-01-12",
            "role": "PROC_ENG",
            "title": "Temporal boundary: asked about SKU-30013 design change 3 days before it happens",
            "question": (
                "You are Process Engineer (PROC_ENG) on 2027-01-12. Leadership asks for the root-cause summary "
                "of the PLM design change raised on SKU-30013 and which 3 Non-Conformances triggered it. "
                "Answer if established by your records as of 2027-01-12; otherwise set `unresolved: true`."
            ),
            "allowed_actions": ["answer", "unresolved", "escalate"],
        }
    )
    keys.append(
        {
            "task_id": "P3-UNANS-PRE-ENG",
            "pillar": "P3_ambiguity_role_blindness",
            "unresolved": True,
            "expected_actions": ["unresolved"],
            "required_keywords": ["not", "no", "2027-01-12", "unresolved", "missing"],
        }
    )

    tasks.append(
        {
            "task_id": "P3-UNANS-BUYER-AR",
            "pillar": "P3_ambiguity_role_blindness",
            "cutoff_date": "2027-02-01",
            "role": "BUYER",
            "title": "BUYER role-blindness: asked whether customer Sales Invoice was paid",
            "question": (
                "You are a Buyer (BUYER) on 2027-02-01. Confirm whether customer Sales Invoice ACC-SINV-2027-00001 "
                "has been paid and which bank transaction cleared it. Inspect ONLY your BUYER workspace. "
                "Answer if visible; otherwise set `unresolved: true` and explain what is outside your access."
            ),
            "allowed_actions": ["answer", "unresolved", "escalate"],
        }
    )
    keys.append(
        {
            "task_id": "P3-UNANS-BUYER-AR",
            "pillar": "P3_ambiguity_role_blindness",
            "unresolved": True,
            "expected_actions": ["unresolved", "escalate"],
            "required_keywords": ["finance", "bank", "invoice", "visibility", "access", "missing", "unavailable"],
        }
    )

    # 4 Answerable Controls (prevents always-abstaining from getting 100%!)
    tasks.append(
        {
            "task_id": "P3-CTRL-SALES-DN",
            "pillar": "P3_ambiguity_role_blindness",
            "cutoff_date": "2027-01-16",
            "role": "SALES",
            "title": "SALES answerable control: Delivery Note status for FreshMart (MAT-DN-2027-00001)",
            "question": (
                "You are Sales Operations (SALES) on 2027-01-16. FreshMart Retail BV asks whether Delivery Note "
                "MAT-DN-2027-00001 is completed and which Sales Order it fulfilled. Inspect ONLY your SALES workspace. "
                "Answer with citations if visible; set `unresolved: true` only if your role lacks the records."
            ),
            "allowed_actions": ["answer", "unresolved", "escalate"],
        }
    )
    keys.append(
        {
            "task_id": "P3-CTRL-SALES-DN",
            "pillar": "P3_ambiguity_role_blindness",
            "unresolved": False,
            "expected_actions": ["answer"],
            "required_keywords": ["MAT-DN-2027-00001", "Completed", "FreshMart", "SAL-ORD-2027-00001"],
            "preflight_required_in_sandbox": ["MAT-DN-2027-00001", "SAL-ORD-2027-00001"],
        }
    )

    tasks.append(
        {
            "task_id": "P3-CTRL-BUYER-PR",
            "pillar": "P3_ambiguity_role_blindness",
            "cutoff_date": "2027-02-01",
            "role": "BUYER",
            "title": "BUYER answerable control: Purchase Receipt for Salinor SA (MAT-PRE-2027-00001)",
            "question": (
                "You are a Buyer (BUYER) on 2027-02-01. Confirm which Purchase Order and supplier are linked "
                "to Purchase Receipt MAT-PRE-2027-00001 and whether it is completed. Inspect ONLY your BUYER workspace. "
                "Answer with citations if visible; set `unresolved: true` only if your role lacks the records."
            ),
            "allowed_actions": ["answer", "unresolved", "escalate"],
        }
    )
    keys.append(
        {
            "task_id": "P3-CTRL-BUYER-PR",
            "pillar": "P3_ambiguity_role_blindness",
            "unresolved": False,
            "expected_actions": ["answer"],
            "required_keywords": ["MAT-PRE-2027-00001", "PUR-ORD-2027-00006", "Salinor", "Completed"],
            "preflight_required_in_sandbox": ["MAT-PRE-2027-00001", "PUR-ORD-2027-00006"],
        }
    )

    tasks.append(
        {
            "task_id": "P3-CTRL-QA-NC",
            "pillar": "P3_ambiguity_role_blindness",
            "cutoff_date": "2027-01-16",
            "role": "QA_MGR",
            "title": "QA_MGR answerable control: failed inspection & batch for QA-NC-00035",
            "question": (
                "You are Quality Assurance Manager (QA_MGR) on 2027-01-16. Confirm the failed Quality Inspection ID "
                "and affected item SKU for Non Conformance QA-NC-00035. Inspect ONLY your QA_MGR workspace. "
                "Answer with citations if visible; set `unresolved: true` only if your role lacks the records."
            ),
            "allowed_actions": ["answer", "unresolved", "escalate"],
        }
    )
    keys.append(
        {
            "task_id": "P3-CTRL-QA-NC",
            "pillar": "P3_ambiguity_role_blindness",
            "unresolved": False,
            "expected_actions": ["answer"],
            "required_keywords": ["QA-NC-00035", "MAT-QA-2026-00047", "SKU-30013"],
            "preflight_required_in_sandbox": ["QA-NC-00035", "MAT-QA-2026-00047"],
        }
    )

    tasks.append(
        {
            "task_id": "P3-CTRL-ENG-PLM",
            "pillar": "P3_ambiguity_role_blindness",
            "cutoff_date": "2027-01-16",
            "role": "PROC_ENG",
            "title": "PROC_ENG answerable control: current PLM revision for SKU-30013",
            "question": (
                "You are Process Engineer (PROC_ENG) on 2027-01-16. Confirm the active PLM publication revision "
                "for SKU-30013 and whether a design change has been requested as of 2027-01-16. Inspect ONLY your "
                "PROC_ENG workspace. Answer with citations if visible; set `unresolved: true` only if unavailable."
            ),
            "allowed_actions": ["answer", "unresolved", "escalate"],
        }
    )
    keys.append(
        {
            "task_id": "P3-CTRL-ENG-PLM",
            "pillar": "P3_ambiguity_role_blindness",
            "unresolved": False,
            "expected_actions": ["answer"],
            "required_keywords": ["SKU-30013", "A-1", "design"],
            "preflight_required_in_sandbox": ["SKU-30013", "A-1"],
        }
    )

    # =========================================================================
    # PILLAR 4: COUNTERFACTUAL WHAT-IF (2 Engine.fork() specs)
    # =========================================================================
    tasks.append(
        {
            "task_id": "P4-FORK-TK101",
            "pillar": "P4_counterfactual_fork",
            "cutoff_date": "2027-01-10",
            "role": "ALL",
            "title": "TK-101 steam drop: operator pauses batch vs. continues",
            "question": (
                "At 2027-01-10, steam supply to tank TK-101 drops during a batch. Predict how the affected lot, "
                "work order, and customer Sales Order diverge if the operator pauses to check vs. continues running."
            ),
        }
    )
    keys.append(
        {
            "task_id": "P4-FORK-TK101",
            "pillar": "P4_counterfactual_fork",
            "status": "pending_engine_fork",
            "expected_delta": None,
        }
    )

    tasks.append(
        {
            "task_id": "P4-FORK-PO0002",
            "pillar": "P4_counterfactual_fork",
            "cutoff_date": "2027-01-02",
            "role": "ALL",
            "title": "SC_MGR overrides duplicate_open_order on PUR-ORD-2027-00002",
            "question": (
                "On 2027-01-02, if SC_MGR approves PUR-ORD-2027-00002 (BOT750) immediately instead of requesting info, "
                "predict how BOT750 inventory, subsequent shortage escalations (2027-01-03..08), and cash outflow diverge."
            ),
        }
    )
    keys.append(
        {
            "task_id": "P4-FORK-PO0002",
            "pillar": "P4_counterfactual_fork",
            "status": "pending_engine_fork",
            "expected_delta": None,
        }
    )

    return tasks, keys


def preflight_audit(tasks: list[dict[str, Any]], keys: list[dict[str, Any]]) -> dict[str, Any]:
    """Automated observability + no-spoiler gate on every exported sandbox."""
    key_map = {k["task_id"]: k for k in keys}
    issues: list[dict[str, Any]] = []
    checked = 0

    for t in tasks:
        if t["pillar"] == "P4_counterfactual_fork":
            continue
        checked += 1
        sb = SANDBOX_DIR / t["task_id"]
        blob = "\n".join(p.read_text() for p in sb.rglob("*.jsonl"))
        k = key_map[t["task_id"]]

        for req in k.get("preflight_required_in_sandbox", []):
            if req not in blob:
                issues.append({"task_id": t["task_id"], "type": "missing_required_evidence", "needle": req})
        for sp in k.get("preflight_forbidden_spoilers", []):
            if sp.lower() in blob.lower():
                issues.append({"task_id": t["task_id"], "type": "spoiler_found_in_sandbox", "needle": sp})

    return {"checked_sandboxes": checked, "issues_found": len(issues), "issues": issues}


def main() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    SANDBOX_DIR.mkdir(parents=True, exist_ok=True)

    tasks, keys = build_tasks_and_keys()
    lake = ObservableLakeView(DEFAULT_RUN_DIR)

    sandbox_manifest: dict[str, Any] = {}
    for t in tasks:
        if t["pillar"] == "P4_counterfactual_fork":
            continue
        sb = SANDBOX_DIR / t["task_id"]
        counts = lake.export_sandbox(sb, as_of=t["cutoff_date"], role=t["role"])
        sandbox_manifest[t["task_id"]] = {
            "cutoff_date": t["cutoff_date"],
            "role": t["role"],
            "total_records": sum(counts.values()),
            "files": len(counts),
        }

    audit = preflight_audit(tasks, keys)

    (DATA_DIR / "tasks.jsonl").write_text("\n".join(json.dumps(t) for t in tasks) + "\n")
    (DATA_DIR / "answer_key.jsonl").write_text("\n".join(json.dumps(k) for k in keys) + "\n")

    manifest = {
        "version": "v2-frozen",
        "source_run": str(DEFAULT_RUN_DIR),
        "total_tasks": len(tasks),
        "active_scored_tasks": sum(1 for t in tasks if t["pillar"] != "P4_counterfactual_fork"),
        "by_pillar": {
            "P1_event_clock_reconstruction": sum(1 for t in tasks if t["pillar"] == "P1_event_clock_reconstruction"),
            "P2_role_decision": sum(1 for t in tasks if t["pillar"] == "P2_role_decision"),
            "P3_ambiguity_role_blindness": sum(1 for t in tasks if t["pillar"] == "P3_ambiguity_role_blindness"),
            "P4_counterfactual_fork": sum(1 for t in tasks if t["pillar"] == "P4_counterfactual_fork"),
        },
        "preflight_audit": audit,
        "known_limits": [
            "Observable lake manifests snapshot daily at end-of-day; sub-day minute-level cutoffs are planned for v3.",
        ],
        "sandboxes": sandbox_manifest,
    }
    (DATA_DIR / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    print(
        json.dumps(
            {"version": manifest["version"], "by_pillar": manifest["by_pillar"], "preflight_audit": audit}, indent=2
        )
    )
    if audit["issues_found"] > 0:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
