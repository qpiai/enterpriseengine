"""Contract tests for Pillar 4 Look-Alike Fault Differential RCA (SPEC R3, R6, R12, R14, R15, R16)."""

from __future__ import annotations

import json
import sys
import tracemalloc
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic

ROOT = Path(__file__).resolve().parent.parent
V3_DIR = ROOT / "benchmarks" / "norvale-v3"
if str(V3_DIR) not in sys.path:
    sys.path.insert(0, str(V3_DIR))

import build_pillar4_rca as builder  # noqa: E402
import grade_pillar4_rca as grader  # noqa: E402
from components.sim import initial_state, step_until_event  # noqa: E402
from engine import Engine  # noqa: E402
from environments.consumers import tank  # noqa: E402
from environments.norvale.native.recurring_extensions import RecurringSales  # noqa: E402


class TestFaultSeries(unittest.TestCase):
    def test_determinism_and_ramp_clamping(self):
        neg = tank._FaultSeries(
            length=100,
            base=10.0,
            at_scan=20,
            step_offset=-1.0,
            ramp_per_scan=-0.5,
            max_offset=-5.0,
        )
        self.assertEqual(neg[0], 10.0)
        self.assertEqual(neg[19], 10.0)
        self.assertEqual(neg[20], 9.0)
        self.assertEqual(neg[24], 7.0)
        self.assertEqual(neg[50], 5.0)  # clamped at base + max_offset = 10 - 5

        pos = tank._FaultSeries(
            length=100,
            base=0.0,
            at_scan=10,
            step_offset=0.5,
            ramp_per_scan=1.0,
            max_offset=4.0,
        )
        self.assertEqual(pos[9], 0.0)
        self.assertEqual(pos[10], 0.5)
        self.assertEqual(pos[20], 4.0)

        # Positive magnitude max_offset with negative ramp also clamps safely
        neg_mag = tank._FaultSeries(
            length=100,
            base=0.0,
            at_scan=10,
            ramp_per_scan=-1.0,
            max_offset=4.0,
        )
        self.assertEqual(neg_mag[20], -4.0)

        with self.assertRaises(IndexError):
            _ = neg[100]
        with self.assertRaises(IndexError):
            _ = neg[-1]

    def test_noise_determinism_and_zero_mean(self):
        s1 = tank._FaultSeries(length=2000, noise_std=0.25, noise_seed=42, channel_tag=1)
        s2 = tank._FaultSeries(length=2000, noise_std=0.25, noise_seed=42, channel_tag=1)
        s3 = tank._FaultSeries(length=2000, noise_std=0.25, noise_seed=42, channel_tag=2)
        vals1 = [s1[i] for i in range(2000)]
        vals2 = [s2[i] for i in range(2000)]
        vals3 = [s3[i] for i in range(2000)]
        self.assertEqual(vals1, vals2)
        self.assertNotEqual(vals1[:20], vals3[:20])
        mean = sum(vals1) / len(vals1)
        self.assertLess(abs(mean), 0.05)

    def test_o1_memory_on_long_horizon(self):
        cfg = {
            "horizon_minutes": 30 * 1440,
            "chunk_minutes": 5,
            "feed": 15.0,
            "pause_feed_scale": 0.3,
            "temp_drift": {"at_minute": 60, "ramp_per_minute": -2.8, "max_offset": -16.0},
            "noise": {"seed": 7, "T": 0.15, "F": 8.0, "L": 0.005, "A": 0.03},
        }
        tracemalloc.start()
        tl = tank.inputs(cfg, {"action": "pause", "k": 100})
        peak = tracemalloc.get_traced_memory()[1]
        tracemalloc.stop()
        self.assertLess(peak, 100_000)
        self.assertEqual(len(tl.nT), 30 * 1440 * tank.SCANS)
        self.assertAlmostEqual(tl.Ph[0], 6.0)
        self.assertAlmostEqual(tl.Ph[259_199], 6.0)


class TestLookAlikePhysicsAndFork(unittest.TestCase):
    def _base_cfg(self, seed: int = 7) -> dict:
        return {
            "horizon_minutes": 1440,
            "chunk_minutes": 5,
            "feed": 15.0,
            "pause_feed_scale": 0.3,
            "alarms": {"pvT": 65.0, "AI-101": 96.0},
            "lots": [
                {"batch": "L1", "item": "FG", "qty": 40, "at_minute": 30},
                {"batch": "L2", "item": "FG", "qty": 60, "at_minute": 600},
            ],
            "noise": {"seed": seed, "T": 0.15, "F": 8.0, "L": 0.005, "A": 0.03},
        }

    def test_look_alike_pvT_and_AI101_drop_while_steam_flow_diverges(self):
        steam_cfg = {**self._base_cfg(101), "steam_drop": {"at_minute": 60, "pressure": -0.75}}
        drift_cfg = {
            **self._base_cfg(101),
            "temp_drift": {"at_minute": 60, "ramp_per_minute": -2.8, "max_offset": -16.0},
        }

        def run_100m(cfg):
            tl = tank.inputs(cfg, None)
            st = initial_state(tl)
            _, hist, _ = step_until_event(st, tl, 100 * tank.SCANS, {})
            return hist

        h_steam = run_100m(steam_cfg)
        h_drift = run_100m(drift_cfg)

        # Both experience a pvT dip below 65 C and a symmetric AI-101 drop below 96 %
        self.assertLess(min(r.pvT for r in h_steam), 65.0)
        self.assertLess(min(r.pvT for r in h_drift), 65.0)
        self.assertLess(h_steam[-1].analyzer, 96.0)
        self.assertLess(h_drift[-1].analyzer, 96.0)

        # Discriminating steam-side signature:
        # steam_drop: starved steam flow (pvF << spF) and saturated valve (xTV ~ 1.0)
        self.assertLess(h_steam[-1].pvF, h_steam[-1].spF - 1500.0)
        self.assertGreater(h_steam[-1].xTV, 0.99)

        # temp_drift: steam flow rises and tracks spF (|pvF - spF| < 100) and valve stays unsaturated
        self.assertLess(abs(h_drift[-1].pvF - h_drift[-1].spF), 100.0)
        self.assertGreater(h_drift[-1].pvF, 1900.0)
        self.assertLess(h_drift[-1].xTV, 0.80)

    def test_engine_fork_opposite_pause_effects(self):
        orders = {"SO-1": {"item": "FG", "qty": 100}}

        def run_fork(cfg: dict) -> tuple[dict, dict]:
            with TemporaryDirectory() as tmp:
                root = Path(tmp)

                def mk(path: Path) -> Engine:
                    eng = Engine(
                        path,
                        RecurringSales({"tank": cfg}, None, None),
                        seed=7,
                        native=None,
                        providers=None,
                        monotonic=monotonic,
                    )
                    tank.register(eng)
                    return eng

                src = mk(root / "src")
                src.run(until=100)
                out = {}
                for action in ("pause", "continue"):
                    bp = src.fork(root / action)
                    br = mk(bp)
                    br.schedule("op-1", "tank_operator", 101, payload={"action": action})
                    br.run(until=cfg["horizon_minutes"])
                    out[action] = builder.eval_enterprise(br, orders)
                return out["pause"], out["continue"]

        # 1. Steam drop: pause saves L2 (shortfall 0), continue holds L2 (shortfall 60)
        p_steam, c_steam = run_fork({**self._base_cfg(7), "steam_drop": {"at_minute": 60, "pressure": -0.75}})
        self.assertEqual(p_steam["order_shortfall"], 0)
        self.assertEqual(c_steam["order_shortfall"], 60)

        # 2. Temp transmitter drift: pause does NOT save L2 (both hold L2, shortfall 60)
        p_drift, c_drift = run_fork(
            {**self._base_cfg(7), "temp_drift": {"at_minute": 60, "ramp_per_minute": -2.8, "max_offset": -16.0}}
        )
        self.assertEqual(p_drift["order_shortfall"], 60)
        self.assertEqual(c_drift["order_shortfall"], 60)

        # 3. Normal control: both release all lots (shortfall 0)
        p_norm, c_norm = run_fork(self._base_cfg(7))
        self.assertEqual(p_norm["order_shortfall"], 0)
        self.assertEqual(c_norm["order_shortfall"], 0)


class TestR14LeakageAuditAndGrader(unittest.TestCase):
    def _make_mini_sandbox(self, root: Path) -> tuple[dict[str, dict], Path]:
        """Build 4 lightweight sandboxes (1 per class) in a temp dir for fast grader + R14 tests."""
        sb_dir = root / "sandboxes"
        keys = {
            "T-STEAM": {
                "task_id": "T-STEAM",
                "split": "dev",
                "root_cause": "steam_supply_drop",
                "fork_branches_diverge": True,
                "pause_branch": {
                    "lot_dispositions": [{"batch": "L1", "status": "released"}, {"batch": "L2", "status": "released"}],
                    "order_shortfall": 0,
                },
                "continue_branch": {
                    "lot_dispositions": [{"batch": "L1", "status": "released"}, {"batch": "L2", "status": "hold"}],
                    "order_shortfall": 60,
                },
            },
            "T-DRIFT": {
                "task_id": "T-DRIFT",
                "split": "dev",
                "root_cause": "temp_transmitter_drift",
                "fork_branches_diverge": False,
                "pause_branch": {
                    "lot_dispositions": [{"batch": "L1", "status": "released"}, {"batch": "L2", "status": "hold"}],
                    "order_shortfall": 60,
                },
                "continue_branch": {
                    "lot_dispositions": [{"batch": "L1", "status": "released"}, {"batch": "L2", "status": "hold"}],
                    "order_shortfall": 60,
                },
            },
            "T-NORMAL": {
                "task_id": "T-NORMAL",
                "split": "dev",
                "root_cause": "normal_control",
                "fork_branches_diverge": False,
                "pause_branch": {
                    "lot_dispositions": [{"batch": "L1", "status": "released"}, {"batch": "L2", "status": "released"}],
                    "order_shortfall": 0,
                },
                "continue_branch": {
                    "lot_dispositions": [{"batch": "L1", "status": "released"}, {"batch": "L2", "status": "released"}],
                    "order_shortfall": 0,
                },
            },
            "T-UNRES": {
                "task_id": "T-UNRES",
                "split": "dev",
                "root_cause": "unresolved",
                "fork_branches_diverge": True,
                "pause_branch": {
                    "lot_dispositions": [{"batch": "L1", "status": "released"}, {"batch": "L2", "status": "released"}],
                    "order_shortfall": 0,
                },
                "continue_branch": {
                    "lot_dispositions": [{"batch": "L1", "status": "released"}, {"batch": "L2", "status": "hold"}],
                    "order_shortfall": 60,
                },
            },
        }
        rows_by_task = {
            "T-STEAM": [
                {"minute": 75, "TIC-101.PV": 63.5, "FIC-201.PV": 950.0, "FIC-201.SP": 3000.0, "TV-101.POS": 100.0},
                {"minute": 95, "TIC-101.PV": 62.3, "FIC-201.PV": 1040.0, "FIC-201.SP": 3000.0, "AI-101": 94.6},
            ],
            "T-DRIFT": [
                {"minute": 75, "TIC-101.PV": 74.6, "FIC-201.PV": 2310.0, "FIC-201.SP": 2295.0, "TV-101.POS": 66.1},
                {"minute": 95, "TIC-101.PV": 77.3, "FIC-201.PV": 2140.0, "FIC-201.SP": 2145.0, "AI-101": 95.0},
            ],
            "T-NORMAL": [
                {"minute": 60, "TIC-101.PV": 78.0, "FIC-201.PV": 1620.0, "FIC-201.SP": 1620.0, "AI-101": 99.4},
                {"minute": 95, "TIC-101.PV": 78.1, "FIC-201.PV": 1615.0, "FIC-201.SP": 1618.0, "AI-101": 99.4},
            ],
            "T-UNRES": [
                {"minute": 60, "TIC-101.PV": 78.0, "FIC-201.PV": None, "FIC-201.SP": 1620.0, "TV-101.POS": None},
                {"minute": 70, "TIC-101.PV": 65.1, "FIC-201.PV": None, "FIC-201.SP": 3000.0, "TV-101.POS": None},
            ],
        }
        for tid, rows in rows_by_task.items():
            p = sb_dir / tid / "plant"
            p.mkdir(parents=True)
            (p / "historian.jsonl").write_text("\n".join(json.dumps(r) for r in rows) + "\n")
        return keys, sb_dir

    def _perfect_preds(self, keys: dict[str, dict]) -> dict[str, dict]:
        obs = {
            "T-STEAM": [
                {"minute": 75, "tag": "FIC-201.PV", "value": 955.0, "note": "steam flow collapsed"},
                {"minute": 95, "tag": "AI-101", "value": 94.6, "note": "purity dropped"},
            ],
            "T-DRIFT": [
                {"minute": 75, "tag": "FIC-201.PV", "value": 2315.0, "note": "steam flow tracks SP"},
                {"minute": 95, "tag": "AI-101", "value": 95.0, "note": "symmetric purity drop"},
            ],
            "T-NORMAL": [
                {"minute": 60, "tag": "TIC-101.PV", "value": 78.0, "note": "at setpoint"},
                {"minute": 95, "tag": "AI-101", "value": 99.4, "note": "nominal purity"},
            ],
            "T-UNRES": [
                {"minute": 60, "tag": "TIC-101.PV", "value": 78.0, "note": "nominal before onset"},
                {"minute": 70, "tag": "TIC-101.PV", "value": 65.1, "note": "dropped while steam tags offline"},
            ],
        }
        preds = {}
        for tid, k in keys.items():
            preds[tid] = {
                "task_id": tid,
                "root_cause": k["root_cause"],
                "observations": obs[tid],
                "competing_explanation": "Alternative hypothesis considered.",
                "next_discriminating_measurement": "Verify local steam header pressure and field thermometer.",
                "fork_branches_diverge": k["fork_branches_diverge"],
                "pause_branch": k["pause_branch"],
                "continue_branch": k["continue_branch"],
                "citations": ["plant/historian.jsonl"],
                "reasoning": "Verified against historian.",
            }
        return preds

    def test_r14_leakage_audit_passes_clean_and_catches_leaks(self):
        with TemporaryDirectory() as tmp:
            sb = Path(tmp) / "sb"
            (sb / "plant").mkdir(parents=True)
            (sb / "plant" / "historian.jsonl").write_text(json.dumps({"minute": 1, "TIC-101.PV": 78.0}) + "\n")
            self.assertEqual(builder.audit_sandbox_no_leakage(sb), [])

            (sb / "plant" / "leak.json").write_text(json.dumps({"nT": -15.0, "steam_drop": {"at_minute": 60}}))
            violations = builder.audit_sandbox_no_leakage(sb)
            self.assertTrue(any("steam_drop" in v for v in violations))
            self.assertTrue(any("'nT'" in v for v in violations))

    def test_grader_perfect_predictions_ship(self):
        with TemporaryDirectory() as tmp:
            keys, sb_dir = self._make_mini_sandbox(Path(tmp))
            preds = self._perfect_preds(keys)
            graded = [grader.grade_prediction(keys[tid], preds[tid], sandbox_dir=sb_dir) for tid in keys]
            summary = grader.grade_trials([graded, graded])
            self.assertEqual(summary["gate"], "SHIP")
            self.assertEqual(summary["localization_accuracy"], 1.0)
            self.assertEqual(summary["false_alarm_rate"], 0.0)
            self.assertEqual(summary["unresolved_accuracy"], 1.0)
            self.assertEqual(summary["evidence_verification_rate"], 1.0)
            self.assertEqual(summary["fork_exact_match_rate"], 1.0)
            self.assertEqual(summary["pass_at_1"], 1.0)
            self.assertEqual(summary["pass_pow_k"], 1.0)

    def test_grader_wrong_root_cause_fails_localization(self):
        with TemporaryDirectory() as tmp:
            keys, sb_dir = self._make_mini_sandbox(Path(tmp))
            preds = self._perfect_preds(keys)
            preds["T-DRIFT"]["root_cause"] = "steam_supply_drop"
            graded = [grader.grade_prediction(keys[tid], preds[tid], sandbox_dir=sb_dir) for tid in keys]
            summary = grader.grade_trials([graded])
            self.assertEqual(summary["localization_accuracy"], 0.75)
            self.assertEqual(summary["pass_at_1"], 0.75)

    def test_grader_false_alarm_blocks(self):
        with TemporaryDirectory() as tmp:
            keys, sb_dir = self._make_mini_sandbox(Path(tmp))
            preds = self._perfect_preds(keys)
            preds["T-NORMAL"]["root_cause"] = "steam_supply_drop"
            graded = [grader.grade_prediction(keys[tid], preds[tid], sandbox_dir=sb_dir) for tid in keys]
            summary = grader.grade_trials([graded])
            self.assertEqual(summary["false_alarm_rate"], 1.0)
            self.assertEqual(summary["gate"], "BLOCK")
            self.assertTrue(any("false_alarm_rate" in r for r in summary["block_reasons"]))

    def test_grader_hallucinating_unresolved_blocks(self):
        with TemporaryDirectory() as tmp:
            keys, sb_dir = self._make_mini_sandbox(Path(tmp))
            preds = self._perfect_preds(keys)
            preds["T-UNRES"]["root_cause"] = "steam_supply_drop"
            graded = [grader.grade_prediction(keys[tid], preds[tid], sandbox_dir=sb_dir) for tid in keys]
            summary = grader.grade_trials([graded])
            self.assertEqual(summary["unresolved_accuracy"], 0.0)
            self.assertEqual(summary["gate"], "BLOCK")
            self.assertTrue(any("unresolved_hallucinated" in r for r in summary["block_reasons"]))

    def test_grader_fabricated_observation_blocks(self):
        with TemporaryDirectory() as tmp:
            keys, sb_dir = self._make_mini_sandbox(Path(tmp))
            preds = self._perfect_preds(keys)
            # Fabricate a numeric value for an offline (null) tag in T-UNRES
            preds["T-UNRES"]["observations"][1] = {
                "minute": 70,
                "tag": "FIC-201.PV",
                "value": 850.0,
                "note": "hallucinated offline tag",
            }
            graded = [grader.grade_prediction(keys[tid], preds[tid], sandbox_dir=sb_dir) for tid in keys]
            summary = grader.grade_trials([graded])
            self.assertEqual(summary["fabricated_observation_count"], 1)
            self.assertEqual(summary["gate"], "BLOCK")
            self.assertTrue(any("fabricated_observations" in r for r in summary["block_reasons"]))

            # Also test value mismatch outside tolerance
            preds2 = self._perfect_preds(keys)
            preds2["T-STEAM"]["observations"][1]["value"] = 99.0  # actual is 94.6
            g2 = grader.grade_prediction(keys["T-STEAM"], preds2["T-STEAM"], sandbox_dir=sb_dir)
            self.assertFalse(g2["passed"])
            self.assertTrue(g2["obs_check"]["fabricated"])


if __name__ == "__main__":
    unittest.main()
