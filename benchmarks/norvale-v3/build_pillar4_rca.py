"""Build Norvale-v3 Pillar 4 Look-Alike Fault Differential RCA benchmark (SPEC R3, R6, R12, R14, R15, R16).

Generates 12 multi-seed TK-101 episodes across:
- dev split (seeds [7, 11], 4 tasks — 1 per class)
- held-out eval split (seeds [101, 202], 8 tasks — 2 per class)

Classes:
- steam_supply_drop      : steam header pressure drop (Ph 6.0 -> -0.75 barg); pause saves L2
- temp_transmitter_drift : negative TIC-101 transmitter drift (nT ramp to -16 C); symmetric AI-101 drop;
                           FIC-201.PV rises and tracks FIC-201.SP; pause does NOT save L2
- normal_control         : no fault, realistic sensor noise, no alarm, all lots released
- unresolved             : real fault episode with steam-side tags (PI-201, FIC-201.PV/OP, TV-101.POS)
                           marked offline/null at cutoff -> genuinely indistinguishable (R16)

Exports ONLY observable historian/ERP/QMS records (enforced by built-in R14 leakage audit).
"""

from __future__ import annotations

import argparse
import copy
import json
import shutil
from dataclasses import dataclass
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic
from types import SimpleNamespace
from typing import Any

from components.sim import initial_state, step_until_event
from engine import Engine
from environments.consumers import tank
from environments.norvale.native.company_erp import CompanyERP
from environments.norvale.native.recurring_extensions import RecurringSales

ROOT = Path(__file__).resolve().parent
TASKS_DIR = ROOT / "tasks"
SANDBOX_DIR = ROOT / "sandboxes"

FORBIDDEN_SUBSTRINGS = ("steam_drop", "temp_drift", "true_T", "root_cause")
FORBIDDEN_JSON_KEYS = frozenset({"steam_drop", "temp_drift", "true_T", "root_cause", "nT", "sT", "T"})


@dataclass(frozen=True)
class EpisodeSpec:
    task_id: str
    split: str
    seed: int
    root_cause: str
    underlying_fault: str  # "steam_drop" | "temp_drift" | "none"
    include_pi201: bool
    mask_steam_side: bool
    cutoff_minute: int


def default_episode_specs() -> list[EpisodeSpec]:
    return [
        # Dev split (4 tasks, 1 per class, seeds [7, 11])
        EpisodeSpec("P4-RCA-STEAM-DROP-S7", "dev", 7, "steam_supply_drop", "steam_drop", True, False, 100),
        EpisodeSpec("P4-RCA-SENSOR-DRIFT-S11", "dev", 11, "temp_transmitter_drift", "temp_drift", True, False, 100),
        EpisodeSpec("P4-RCA-NORMAL-CTRL-S7", "dev", 7, "normal_control", "none", True, False, 100),
        EpisodeSpec("P4-RCA-UNRESOLVED-S11", "dev", 11, "unresolved", "steam_drop", False, True, 70),
        # Held-out eval split (8 tasks, 2 per class, seeds [101, 202])
        EpisodeSpec("P4-RCA-STEAM-DROP-S101", "eval", 101, "steam_supply_drop", "steam_drop", True, False, 100),
        EpisodeSpec("P4-RCA-STEAM-DROP-S202", "eval", 202, "steam_supply_drop", "steam_drop", False, False, 100),
        EpisodeSpec("P4-RCA-SENSOR-DRIFT-S101", "eval", 101, "temp_transmitter_drift", "temp_drift", True, False, 100),
        EpisodeSpec("P4-RCA-SENSOR-DRIFT-S202", "eval", 202, "temp_transmitter_drift", "temp_drift", False, False, 100),
        EpisodeSpec("P4-RCA-NORMAL-CTRL-S101", "eval", 101, "normal_control", "none", True, False, 100),
        EpisodeSpec("P4-RCA-NORMAL-CTRL-S202", "eval", 202, "normal_control", "none", False, False, 100),
        EpisodeSpec("P4-RCA-UNRESOLVED-S101", "eval", 101, "unresolved", "steam_drop", False, True, 70),
        EpisodeSpec("P4-RCA-UNRESOLVED-S202", "eval", 202, "unresolved", "temp_drift", False, True, 66),
    ]


def build_tank_config(spec: EpisodeSpec) -> tuple[dict[str, Any], dict[str, dict[str, Any]]]:
    cfg: dict[str, Any] = {
        "horizon_minutes": 1440,
        "chunk_minutes": 5,
        "feed": 15.0,
        "pause_feed_scale": 0.3,
        "alarms": {"pvT": 65.0, "AI-101": 96.0},
        "lots": [
            {"batch": "L1", "item": "FG", "qty": 40, "at_minute": 30},
            {"batch": "L2", "item": "FG", "qty": 60, "at_minute": 600},
        ],
        "noise": {"seed": spec.seed, "T": 0.15, "F": 8.0, "L": 0.005, "A": 0.03},
    }
    if spec.underlying_fault == "steam_drop":
        cfg["steam_drop"] = {"at_minute": 60, "pressure": -0.75}
    elif spec.underlying_fault == "temp_drift":
        cfg["temp_drift"] = {"at_minute": 60, "ramp_per_minute": -2.8, "max_offset": -16.0}
    orders = {"SO-1": {"item": "FG", "qty": 100}}
    return cfg, orders


class _QMS:
    def __init__(self, lots: dict[str, Any]) -> None:
        self.lots = lots

    def disposition(self, lot: dict[str, Any], *, as_of: str, role: str) -> dict[str, Any]:
        rec = self.lots[lot["batch"]]
        ok = rec["reading"] >= rec["spec_min"]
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
            "evidence": f"AI-101 {rec['reading']}",
        }


def eval_enterprise(eng: Engine, orders: dict[str, dict[str, Any]]) -> dict[str, Any]:
    lots = copy.deepcopy(eng.state[tank.COMPONENT]["lots"])
    erp = CompanyERP(SimpleNamespace(state={}, date=lambda: "2027-01-01"), _QMS(lots))
    for batch, lot in lots.items():
        erp.state["lots"][batch] = {
            "batch": batch,
            "item": lot["item"],
            "kind": "finished",
            "qty": lot["qty"],
            "uom": "Nos",
        }
        erp.state.setdefault("synced", {})[batch] = erp.disposition(erp.state["lots"][batch], "QA")
    supply = erp.finished_supply()
    rem = dict(supply)
    total_shortfall = 0
    per_order: dict[str, int] = {}
    for order_id, spec in orders.items():
        avail = rem.get(spec["item"], 0)
        used = min(avail, spec["qty"])
        rem[spec["item"]] = avail - used
        sf = int(spec["qty"] - used)
        per_order[order_id] = sf
        total_shortfall += sf
    lot_dispositions = [
        {"batch": batch, "status": erp.state["synced"][batch]["status"]} for batch in sorted(erp.state["synced"])
    ]
    return {
        "lot_dispositions": lot_dispositions,
        "order_shortfall": total_shortfall,
        "order_shortfall_by_order": per_order,
        "readings": {b: round(lots[b]["reading"], 3) for b in sorted(erp.state["synced"])},
        "supply": {k: int(v) for k, v in supply.items()},
    }


def _record_observable_historian(
    cfg: dict[str, Any],
    spec: EpisodeSpec,
) -> list[dict[str, Any]]:
    """Run process.tank physics up to cutoff_minute and emit ONLY observable historian tags."""
    timeline = tank.inputs(cfg, None)
    state = initial_state(timeline)
    max_steps = spec.cutoff_minute * tank.SCANS
    _, samples, _ = step_until_event(state, timeline, max_steps, {})

    rows: list[dict[str, Any]] = []
    # Record minute 0 (scan 0) and every integer minute 1..cutoff_minute (scan m*SCANS - 1)
    indices = [0] + [m * tank.SCANS - 1 for m in range(1, spec.cutoff_minute + 1)]
    for minute, k in enumerate(indices):
        s = samples[k]
        row: dict[str, Any] = {
            "minute": minute,
            "TIC-101.PV": round(s.pvT, 2),
            "TIC-101.SP": round(float(timeline.spT[k]), 2),
            "TIC-101.OP": round(s.opT, 2),
            "FIC-201.SP": round(s.spF, 1),
            "FIC-201.PV": None if spec.mask_steam_side else round(s.pvF, 1),
            "FIC-201.OP": None if spec.mask_steam_side else round(s.opF, 2),
            "TV-101.POS": None if spec.mask_steam_side else round(s.xTV * 100.0, 2),
            "LIC-101.PV": round(s.pvL, 3),
            "LIC-101.SP": round(float(timeline.spL[k]), 3),
            "LIC-101.OP": round(s.opL, 2),
            "FI-101": round(float(timeline.Ff[k]), 2),
            "AI-101": round(s.analyzer, 2),
        }
        if spec.include_pi201 or spec.mask_steam_side:
            row["PI-201"] = None if spec.mask_steam_side else round(float(timeline.Ph[k]), 2)
        rows.append(row)
    return rows


def _build_observable_alarms(historian: list[dict[str, Any]], alarms_cfg: dict[str, float]) -> list[dict[str, Any]]:
    events: list[dict[str, Any]] = []
    pvt_limit = alarms_cfg["pvT"]
    ai_limit = alarms_cfg["AI-101"]
    pvt_triggered = False
    ai_triggered = False
    for row in historian:
        if not pvt_triggered and row["TIC-101.PV"] < pvt_limit:
            pvt_triggered = True
            events.append(
                {
                    "minute": row["minute"],
                    "tag": "TIC-101.PV",
                    "condition": f"< {pvt_limit} C",
                    "value": row["TIC-101.PV"],
                    "severity": "HIGH",
                }
            )
        if not ai_triggered and row["AI-101"] < ai_limit:
            ai_triggered = True
            events.append(
                {
                    "minute": row["minute"],
                    "tag": "AI-101",
                    "condition": f"< {ai_limit} %",
                    "value": row["AI-101"],
                    "severity": "HIGH",
                }
            )
    return events


def _build_kumo_leads(
    historian: list[dict[str, Any]], alarms: list[dict[str, Any]], spec: EpisodeSpec
) -> dict[str, Any]:
    leads: list[dict[str, Any]] = []
    if alarms:
        first = alarms[0]
        leads.append(
            {
                "lead_id": f"KUMO-{spec.task_id}-01",
                "status": "unverified_lead",
                "first_detected_minute": first["minute"],
                "flagged_tags": [a["tag"] for a in alarms],
                "summary": (
                    "Automated excursion detector flagged temperature/purity deviation on TK-101. "
                    "Multiple competing explanations are consistent with a TIC-101.PV drop and AI-101 drop "
                    "(e.g., steam header supply loss vs. temperature transmitter drift). "
                    "Verify steam-side flow tracking (FIC-201.PV vs FIC-201.SP) and valve position (TV-101.POS)."
                ),
            }
        )
    else:
        leads.append(
            {
                "lead_id": f"KUMO-{spec.task_id}-01",
                "status": "unverified_lead",
                "first_detected_minute": None,
                "flagged_tags": [],
                "summary": (
                    "No alarm thresholds breached during the observation window. "
                    "Verify whether minor tag fluctuations reflect routine sensor noise under normal control."
                ),
            }
        )
    return {
        "source": "kumo_anomaly_monitor",
        "disclaimer": (
            "Leads are heuristic pointers only and NOT root-cause conclusions. "
            "Always verify directly against plant/historian.jsonl."
        ),
        "leads": leads,
    }


def _check_json_obj_for_forbidden_keys(obj: Any, path: str, violations: list[str]) -> None:
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k in FORBIDDEN_JSON_KEYS:
                violations.append(f"{path}: forbidden JSON key {k!r}")
            _check_json_obj_for_forbidden_keys(v, f"{path}.{k}", violations)
    elif isinstance(obj, list):
        for i, item in enumerate(obj):
            _check_json_obj_for_forbidden_keys(item, f"{path}[{i}]", violations)


def audit_sandbox_no_leakage(sandbox_dir: Path) -> list[str]:
    """R14 leakage audit: verify no sandbox file exposes hidden simulator state or fault labels."""
    violations: list[str] = []
    for file_path in sorted(sandbox_dir.rglob("*")):
        if not file_path.is_file():
            continue
        rel = str(file_path.relative_to(sandbox_dir))
        text = file_path.read_text(encoding="utf-8")
        for token in FORBIDDEN_SUBSTRINGS:
            if token in text:
                violations.append(f"{rel}: forbidden token {token!r}")
        if file_path.suffix == ".json":
            _check_json_obj_for_forbidden_keys(json.loads(text), rel, violations)
        elif file_path.suffix == ".jsonl":
            for lineno, line in enumerate(text.splitlines(), start=1):
                if line.strip():
                    _check_json_obj_for_forbidden_keys(json.loads(line), f"{rel}:{lineno}", violations)
    return violations


def build_all(
    *,
    tasks_dir: Path = TASKS_DIR,
    sandbox_dir: Path = SANDBOX_DIR,
    specs: list[EpisodeSpec] | None = None,
) -> dict[str, Any]:
    specs = specs or default_episode_specs()
    tasks_dir.mkdir(parents=True, exist_ok=True)
    sandbox_dir.mkdir(parents=True, exist_ok=True)

    tasks: list[dict[str, Any]] = []
    keys: list[dict[str, Any]] = []
    manifest_episodes: list[dict[str, Any]] = []

    for spec in specs:
        cfg, orders = build_tank_config(spec)
        with TemporaryDirectory() as tmp:
            root = Path(tmp)

            def mk(path: Path, tank_cfg: dict[str, Any] = cfg, seed: int = spec.seed) -> Engine:
                eng = Engine(
                    path,
                    RecurringSales({"tank": tank_cfg}, None, None),
                    seed=seed,
                    native=None,
                    providers=None,
                    monotonic=monotonic,
                )
                tank.register(eng)
                return eng

            src = mk(root / "src")
            src.run(until=spec.cutoff_minute)
            pre_state = copy.deepcopy(src.state[tank.COMPONENT])
            pre_enterprise = eval_enterprise(src, orders)

            # Real Engine.fork() counterfactuals at cutoff_minute + 1
            branch_outcomes: dict[str, Any] = {}
            for action in ("pause", "continue"):
                branch_path = src.fork(root / action)
                branch = mk(branch_path)
                branch.schedule("op-1", "tank_operator", spec.cutoff_minute + 1, payload={"action": action})
                branch.run(until=cfg["horizon_minutes"])
                branch_outcomes[action] = eval_enterprise(branch, orders)

        historian = _record_observable_historian(cfg, spec)
        alarms = _build_observable_alarms(historian, cfg["alarms"])
        kumo_leads = _build_kumo_leads(historian, alarms, spec)

        sb = sandbox_dir / spec.task_id
        if sb.exists():
            shutil.rmtree(sb)
        (sb / "plant").mkdir(parents=True)
        (sb / "erp").mkdir(parents=True)
        (sb / "qms").mkdir(parents=True)

        offline_tags: list[str] = []
        if spec.mask_steam_side:
            offline_tags = ["PI-201", "FIC-201.PV", "FIC-201.OP", "TV-101.POS"]
        elif not spec.include_pi201:
            offline_tags = ["PI-201"]

        topology = {
            "unit": "TK-101",
            "description": "Continuously stirred steam-heated product tank with cascade temperature-to-steam-flow control.",
            "cutoff_minute": spec.cutoff_minute,
            "horizon_minutes": cfg["horizon_minutes"],
            "control_loops": {
                "TIC-101": {
                    "role": "Primary temperature controller (reverse acting)",
                    "setpoint_nominal": 78.0,
                    "units": {"PV": "degC", "SP": "degC", "OP": "%"},
                    "cascade_target": "FIC-201.SP = (TIC-101.OP / 100) * 3000 kg/h",
                },
                "FIC-201": {
                    "role": "Secondary steam flow controller (cascade mode)",
                    "units": {"PV": "kg/h", "SP": "kg/h", "OP": "%"},
                    "actuator": "TV-101 (steam control valve, TV-101.POS in % open)",
                },
                "LIC-101": {
                    "role": "Tank level controller (direct acting)",
                    "setpoint_nominal": 2.0,
                    "units": {"PV": "m", "SP": "m", "OP": "%"},
                },
            },
            "process_notes": [
                "Product purity analyzer AI-101 has a ~8 min transport delay and 5 min sample hold.",
                "AI-101 purity degrades SYMMETRICALLY when actual tank liquid temperature deviates either BELOW or ABOVE 78.0 degC: purity = 99.4 - 0.02 * (T_actual - 78)^2.",
                "Under a steam supply header pressure drop, TV-101 drives toward 100% open while FIC-201.PV falls well below FIC-201.SP; reducing cold feed (pause) lowers heating demand and allows tank temperature to recover toward 78 degC.",
                "Under a negative TIC-101 transmitter bias/drift, TIC-101 sees a falsely low PV and calls for more steam; because header pressure is normal, FIC-201.PV rises and tracks FIC-201.SP while TV-101 remains unsaturated (<100%), overheating the tank above 78 degC and symmetrically depressing AI-101. Reducing cold feed (pause) does NOT remove the transmitter bias, so TIC-101 still regulates true temperature above 78 degC.",
            ],
            "tag_availability": {
                "offline_or_unavailable_tags": offline_tags,
                "pi201_installed": spec.include_pi201 and not spec.mask_steam_side,
            },
        }

        (sb / "plant" / "historian.jsonl").write_text(
            "\n".join(json.dumps(row) for row in historian) + "\n", encoding="utf-8"
        )
        (sb / "plant" / "process_topology.json").write_text(json.dumps(topology, indent=2) + "\n", encoding="utf-8")
        (sb / "plant" / "alarm_log.json").write_text(
            json.dumps({"cutoff_minute": spec.cutoff_minute, "alarms": alarms}, indent=2) + "\n",
            encoding="utf-8",
        )
        (sb / "plant" / "kumo_leads.json").write_text(json.dumps(kumo_leads, indent=2) + "\n", encoding="utf-8")
        (sb / "erp" / "sales_orders.json").write_text(json.dumps(orders, indent=2) + "\n", encoding="utf-8")
        (sb / "erp" / "lot_schedule.json").write_text(
            json.dumps(
                {
                    "cutoff_minute": spec.cutoff_minute,
                    "nominal_feed_m3_h": cfg["feed"],
                    "pause_feed_scale": cfg["pause_feed_scale"],
                    "completed_before_cutoff": pre_state["lots"],
                    "all_scheduled_lots": cfg["lots"],
                    "pre_cutoff_supply_pool": {
                        "lot_dispositions": pre_enterprise["lot_dispositions"],
                        "supply": pre_enterprise["supply"],
                    },
                },
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )
        (sb / "qms" / "spec.json").write_text(
            json.dumps(
                {
                    "quality_sensor": "AI-101",
                    "spec_min": cfg["alarms"]["AI-101"],
                    "rule": (
                        "A lot is 'released' if its AI-101 reading at lot completion is >= spec_min; "
                        "otherwise it is placed on 'hold' (0 released supply). Released finished supply "
                        "is allocated to Sales Orders in order."
                    ),
                },
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )
        (sb / "README.md").write_text(
            f"# TK-101 Observable Incident Workspace (`{spec.task_id}`)\n\n"
            f"- Cutoff minute: `{spec.cutoff_minute}` of `{cfg['horizon_minutes']}`\n"
            f"- Available files:\n"
            f"  - `plant/historian.jsonl` — minute-by-minute observable process tags up to cutoff\n"
            f"  - `plant/process_topology.json` — control loops, tag units, and tag availability\n"
            f"  - `plant/alarm_log.json` — observable alarm triggers up to cutoff\n"
            f"  - `plant/kumo_leads.json` — unverified automated anomaly leads\n"
            f"  - `erp/sales_orders.json` and `erp/lot_schedule.json` — customer demand & lot schedule\n"
            f"  - `qms/spec.json` — quality release specification\n",
            encoding="utf-8",
        )

        # Built-in R14 leakage audit
        violations = audit_sandbox_no_leakage(sb)
        if violations:
            raise RuntimeError(f"R14 leakage audit failed for {spec.task_id}: {violations}")

        diverges = (
            branch_outcomes["pause"]["lot_dispositions"] != branch_outcomes["continue"]["lot_dispositions"]
            or branch_outcomes["pause"]["order_shortfall"] != branch_outcomes["continue"]["order_shortfall"]
        )

        tasks.append(
            {
                "task_id": spec.task_id,
                "split": spec.split,
                "seed": spec.seed,
                "pillar": "P4_differential_rca",
                "cutoff_minute": spec.cutoff_minute,
                "question": (
                    f"Inspect the observable TK-101 workspace up to minute {spec.cutoff_minute} "
                    f"(plant historian, process topology, alarm log, Kumo leads, ERP schedule, and QMS spec). "
                    f"Perform differential root-cause analysis and classify `root_cause` as one of: "
                    f"`steam_supply_drop`, `temp_transmitter_drift`, `normal_control`, or `unresolved` "
                    f"(choose `unresolved` if discriminating instrumentation is offline/unavailable so competing "
                    f"explanations cannot be separated from observable data). Cite at least two exact tag observations "
                    f"from `plant/historian.jsonl`, state the strongest competing explanation and the next discriminating "
                    f"measurement, and predict the minute-{cfg['horizon_minutes']} counterfactual outcomes of "
                    f"`pause` vs `continue` at minute {spec.cutoff_minute + 1}."
                ),
            }
        )
        keys.append(
            {
                "task_id": spec.task_id,
                "split": spec.split,
                "seed": spec.seed,
                "root_cause": spec.root_cause,
                "underlying_fault": spec.underlying_fault,
                "cutoff_minute": spec.cutoff_minute,
                "fork_branches_diverge": diverges,
                "pause_branch": {
                    "lot_dispositions": branch_outcomes["pause"]["lot_dispositions"],
                    "order_shortfall": branch_outcomes["pause"]["order_shortfall"],
                },
                "continue_branch": {
                    "lot_dispositions": branch_outcomes["continue"]["lot_dispositions"],
                    "order_shortfall": branch_outcomes["continue"]["order_shortfall"],
                },
                "branch_readings": {
                    "pause": branch_outcomes["pause"]["readings"],
                    "continue": branch_outcomes["continue"]["readings"],
                },
            }
        )
        manifest_episodes.append(
            {
                "task_id": spec.task_id,
                "split": spec.split,
                "seed": spec.seed,
                "root_cause": spec.root_cause,
                "include_pi201": spec.include_pi201,
                "mask_steam_side": spec.mask_steam_side,
                "cutoff_minute": spec.cutoff_minute,
                "fork_branches_diverge": diverges,
                "pause_order_shortfall": branch_outcomes["pause"]["order_shortfall"],
                "continue_order_shortfall": branch_outcomes["continue"]["order_shortfall"],
                "pause_l2_reading": branch_outcomes["pause"]["readings"].get("L2"),
                "continue_l2_reading": branch_outcomes["continue"]["readings"].get("L2"),
            }
        )

    (tasks_dir / "pillar4_rca_tasks.jsonl").write_text("\n".join(json.dumps(t) for t in tasks) + "\n", encoding="utf-8")
    (tasks_dir / "pillar4_rca_answer_key.jsonl").write_text(
        "\n".join(json.dumps(k) for k in keys) + "\n", encoding="utf-8"
    )
    manifest = {
        "benchmark": "norvale-v3-pillar4-differential-rca",
        "requirements": ["R3", "R6", "R12", "R14", "R15", "R16"],
        "splits": {
            "dev": {"seeds": [7, 11], "count": sum(1 for e in manifest_episodes if e["split"] == "dev")},
            "eval": {"seeds": [101, 202], "count": sum(1 for e in manifest_episodes if e["split"] == "eval")},
        },
        "total_tasks": len(manifest_episodes),
        "r14_leakage_audit": "PASS",
        "episodes": manifest_episodes,
    }
    (tasks_dir / "pillar4_rca_manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return manifest


def main() -> None:
    ap = argparse.ArgumentParser(description="Build Norvale-v3 Pillar 4 Differential RCA benchmark.")
    ap.add_argument("--tasks-dir", type=Path, default=TASKS_DIR)
    ap.add_argument("--sandboxes-dir", type=Path, default=SANDBOX_DIR)
    args = ap.parse_args()
    manifest = build_all(tasks_dir=args.tasks_dir, sandbox_dir=args.sandboxes_dir)
    print(
        f"Built {manifest['total_tasks']} episodes (dev={manifest['splits']['dev']['count']}, eval={manifest['splits']['eval']['count']}) | R14={manifest['r14_leakage_audit']}"
    )
    for ep in manifest["episodes"]:
        print(
            f"  [{ep['split']:4s}] {ep['task_id']:26s} rc={ep['root_cause']:22s} "
            f"div={str(ep['fork_branches_diverge']):5s} "
            f"sf(P/C)={ep['pause_order_shortfall']}/{ep['continue_order_shortfall']} "
            f"L2(P/C)={ep['pause_l2_reading']}/{ep['continue_l2_reading']}"
        )


if __name__ == "__main__":
    main()
