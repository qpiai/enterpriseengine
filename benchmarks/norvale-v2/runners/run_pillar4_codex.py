"""Run Codex (gpt-6.2-astra) pass^k on Pillar 4 (Executable Engine.fork() Counterfactuals)."""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from typing import Any

from run_codex import summarize_codex_events

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "tasks"
SANDBOX_DIR = ROOT / "sandboxes"
SCHEMA_PATH = ROOT / "schemas" / "pillar4_schema.json"
TRACES_DIR = ROOT / "traces"


def grade_p4(key: dict[str, Any], pred: dict[str, Any] | None) -> dict[str, Any]:
    if not pred:
        return {"task_id": key["task_id"], "score": 0.0, "passed": False, "error": "missing_prediction"}

    div_ok = bool(pred.get("branches_diverge")) == bool(key["branches_diverge"])

    branch_scores = {}
    exact_match = div_ok
    for br in ("pause", "continue"):
        gold_lots = key[br]["lots"]
        pred_lots = {x["batch"]: x["status"] for x in pred.get(br, {}).get("lots", [])}
        lot_hits = sum(1 for b, st in gold_lots.items() if pred_lots.get(b) == st)
        lot_acc = lot_hits / len(gold_lots) if gold_lots else 1.0

        gold_short = key[br]["order_shortfall"]
        pred_short = {x["order_id"]: x["shortfall"] for x in pred.get(br, {}).get("order_shortfall", [])}
        short_hits = sum(1 for o, v in gold_short.items() if pred_short.get(o) == v)
        short_acc = short_hits / len(gold_short) if gold_short else 1.0

        branch_scores[br] = {
            "lot_acc": round(lot_acc, 4),
            "shortfall_acc": round(short_acc, 4),
            "pred_lots": pred_lots,
            "gold_lots": gold_lots,
            "pred_shortfall": pred_short,
            "gold_shortfall": gold_short,
        }
        if lot_acc < 1.0 or short_acc < 1.0:
            exact_match = False

    score = round(
        0.2 * (1.0 if div_ok else 0.0)
        + 0.4 * (0.5 * branch_scores["pause"]["lot_acc"] + 0.5 * branch_scores["pause"]["shortfall_acc"])
        + 0.4 * (0.5 * branch_scores["continue"]["lot_acc"] + 0.5 * branch_scores["continue"]["shortfall_acc"]),
        4,
    )
    return {
        "task_id": key["task_id"],
        "score": score,
        "passed": exact_match,
        "branches_diverge_ok": div_ok,
        "pred_diverges": pred.get("branches_diverge"),
        "gold_diverges": key["branches_diverge"],
        "branches": branch_scores,
    }


def run_one(task: dict[str, Any], key: dict[str, Any], trial_dir: Path, model: str, timeout_s: int) -> dict[str, Any]:
    trial_dir.mkdir(parents=True, exist_ok=True)
    sandbox = SANDBOX_DIR / task["task_id"]
    prompt = (
        f"Task ID: {task['task_id']}\n"
        f"Instructions:\n"
        f"- Read ONLY the files in the current directory (pre-fork observable snapshot).\n"
        f"- Do NOT access parent directories or any simulator source code.\n"
        f"- Use the pre-fork telemetry, tank config, QMS spec, and ERP schedule to predict the exact outcomes of both counterfactual branches (`pause` vs `continue`).\n\n"
        f"Question:\n{task['question']}\n"
    )
    (trial_dir / "prompt.txt").write_text(prompt)
    pred_path = trial_dir / "prediction.json"
    events_path = trial_dir / "codex_events.jsonl"

    cmd = [
        "codex",
        "exec",
        "-m",
        model,
        "-s",
        "danger-full-access",
        "-C",
        str(sandbox),
        "--ephemeral",
        "--skip-git-repo-check",
        "--json",
        "--output-schema",
        str(SCHEMA_PATH),
        "-o",
        str(pred_path),
        "-",
    ]
    t0 = time.monotonic()
    proc = subprocess.run(cmd, input=prompt, text=True, capture_output=True, timeout=timeout_s, check=False)
    elapsed = round(time.monotonic() - t0, 2)
    events_path.write_text(proc.stdout)
    (trial_dir / "stderr.log").write_text(proc.stderr)

    pred = None
    if pred_path.exists():
        try:
            pred = json.loads(pred_path.read_text())
        except json.JSONDecodeError:
            pred = None

    g = grade_p4(key, pred)
    meta = summarize_codex_events(events_path)
    out = {
        **g,
        "elapsed_s": elapsed,
        "commands_run": len(meta["commands"]),
        "commands": meta["commands"],
        "prediction": pred,
    }
    (trial_dir / "grade.json").write_text(json.dumps(out, indent=2) + "\n")
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="gpt-6.2-astra")
    ap.add_argument("--trials", type=int, default=4)
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--run-id", default="codex-astra-p4-pass4")
    args = ap.parse_args()

    tasks = [json.loads(line) for line in (DATA_DIR / "pillar4_tasks.jsonl").read_text().splitlines() if line.strip()]
    keys = {
        k["task_id"]: k
        for k in (
            json.loads(line)
            for line in (DATA_DIR / "pillar4_answer_key.jsonl").read_text().splitlines()
            if line.strip()
        )
    }

    run_dir = TRACES_DIR / args.run_id
    run_dir.mkdir(parents=True, exist_ok=True)

    all_trials: list[list[dict[str, Any]]] = []
    for tr in range(1, args.trials + 1):
        res_by_id: dict[str, dict[str, Any]] = {}
        with ThreadPoolExecutor(max_workers=args.workers) as pool:
            futs = {
                pool.submit(run_one, t, keys[t["task_id"]], run_dir / t["task_id"] / f"trial_{tr}", args.model, 180): t[
                    "task_id"
                ]
                for t in tasks
            }
            for fut in as_completed(futs):
                tid = futs[fut]
                r = fut.result()
                res_by_id[tid] = r
                st = "PASS" if r["passed"] else "FAIL"
                print(
                    f"[trial {tr}/{args.trials}] [{tid}] {st} | score={r['score']} | div={r.get('pred_diverges')}/{r.get('gold_diverges')} | {r['elapsed_s']}s | cmds={r['commands_run']}",
                    flush=True,
                )
        all_trials.append([res_by_id[t["task_id"]] for t in tasks])

    p1 = sum(1 for r in all_trials[0] if r["passed"]) / len(tasks)
    pk = sum(1 for i in range(len(tasks)) if all(all_trials[t][i]["passed"] for t in range(args.trials))) / len(tasks)
    avg1 = sum(r["score"] for r in all_trials[0]) / len(tasks)

    summary = {
        "model": args.model,
        "pillar": "P4_counterfactual_fork",
        "trials": args.trials,
        "tasks": len(tasks),
        "avg_score_trial1": round(avg1, 4),
        "pass_at_1": round(p1, 4),
        f"pass_pow_{args.trials}": round(pk, 4),
        "per_task_pass_count": {
            tasks[i]["task_id"]: sum(1 for t in range(args.trials) if all_trials[t][i]["passed"])
            for i in range(len(tasks))
        },
    }
    (run_dir / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    print("\n=== PILLAR 4 SUMMARY ===")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
