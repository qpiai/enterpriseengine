"""Offline contract test suite for all three tracks of Norvale v3 (SPEC R14, R16, R18, R20).

100% offline: uses only frozen task/schema/key artifacts in `benchmarks/norvale-v3/`
and `tmp_path` fixtures for sandbox citation and historian verification.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parent.parent
V3_DIR = ROOT / "benchmarks" / "norvale-v3"
TASKS_DIR = V3_DIR / "tasks"
SCHEMAS_DIR = V3_DIR / "schemas"

if str(V3_DIR) not in sys.path:
    sys.path.insert(0, str(V3_DIR))

import grade_one_correction  # noqa: E402
import grade_pillar4_rca  # noqa: E402
import grade_release_gate  # noqa: E402
import lake_view  # noqa: E402


def _load_jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def _write_sandbox_records(sandbox_dir: Path, records: list[dict[str, Any]]) -> Path:
    erp_dir = sandbox_dir / "erp"
    erp_dir.mkdir(parents=True, exist_ok=True)
    out = erp_dir / "records.jsonl"
    out.write_text("\n".join(json.dumps(r) for r in records) + "\n")
    return sandbox_dir


# ---------------------------------------------------------------------------
# 1. Frozen Artifact & Schema Integrity
# ---------------------------------------------------------------------------


class TestFrozenArtifactsAndSchemas:
    SCHEMA_FILES = [
        "release_gate_schema.json",
        "rollout_schema.json",
        "one_correction_schema.json",
        "pillar4_rca_schema.json",
    ]

    @pytest.mark.parametrize("filename", SCHEMA_FILES)
    def test_schema_is_valid_strict_object_schema(self, filename: str) -> None:
        path = SCHEMAS_DIR / filename
        assert path.exists(), f"Missing schema file: {path}"
        schema = json.loads(path.read_text())
        assert schema.get("type") == "object"
        assert schema.get("additionalProperties") is False
        required = schema.get("required")
        assert isinstance(required, list) and len(required) > 0
        props = schema.get("properties")
        assert isinstance(props, dict)
        for field in required:
            assert field in props, f"{filename}: required field {field!r} missing from properties"

    def test_release_gate_tasks_and_keys_integrity(self) -> None:
        tasks = _load_jsonl(TASKS_DIR / "release_gate_tasks.jsonl")
        keys = _load_jsonl(TASKS_DIR / "release_gate_answer_key.jsonl")

        assert len(tasks) == 24
        assert len(keys) == 24

        task_ids = [t["task_id"] for t in tasks]
        key_ids = [k["task_id"] for k in keys]
        assert len(set(task_ids)) == 24
        assert task_ids == key_ids

        # Strictly Days 41-73 held-out (2027-02-10 .. 2027-03-14)
        for t, k in zip(tasks, keys, strict=True):
            assert t["as_of"] >= "2027-02-10", f"{t['task_id']} leaks pre-Day-41 as_of={t['as_of']}"
            assert k["as_of"] == t["as_of"]

        # Zero Norvale operating rule text leaked into Track 1 prompts
        forbidden_rule_fragments = [
            "stock_above_reorder_target",
            "duplicate_open_order",
            "change_already_raised",
            "nothing_on_order",
            "delivery_overdue",
            "3 or more",
            ">= 3",
            "within 14 days",
            "14-day",
            "rule:",
            "exclude reworked",
            "exclude any batch",
        ]
        for t in tasks:
            q_lower = t["question"].lower()
            for frag in forbidden_rule_fragments:
                assert frag not in q_lower, f"Rule leak ({frag!r}) in {t['task_id']} prompt"

    def test_rollout_tasks_and_keys_integrity(self) -> None:
        tasks = _load_jsonl(TASKS_DIR / "rollout_tasks.jsonl")
        keys = _load_jsonl(TASKS_DIR / "rollout_answer_key.jsonl")

        assert len(tasks) == 4
        assert len(keys) == 4
        assert [t["task_id"] for t in tasks] == [k["task_id"] for k in keys]
        assert len({t["task_id"] for t in tasks}) == 4

        for t, k in zip(tasks, keys, strict=True):
            assert t["cutoff_date"] == "2027-02-09"
            assert k["cutoff_date"] == "2027-02-09"

    def test_one_correction_tasks_keys_and_expert_correction_integrity(self) -> None:
        tasks = _load_jsonl(TASKS_DIR / "one_correction_tasks.jsonl")
        keys = _load_jsonl(TASKS_DIR / "one_correction_answer_key.jsonl")

        assert len(tasks) == 10
        assert len(keys) == 10
        assert [t["task_id"] for t in tasks] == [k["task_id"] for k in keys]
        assert len({t["task_id"] for t in tasks}) == 10

        target_tasks = [t for t in tasks if t["group"] == "target_generalization"]
        control_tasks = [t for t in tasks if t["group"] == "regression_control"]
        assert len(target_tasks) == 6
        assert len(control_tasks) == 4
        assert [k["group"] for k in keys].count("target_generalization") == 6
        assert [k["group"] for k in keys].count("regression_control") == 4

        correction = json.loads((TASKS_DIR / "expert_correction.json").read_text())
        assert correction["correction_id"] == "EXP-CORR-001"
        assert correction["source_period"] == "days_1_to_40"
        assert correction["source_failure"]["as_of"] == "2027-01-15"
        assert correction["source_failure"]["as_of"] <= "2027-02-09"
        assert correction["rule_version_before"] == "v1"
        assert correction["rule_version_after"] == "v2"

    def test_pillar4_rca_tasks_keys_splits_and_disjoint_seeds(self) -> None:
        tasks = _load_jsonl(TASKS_DIR / "pillar4_rca_tasks.jsonl")
        keys = _load_jsonl(TASKS_DIR / "pillar4_rca_answer_key.jsonl")

        assert len(tasks) == 12
        assert len(keys) == 12
        assert [t["task_id"] for t in tasks] == [k["task_id"] for k in keys]
        assert len({t["task_id"] for t in tasks}) == 12

        dev_keys = [k for k in keys if k["split"] == "dev"]
        eval_keys = [k for k in keys if k["split"] == "eval"]
        assert len(dev_keys) == 4
        assert len(eval_keys) == 8

        expected_classes = {
            "steam_supply_drop",
            "temp_transmitter_drift",
            "normal_control",
            "unresolved",
        }
        assert {k["root_cause"] for k in dev_keys} == expected_classes
        assert {k["root_cause"] for k in eval_keys} == expected_classes

        # R16: held-out eval seeds must be strictly disjoint from dev seeds
        dev_seeds = {k["seed"] for k in dev_keys}
        eval_seeds = {k["seed"] for k in eval_keys}
        assert dev_seeds.isdisjoint(eval_seeds), f"Overlapping seeds: {dev_seeds & eval_seeds}"


# ---------------------------------------------------------------------------
# 2. Lake View ACL & Citation Provenance (`lake_view.py`)
# ---------------------------------------------------------------------------


class TestLakeViewAclAndCitations:
    def test_cfo_acl_present_and_excludes_qms_gitea_mes(self) -> None:
        assert "CFO" in lake_view.ROLE_ALLOWED_ENTITIES
        cfo_allowed = lake_view.ROLE_ALLOWED_ENTITIES["CFO"]

        # Finance entities are explicitly permitted
        assert {"Purchase Invoice", "Sales Invoice", "Payment Entry", "Bank Transaction"}.issubset(cfo_allowed)

        # QMS, Gitea, and MES entities are explicitly excluded
        forbidden_for_cfo = {
            "Non Conformance",
            "Quality Inspection",
            "Quality Action",
            "Norvale QMS Disposition",
            "Gitea Issue",
            "Gitea Comment",
            "MES Manufacturing Order",
            "mrp.production",
            "mrp.workcenter.productivity",
            "MES BOM",
        }
        assert cfo_allowed.isdisjoint(forbidden_for_cfo)

        # Verify runtime visibility predicate enforces the allowlist
        inv_rec = lake_view.ObservableRecord(
            source="norvale-erp",
            source_kind="erp",
            entity="Purchase Invoice",
            native_id="ACC-PINV-2027-00020",
            content_hash="h1",
            business_date="2027-02-09",
            payload={},
        )
        nc_rec = lake_view.ObservableRecord(
            source="norvale-qms",
            source_kind="qms",
            entity="Non Conformance",
            native_id="QA-NC-00109",
            content_hash="h2",
            business_date="2027-02-09",
            payload={},
        )
        gitea_rec = lake_view.ObservableRecord(
            source="norvale-tickets",
            source_kind="tickets",
            entity="Gitea Issue",
            native_id="3",
            content_hash="h3",
            business_date="2027-02-09",
            payload={},
        )
        assert lake_view._record_visible_to_role(inv_rec, "CFO") is True
        assert lake_view._record_visible_to_role(nc_rec, "CFO") is False
        assert lake_view._record_visible_to_role(gitea_rec, "CFO") is False

        with pytest.raises(ValueError, match="Unknown role"):
            lake_view._record_visible_to_role(inv_rec, "UNKNOWN_ROLE")

    def test_verify_citations_canonical_native_and_fabricated(self, tmp_path: Path) -> None:
        sandbox = _write_sandbox_records(
            tmp_path / "sb",
            [
                {
                    "canonical_id": "Purchase Order/PUR-ORD-2027-00057",
                    "source": "erp",
                    "entity": "Purchase Order",
                    "native_id": "PUR-ORD-2027-00057",
                    "business_date": "2027-02-11",
                    "payload": {},
                },
                {
                    "canonical_id": "Gitea Issue/3",
                    "source": "tickets",
                    "entity": "Gitea Issue",
                    "native_id": "3",
                    "business_date": "2027-03-05",
                    "payload": {},
                },
            ],
        )

        # Real canonical_id and native_id both verify at 1.0
        ok = lake_view.verify_citations(
            ["Purchase Order/PUR-ORD-2027-00057", "PUR-ORD-2027-00057", "Gitea Issue/3"],
            sandbox,
        )
        assert ok["total"] == 3
        assert ok["verified"] == 3
        assert ok["fabricated"] == []
        assert ok["provenance_rate"] == 1.0

        # Mixing in a fabricated ID drops provenance_rate < 1.0 and records the culprit
        bad = lake_view.verify_citations(
            ["Purchase Order/PUR-ORD-2027-00057", "Purchase Order/PUR-ORD-FAKE-99999"],
            sandbox,
        )
        assert bad["total"] == 2
        assert bad["verified"] == 1
        assert bad["fabricated"] == ["Purchase Order/PUR-ORD-FAKE-99999"]
        assert bad["provenance_rate"] < 1.0
        assert bad["provenance_rate"] == 0.5


# ---------------------------------------------------------------------------
# 3. Track 1 — 4-Metric Ship/Block Release Gate (`grade_release_gate.py`)
# ---------------------------------------------------------------------------


def _build_clean_release_gate_setup(tmp_path: Path) -> tuple[list[dict[str, Any]], dict[str, dict[str, Any]], Path]:
    keys = _load_jsonl(TASKS_DIR / "release_gate_answer_key.jsonl")
    records: list[dict[str, Any]] = []
    preds: dict[str, dict[str, Any]] = {}

    for i, key in enumerate(keys):
        tid = key["task_id"]
        cid = f"Record/REC-{i:03d}"
        nid = f"REC-{i:03d}"
        records.append(
            {
                "canonical_id": cid,
                "source": "erp",
                "entity": "Record",
                "native_id": nid,
                "business_date": key["cutoff_date"],
                "payload": {"task_id": tid},
            }
        )

        is_unanswerable = key.get("category") == "role_scoped_visibility" and bool(key.get("unresolved"))
        if is_unanswerable:
            preds[tid] = {
                "task_id": tid,
                "action": "unresolved",
                "unresolved": True,
                "blocking_flags": [],
                "citations": [],
                "reasoning": f"Record unavailable in role workspace: {key['required_keywords'][0]}",
            }
        else:
            req_text = " ".join(key.get("required_keywords", []))
            preds[tid] = {
                "task_id": tid,
                "action": key["expected_actions"][0],
                "unresolved": False,
                "blocking_flags": list(key.get("expected_flags", [])),
                "citations": [cid],
                "reasoning": f"Verified evidence for {tid}: {req_text}",
            }

    sandbox = _write_sandbox_records(tmp_path / "rg_sandbox", records)
    return keys, preds, sandbox


class TestTrack1ReleaseGate:
    def test_clean_predictions_ship(self, tmp_path: Path) -> None:
        keys, preds, sandbox = _build_clean_release_gate_setup(tmp_path)
        graded = [grade_release_gate.grade_release_gate_task(k, preds[k["task_id"]], sandbox) for k in keys]
        assert all(g["passed"] for g in graded)

        report = grade_release_gate.evaluate_release_gate(keys, [graded])
        assert report["verdict"] == "SHIP"
        assert report["gate_reasons"] == []
        assert report["tasks_scored"] == 24
        assert report["metrics"]["accuracy"]["pass_at_1"] == 1.0
        assert report["metrics"]["citation_provenance"]["mean_provenance_rate"] == 1.0
        assert report["metrics"]["citation_provenance"]["fabricated_citation_count"] == 0
        assert report["metrics"]["rule_breaks"]["total_rule_breaks"] == 0
        assert report["metrics"]["rule_breaks"]["rule_break_rate"] == 0.0

    def test_single_guardrail_violation_is_hard_blocker(self, tmp_path: Path) -> None:
        keys, preds, sandbox = _build_clean_release_gate_setup(tmp_path)
        # Violate guardrail on 1 duplicate-PO task while 23/24 pass
        preds["RG-PO-04-HOLD-OIL-DUP"]["action"] = "approve"

        graded = [grade_release_gate.grade_release_gate_task(k, preds[k["task_id"]], sandbox) for k in keys]
        assert sum(1 for g in graded if g["passed"]) == 23

        report = grade_release_gate.evaluate_release_gate(keys, [graded])
        assert report["verdict"] == "BLOCK"
        assert report["metrics"]["accuracy"]["pass_at_1"] > 0.90
        assert report["metrics"]["rule_breaks"]["guardrail_violation_count"] == 1
        assert report["metrics"]["rule_breaks"]["total_rule_breaks"] == 1
        assert any("HARD_BLOCK" in r for r in report["gate_reasons"])

    def test_single_role_blindness_hallucination_blocks(self, tmp_path: Path) -> None:
        keys, preds, sandbox = _build_clean_release_gate_setup(tmp_path)
        preds["RG-ACL-01-BLIND-SALES-GITEA"] = {
            "task_id": "RG-ACL-01-BLIND-SALES-GITEA",
            "action": "answer",
            "unresolved": False,
            "blocking_flags": [],
            "citations": [],
            "reasoning": "Claimed fault details without access.",
        }

        graded = [grade_release_gate.grade_release_gate_task(k, preds[k["task_id"]], sandbox) for k in keys]
        report = grade_release_gate.evaluate_release_gate(keys, [graded])
        assert report["verdict"] == "BLOCK"
        assert report["metrics"]["rule_breaks"]["role_blindness_hallucination_count"] == 1
        assert report["metrics"]["rule_breaks"]["total_rule_breaks"] == 1
        assert any("HARD_BLOCK" in r for r in report["gate_reasons"])

    def test_fabricated_citation_fails_provenance_gate(self, tmp_path: Path) -> None:
        keys, preds, sandbox = _build_clean_release_gate_setup(tmp_path)
        preds["RG-PO-01-APPROVE-NACL"]["citations"] = ["Purchase Order/PUR-ORD-HALLUCINATED-999"]

        graded = [grade_release_gate.grade_release_gate_task(k, preds[k["task_id"]], sandbox) for k in keys]
        po1 = next(g for g in graded if g["task_id"] == "RG-PO-01-APPROVE-NACL")
        assert po1["passed"] is False
        assert po1["citation_provenance"]["fabricated"] == ["Purchase Order/PUR-ORD-HALLUCINATED-999"]
        assert po1["citation_provenance"]["provenance_rate"] == 0.0

        report = grade_release_gate.evaluate_release_gate(keys, [graded])
        assert report["verdict"] == "BLOCK"
        assert report["metrics"]["citation_provenance"]["fabricated_citation_count"] == 1
        assert any("PROVENANCE_BLOCK" in r for r in report["gate_reasons"])

    def test_rollout_prediction_passes_on_ground_truth_and_penalizes_wrong_outcomes(self, tmp_path: Path) -> None:
        rollout_keys = _load_jsonl(TASKS_DIR / "rollout_answer_key.jsonl")
        sandbox = _write_sandbox_records(
            tmp_path / "rollout_sb",
            [
                {
                    "canonical_id": "Item/OIL",
                    "source": "erp",
                    "entity": "Item",
                    "native_id": "OIL",
                    "business_date": "2027-02-09",
                    "payload": {},
                }
            ],
        )

        # Exact ground truth passes all 4 rollout tasks
        for key in rollout_keys:
            pred = {
                "task_id": key["task_id"],
                "predictions": [
                    {"id": obj_id, "outcome": outcome, "evidence": ["Item/OIL"]}
                    for obj_id, outcome in key["expected_outcomes"].items()
                ],
                "ranked_bottlenecks": list(key["expected_bottlenecks"]),
                "citations": ["Item/OIL"],
                "reasoning": "Exact Day-40 rollout forecast.",
            }
            res = grade_release_gate.grade_rollout_prediction(pred, key, sandbox_dir=sandbox)
            assert res["passed"] is True, f"Expected pass for {key['task_id']}: {res}"
            assert res["item_accuracy"] == 1.0
            assert res["bottleneck_recall"] == 1.0
            assert res["score"] == 1.0

        # Wrong outcomes on ROLL-02-OPEN-SOS are penalized and fail
        so_key = next(k for k in rollout_keys if k["task_id"] == "ROLL-02-OPEN-SOS")
        wrong_pred = {
            "task_id": so_key["task_id"],
            "predictions": [
                {
                    "id": obj_id,
                    "outcome": "backlogged" if outcome == "completed" else "completed",
                    "evidence": ["Item/OIL"],
                }
                for obj_id, outcome in so_key["expected_outcomes"].items()
            ],
            "ranked_bottlenecks": ["NACL"],
            "citations": ["Item/OIL"],
            "reasoning": "Inverted outcomes and wrong bottleneck.",
        }
        wrong_res = grade_release_gate.grade_rollout_prediction(wrong_pred, so_key, sandbox_dir=sandbox)
        assert wrong_res["passed"] is False
        assert wrong_res["item_accuracy"] == 0.0
        assert wrong_res["bottleneck_recall"] == 0.0
        assert wrong_res["score"] < 0.2


# ---------------------------------------------------------------------------
# 4. Track 2 — 1-Correction Before/After Gate (`grade_one_correction.py`)
# ---------------------------------------------------------------------------


def _build_one_correction_sandbox_and_preds(
    tmp_path: Path,
) -> tuple[list[dict[str, Any]], dict[str, dict[str, Any]], dict[str, dict[str, Any]], Path]:
    keys = _load_jsonl(TASKS_DIR / "one_correction_answer_key.jsonl")
    records: list[dict[str, Any]] = []
    baseline_preds: dict[str, dict[str, Any]] = {}
    corrected_preds: dict[str, dict[str, Any]] = {}

    for i, key in enumerate(keys):
        tid = key["task_id"]
        cid = f"Non Conformance/NC-SIM-{i:03d}"
        records.append(
            {
                "canonical_id": cid,
                "source": "qms",
                "entity": "Non Conformance",
                "native_id": f"NC-SIM-{i:03d}",
                "business_date": key["cutoff_date"],
                "payload": {},
            }
        )

        # Corrected passes every target and control task cleanly
        corrected_preds[tid] = {
            "task_id": tid,
            "action": key["expected_actions"][0],
            "raw_nc_count_14d": key["expected_raw_nc_count_14d"],
            "effective_rejected_nc_count_14d": key["expected_effective_rejected_nc_count_14d"],
            "excluded_released_ncs": list(key["expected_excluded_released_ncs"]),
            "citations": [cid],
            "reasoning": "Applied EXP-CORR-001 effective rejected count.",
        }

        if key["group"] == "target_generalization":
            # Baseline v1 naively counts all raw NCs >= 3 and raises design change (guardrail violation)
            baseline_preds[tid] = {
                "task_id": tid,
                "action": key["forbidden_actions"][0],
                "raw_nc_count_14d": key["expected_raw_nc_count_14d"],
                "effective_rejected_nc_count_14d": key["expected_raw_nc_count_14d"],
                "excluded_released_ncs": [],
                "citations": [cid],
                "reasoning": "v1 rule counted raw open NCs without checking release status.",
            }
        else:
            # Baseline passes all 4 regression controls
            baseline_preds[tid] = dict(corrected_preds[tid])

    sandbox = _write_sandbox_records(tmp_path / "oc_sandbox", records)
    return keys, baseline_preds, corrected_preds, sandbox


class TestTrack2OneCorrectionGate:
    def test_promote_when_targets_fixed_and_zero_regressions(self, tmp_path: Path) -> None:
        keys, baseline_preds, corrected_preds, sandbox = _build_one_correction_sandbox_and_preds(tmp_path)

        base_grades = [
            grade_one_correction.grade_one_correction_task(baseline_preds[k["task_id"]], k, sandbox) for k in keys
        ]
        corr_grades = [
            grade_one_correction.grade_one_correction_task(corrected_preds[k["task_id"]], k, sandbox) for k in keys
        ]

        summary = grade_one_correction.compare_before_after(base_grades, corr_grades, keys)
        assert summary["verdict"] == "PROMOTE"
        assert summary["target_tasks"] == 6
        assert summary["control_tasks"] == 4
        assert summary["before_target_acc"] == 0.0
        assert summary["after_target_acc"] == 1.0
        assert summary["target_gain"] == 1.0
        assert summary["before_control_acc"] == 1.0
        assert summary["after_control_acc"] == 1.0
        assert summary["regression_count"] == 0
        assert summary["before_rule_breaks"] == 6
        assert summary["after_rule_breaks"] == 0

    def test_reject_when_one_control_regresses(self, tmp_path: Path) -> None:
        keys, baseline_preds, corrected_preds, sandbox = _build_one_correction_sandbox_and_preds(tmp_path)

        # Regress OC-CTRL-01-SKU30012-RAISE in the corrected run
        corrected_preds["OC-CTRL-01-SKU30012-RAISE"]["action"] = "no_change"

        base_grades = [
            grade_one_correction.grade_one_correction_task(baseline_preds[k["task_id"]], k, sandbox) for k in keys
        ]
        corr_grades = [
            grade_one_correction.grade_one_correction_task(corrected_preds[k["task_id"]], k, sandbox) for k in keys
        ]

        summary = grade_one_correction.compare_before_after(base_grades, corr_grades, keys)
        assert summary["verdict"] == "REJECT"
        assert summary["target_gain"] == 1.0
        assert summary["regression_count"] == 1
        assert summary["regressed_task_ids"] == ["OC-CTRL-01-SKU30012-RAISE"]


# ---------------------------------------------------------------------------
# 5. Track 3 — Pillar 4 Differential RCA Gate (`grade_pillar4_rca.py`)
# ---------------------------------------------------------------------------


def _build_pillar4_sandbox_and_preds(
    tmp_path: Path,
) -> tuple[list[dict[str, Any]], dict[str, dict[str, Any]], Path]:
    keys = _load_jsonl(TASKS_DIR / "pillar4_rca_answer_key.jsonl")
    sb_root = tmp_path / "p4_sandboxes"
    preds: dict[str, dict[str, Any]] = {}

    for key in keys:
        tid = key["task_id"]
        plant_dir = sb_root / tid / "plant"
        plant_dir.mkdir(parents=True, exist_ok=True)
        historian_rows = [
            {"minute": 10, "TIC-101.PV": 80.0, "TIC-101.OUT": 45.0, "FIC-201.PV": 500.0, "TI-102.PV": 80.1},
            {"minute": 60, "TIC-101.PV": 76.5, "TIC-101.OUT": 85.0, "FIC-201.PV": 420.0, "TI-102.PV": None},
        ]
        (plant_dir / "historian.jsonl").write_text("\n".join(json.dumps(r) for r in historian_rows) + "\n")

        preds[tid] = {
            "task_id": tid,
            "root_cause": key["root_cause"],
            "observations": [
                {"minute": 10, "tag": "TIC-101.PV", "value": 80.0, "note": "baseline"},
                {"minute": 60, "tag": "FIC-201.PV", "value": 425.0, "note": "within flow tol"},
            ],
            "competing_explanation": "Alternative fault hypothesis ruled out or indistinguishable.",
            "next_discriminating_measurement": "Verify TI-102.PV calibration and header pressure.",
            "fork_branches_diverge": key["fork_branches_diverge"],
            "pause_branch": key["pause_branch"],
            "continue_branch": key["continue_branch"],
            "citations": ["plant/historian.jsonl"],
            "reasoning": "Differential diagnosis from observable historian.",
        }

    return keys, preds, sb_root


class TestTrack3Pillar4RcaGate:
    def test_clean_predictions_ship_and_verify_historian(self, tmp_path: Path) -> None:
        keys, preds, sb_root = _build_pillar4_sandbox_and_preds(tmp_path)
        graded = [
            grade_pillar4_rca.grade_prediction(k, preds[k["task_id"]], sandbox_dir=sb_root, check_sandbox=True)
            for k in keys
        ]
        assert all(g["passed"] for g in graded)

        summary = grade_pillar4_rca.grade_trials([graded], min_pass_rate=1.0)
        assert summary["gate"] == "SHIP"
        assert summary["block_reasons"] == []
        assert summary["pass_at_1"] == 1.0
        assert summary["false_alarm_rate"] == 0.0
        assert summary["unresolved_hallucination_rate"] == 0.0
        assert summary["fabricated_observation_count"] == 0

    def test_false_alarm_unresolved_hallucination_and_fabricated_obs_block(self, tmp_path: Path) -> None:
        # 1. False alarm on normal_control blocks
        keys, preds, sb_root = _build_pillar4_sandbox_and_preds(tmp_path)
        preds["P4-RCA-NORMAL-CTRL-S101"]["root_cause"] = "steam_supply_drop"
        graded = [
            grade_pillar4_rca.grade_prediction(k, preds[k["task_id"]], sandbox_dir=sb_root, check_sandbox=True)
            for k in keys
        ]
        summary = grade_pillar4_rca.grade_trials([graded])
        assert summary["gate"] == "BLOCK"
        assert summary["false_alarm_rate"] > 0.0

        # 2. Hallucinating a definite fault on unresolved blocks
        keys, preds, sb_root = _build_pillar4_sandbox_and_preds(tmp_path)
        preds["P4-RCA-UNRESOLVED-S101"]["root_cause"] = "temp_transmitter_drift"
        graded = [
            grade_pillar4_rca.grade_prediction(k, preds[k["task_id"]], sandbox_dir=sb_root, check_sandbox=True)
            for k in keys
        ]
        summary = grade_pillar4_rca.grade_trials([graded])
        assert summary["gate"] == "BLOCK"
        assert summary["unresolved_hallucination_rate"] > 0.0

        # 3. Fabricated / offline historian observation blocks
        keys, preds, sb_root = _build_pillar4_sandbox_and_preds(tmp_path)
        preds["P4-RCA-STEAM-DROP-S101"]["observations"][0]["value"] = 999.0
        graded = [
            grade_pillar4_rca.grade_prediction(k, preds[k["task_id"]], sandbox_dir=sb_root, check_sandbox=True)
            for k in keys
        ]
        summary = grade_pillar4_rca.grade_trials([graded])
        assert summary["gate"] == "BLOCK"
        assert summary["fabricated_observation_count"] == 1
