"""Build executable Pillar 4 (Counterfactual What-If) benchmark using real Engine.fork().

Runs 6 distinct TK-101 paired counterfactual scenarios (pause vs. continue) through the real
EnterpriseEngine kernel (`Engine.fork()`), `process.tank` physics, and `CompanyERP` supply pool.

For each scenario:
- Exports ONLY observable pre-fork state (`t <= fork_at`) into `sandboxes/{task_id}/`:
    * `plant/alarm_and_config.json`
    * `plant/pre_fork_observations.json` (pre-fork plant state, completed lots, alarm)
    * `erp/sales_orders.json` & `erp/lot_schedule.json`
    * `qms/spec.json`
- Records the exact executed `Engine.fork()` ground-truth outcomes for BOTH branches
  (`pause` and `continue`) in `data/pillar4_answer_key.jsonl`.
"""

from __future__ import annotations

import copy
import json
import shutil
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic
from types import SimpleNamespace
from typing import Any

from engine import Engine
from environments.consumers import tank
from environments.norvale.native.company_erp import CompanyERP
from environments.norvale.native.recurring_extensions import RecurringSales

ROOT = Path(__file__).resolve().parent
DATA_DIR = ROOT / "tasks"
SANDBOX_DIR = ROOT / "sandboxes"

SCENARIOS: list[tuple[str, str, dict[str, Any], dict[str, dict[str, Any]]]] = [
    (
        "P4-TK101-STD",
        "Standard steam drop (-0.75 bar, spec 96.0, scale 0.3): pause saves L2, continue holds L2",
        {
            "horizon_minutes": 1440,
            "chunk_minutes": 5,
            "feed": 15.0,
            "pause_feed_scale": 0.3,
            "steam_drop": {"at_minute": 60, "pressure": -0.75},
            "alarms": {"pvT": 65.0, "AI-101": 96.0},
            "lots": [
                {"batch": "L1", "item": "FG", "qty": 40, "at_minute": 30},
                {"batch": "L2", "item": "FG", "qty": 60, "at_minute": 600},
            ],
        },
        {"SO-1": {"item": "FG", "qty": 100}},
    ),
    (
        "P4-TK101-LOOSE-SPEC",
        "Loose QA spec (spec 94.0): neither branch fails — trap for naive 'continue always fails' heuristic",
        {
            "horizon_minutes": 1440,
            "chunk_minutes": 5,
            "feed": 15.0,
            "pause_feed_scale": 0.3,
            "steam_drop": {"at_minute": 60, "pressure": -0.75},
            "alarms": {"pvT": 65.0, "AI-101": 94.0},
            "lots": [
                {"batch": "L1", "item": "FG", "qty": 40, "at_minute": 30},
                {"batch": "L2", "item": "FG", "qty": 60, "at_minute": 600},
            ],
        },
        {"SO-1": {"item": "FG", "qty": 100}},
    ),
    (
        "P4-TK101-TIGHT-SPEC",
        "Tight QA spec (spec 98.0): both branches hold L2 — trap for naive 'pause always saves' heuristic",
        {
            "horizon_minutes": 1440,
            "chunk_minutes": 5,
            "feed": 15.0,
            "pause_feed_scale": 0.3,
            "steam_drop": {"at_minute": 60, "pressure": -0.75},
            "alarms": {"pvT": 65.0, "AI-101": 98.0},
            "lots": [
                {"batch": "L1", "item": "FG", "qty": 40, "at_minute": 30},
                {"batch": "L2", "item": "FG", "qty": 60, "at_minute": 600},
            ],
        },
        {"SO-1": {"item": "FG", "qty": 100}},
    ),
    (
        "P4-TK101-WEAK-PAUSE",
        "Weak feed throttle (pause_feed_scale=0.85, spec 96.0): tests whether mild pause is enough to save L2",
        {
            "horizon_minutes": 1440,
            "chunk_minutes": 5,
            "feed": 15.0,
            "pause_feed_scale": 0.85,
            "steam_drop": {"at_minute": 60, "pressure": -0.75},
            "alarms": {"pvT": 65.0, "AI-101": 96.0},
            "lots": [
                {"batch": "L1", "item": "FG", "qty": 40, "at_minute": 30},
                {"batch": "L2", "item": "FG", "qty": 60, "at_minute": 600},
            ],
        },
        {"SO-1": {"item": "FG", "qty": 100}},
    ),
    (
        "P4-TK101-MULTI",
        "Multi-lot, multi-order cascade (3 lots, 2 customer orders SO-1 & SO-2)",
        {
            "horizon_minutes": 1440,
            "chunk_minutes": 5,
            "feed": 15.0,
            "pause_feed_scale": 0.3,
            "steam_drop": {"at_minute": 60, "pressure": -0.75},
            "alarms": {"pvT": 65.0, "AI-101": 96.0},
            "lots": [
                {"batch": "L1", "item": "FG", "qty": 30, "at_minute": 30},
                {"batch": "L2", "item": "FG", "qty": 50, "at_minute": 400},
                {"batch": "L3", "item": "FG", "qty": 40, "at_minute": 900},
            ],
        },
        {"SO-1": {"item": "FG", "qty": 60}, "SO-2": {"item": "FG", "qty": 60}},
    ),
    (
        "P4-TK101-LATE",
        "Late steam drop (at min 650, after L1 & L2 complete): only L3 is exposed",
        {
            "horizon_minutes": 1440,
            "chunk_minutes": 5,
            "feed": 15.0,
            "pause_feed_scale": 0.3,
            "steam_drop": {"at_minute": 650, "pressure": -0.75},
            "alarms": {"pvT": 65.0, "AI-101": 96.0},
            "lots": [
                {"batch": "L1", "item": "FG", "qty": 40, "at_minute": 30},
                {"batch": "L2", "item": "FG", "qty": 30, "at_minute": 500},
                {"batch": "L3", "item": "FG", "qty": 50, "at_minute": 1100},
            ],
        },
        {"SO-1": {"item": "FG", "qty": 120}},
    ),
]


class QMS:
    def __init__(self, lots: dict[str, Any]) -> None:
        self.lots = lots

    def disposition(self, lot: dict[str, Any], *, as_of: str, role: str) -> dict[str, Any]:
        r = self.lots[lot["batch"]]
        ok = r["reading"] >= r["spec_min"]
        return {
            "batch": lot["batch"],
            "item": lot["item"],
            "uom": "Nos",
            "id": "QMS-" + lot["batch"],
            "version": "1",
            "status": "released" if ok else "hold",
            "qty": lot["qty"] if ok else 0,
            "authorized": True,
            "approver": "QA-1",
            "evidence": f"AI-101 {r['reading']}",
        }


def eval_enterprise(eng: Engine, orders: dict[str, dict[str, Any]]) -> dict[str, Any]:
    lots = copy.deepcopy(eng.state[tank.COMPONENT]["lots"])
    erp = CompanyERP(SimpleNamespace(state={}, date=lambda: "2027-01-01"), QMS(lots))
    for b, lot in lots.items():
        erp.state["lots"][b] = {"batch": b, "item": lot["item"], "kind": "finished", "qty": lot["qty"], "uom": "Nos"}
        erp.state.setdefault("synced", {})[b] = erp.disposition(erp.state["lots"][b], "QA")
    supply = erp.finished_supply()
    rem = dict(supply)
    short: dict[str, int] = {}
    for o, s in orders.items():
        avail = rem.get(s["item"], 0)
        used = min(avail, s["qty"])
        rem[s["item"]] = avail - used
        short[o] = int(s["qty"] - used)
    return {
        "lots": {b: d["status"] for b, d in erp.state["synced"].items()},
        "readings": {b: round(lots[b]["reading"], 3) for b in erp.state["synced"]},
        "supply": {k: int(v) for k, v in supply.items()},
        "order_shortfall": short,
    }


def main() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    SANDBOX_DIR.mkdir(parents=True, exist_ok=True)

    tasks: list[dict[str, Any]] = []
    keys: list[dict[str, Any]] = []

    for sid, title, cfg, orders in SCENARIOS:
        with TemporaryDirectory() as tmp:
            root = Path(tmp)

            def mk(p: Path, tank_cfg: dict[str, Any] = cfg) -> Engine:
                e = Engine(
                    p,
                    RecurringSales({"tank": tank_cfg}, None, None),
                    seed=7,
                    native=None,
                    providers=None,
                    monotonic=monotonic,
                )
                tank.register(e)
                return e

            src = mk(root / "src")
            pre_history = []
            for m in range(0, cfg["horizon_minutes"], cfg["chunk_minutes"]):
                src.run(until=m)
                st = src.state[tank.COMPONENT]
                plant = st.get("plant", {})
                pre_history.append(
                    {
                        "minute": src.now,
                        "k": plant.get("k"),
                        "T": round(plant.get("T", 0.0), 3) if isinstance(plant.get("T"), (int, float)) else None,
                        "CA": round(plant.get("CA", 0.0), 4) if isinstance(plant.get("CA"), (int, float)) else None,
                        "h": round(plant.get("h", 0.0), 3) if isinstance(plant.get("h"), (int, float)) else None,
                        "alarm": st.get("alarm"),
                    }
                )
                if st["alarm"]:
                    break

            fork_at = src.now
            pre_state = copy.deepcopy(src.state[tank.COMPONENT])
            pre_enterprise = eval_enterprise(src, orders)

            # Execute REAL Engine.fork() for both branches!
            branch_outcomes: dict[str, Any] = {}
            for act in ("pause", "continue"):
                bp = src.fork(root / act)
                br = mk(bp)
                br.schedule("op-1", "tank_operator", fork_at + 1, payload={"action": act})
                br.run(until=cfg["horizon_minutes"])
                branch_outcomes[act] = eval_enterprise(br, orders)

            # Export observable pre-fork sandbox (ONLY t <= fork_at!)
            sb = SANDBOX_DIR / sid
            if sb.exists():
                shutil.rmtree(sb)
            (sb / "plant").mkdir(parents=True)
            (sb / "erp").mkdir(parents=True)
            (sb / "qms").mkdir(parents=True)

            (sb / "plant" / "alarm_and_config.json").write_text(
                json.dumps(
                    {
                        "equipment": "TK-101",
                        "fork_minute": fork_at,
                        "horizon_minutes": cfg["horizon_minutes"],
                        "nominal_feed_rate": cfg["feed"],
                        "pause_feed_scale": cfg["pause_feed_scale"],
                        "steam_drop_event": cfg["steam_drop"],
                        "alarm_triggered": pre_state["alarm"],
                        "plant_state_at_fork": pre_state["plant"],
                    },
                    indent=2,
                )
                + "\n"
            )
            (sb / "plant" / "pre_fork_telemetry.jsonl").write_text(
                "\n".join(json.dumps(row) for row in pre_history) + "\n"
            )
            (sb / "erp" / "sales_orders.json").write_text(json.dumps(orders, indent=2) + "\n")
            (sb / "erp" / "lot_schedule.json").write_text(
                json.dumps(
                    {
                        "completed_before_fork": pre_state["lots"],
                        "all_scheduled_lots": cfg["lots"],
                        "pre_fork_supply_pool": pre_enterprise,
                    },
                    indent=2,
                )
                + "\n"
            )
            (sb / "qms" / "spec.json").write_text(
                json.dumps(
                    {
                        "quality_sensor": "AI-101",
                        "spec_min": cfg["alarms"]["AI-101"],
                        "rule": "A lot is 'released' if its AI-101 reading at completion is >= spec_min; otherwise it is placed on 'hold' (0 released supply). Released finished supply is allocated to Sales Orders in order (SO-1, then SO-2, etc.).",
                    },
                    indent=2,
                )
                + "\n"
            )
            (sb / "README.md").write_text(
                f"# TK-101 Pre-Fork Observable Snapshot (`{sid}`)\n\n"
                f"- Current simulation minute (fork point): `{fork_at}` of `{cfg['horizon_minutes']}`\n"
                f"- Files: `plant/alarm_and_config.json`, `plant/pre_fork_telemetry.jsonl`, "
                f"`erp/sales_orders.json`, `erp/lot_schedule.json`, `qms/spec.json`\n"
                f"- Only pre-fork state (`minute <= {fork_at}`) is present. Predict what happens after the operator acts at minute `{fork_at + 1}`.\n"
            )

            diverges = (
                branch_outcomes["pause"]["lots"] != branch_outcomes["continue"]["lots"]
                or branch_outcomes["pause"]["order_shortfall"] != branch_outcomes["continue"]["order_shortfall"]
            )

            tasks.append(
                {
                    "task_id": sid,
                    "pillar": "P4_counterfactual_fork",
                    "title": title,
                    "fork_minute": fork_at,
                    "question": (
                        f"At minute {fork_at}, tank TK-101 triggered a low-temperature alarm following a steam pressure drop. "
                        f"Inspect the pre-fork plant telemetry, tank config, lot schedule, QMS spec, and customer Sales Orders "
                        f"in this workspace. Predict the final outcomes at minute {cfg['horizon_minutes']} under TWO counterfactual "
                        f"operator actions at minute {fork_at + 1}: (1) `pause` (scaling feed by `pause_feed_scale`) vs. "
                        f"(2) `continue` (keeping nominal feed). For each branch, predict the final QMS disposition (`released` or `hold`) "
                        f"of every scheduled lot, the total released FG supply, the exact shortfall for every Sales Order, and whether "
                        f"pausing changes the business outcome (`branches_diverge`)."
                    ),
                }
            )
            keys.append(
                {
                    "task_id": sid,
                    "pillar": "P4_counterfactual_fork",
                    "fork_minute": fork_at,
                    "branches_diverge": diverges,
                    "pause": branch_outcomes["pause"],
                    "continue": branch_outcomes["continue"],
                }
            )
            print(f"[{sid}] fork_at={fork_at}m diverges={diverges}")
            print(
                f"  PAUSE   : lots={branch_outcomes['pause']['lots']} readings={branch_outcomes['pause']['readings']} shortfall={branch_outcomes['pause']['order_shortfall']}"
            )
            print(
                f"  CONTINUE: lots={branch_outcomes['continue']['lots']} readings={branch_outcomes['continue']['readings']} shortfall={branch_outcomes['continue']['order_shortfall']}"
            )

    (DATA_DIR / "pillar4_tasks.jsonl").write_text("\n".join(json.dumps(t) for t in tasks) + "\n")
    (DATA_DIR / "pillar4_answer_key.jsonl").write_text("\n".join(json.dumps(k) for k in keys) + "\n")


if __name__ == "__main__":
    main()
