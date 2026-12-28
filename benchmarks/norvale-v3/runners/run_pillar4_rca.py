"""Codex exec runner for Norvale-v3 Pillar 4 Look-Alike Fault Differential RCA."""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from grade_pillar4_rca import grade_prediction, grade_trials, load_answer_key  # noqa: E402

TASKS_PATH = ROOT / "tasks" / "pillar4_rca_tasks.jsonl"
KEY_PATH = ROOT / "tasks" / "pillar4_rca_answer_key.jsonl"
SANDBOX_DIR = ROOT / "sandboxes"
SCHEMA_PATH = ROOT / "schemas" / "pillar4_rca_schema.json"
TRACES_DIR = ROOT / "traces"


def _summarize_events(events_path: Path) -> dict[str, Any]:
    commands: list[str] = []
    if not events_path.exists():
        return {"commands": commands}
    for line in events_path.read_text(encoding="utf-8", errors="replace").splitlines():
        if not line.strip():
            continue
        try:
            ev = json.loads(line)
        except json.JSONDecodeError:
            continue
        item = ev.get("item") if isinstance(ev, dict) else None
        if isinstance(item, dict) and item.get("type") == "command_execution":
            cmd = item.get("command")
            if isinstance(cmd, str):
                commands.append(cmd)
    return {"commands": commands}


def build_prompt(task: dict[str, Any]) -> str:
    return (
        f"Task ID: {task['task_id']}\n"
        "Instructions:\n"
        "- Read ONLY the observable files in the current workspace directory.\n"
        "- Do NOT access parent directories or simulator source code.\n"
        "- Treat `plant/kumo_leads.json` as unverified leads only; verify every claim directly against `plant/historian.jsonl`.\n"
        "- Cite at least two exact (minute, tag, value) observations from `plant/historian.jsonl`.\n"
        "- If discriminating steam-side instrumentation is offline/null so competing faults cannot be separated, classify `root_cause` as `unresolved`.\n\n"
        f"Question:\n{task['question']}\n"
    )


def build_codex_cmd(model: str, sandbox: Path, pred_path: Path) -> list[str]:
    return [
        "codex",
        "exec",
        "-m",
        model,
        "-s",
        "read-only",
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


def run_one(
    task: dict[str, Any],
    key: dict[str, Any],
    trial_dir: Path,
    model: str,
    timeout_s: int,
) -> dict[str, Any]:
    trial_dir.mkdir(parents=True, exist_ok=True)
    sandbox = SANDBOX_DIR / task["task_id"]
    prompt = build_prompt(task)
    (trial_dir / "prompt.txt").write_text(prompt, encoding="utf-8")

    pred_path = trial_dir / "prediction.json"
    events_path = trial_dir / "codex_events.jsonl"
    cmd = build_codex_cmd(model, sandbox, pred_path)

    t0 = time.monotonic()
    proc = subprocess.run(cmd, input=prompt, text=True, capture_output=True, timeout=timeout_s, check=False)
    elapsed = round(time.monotonic() - t0, 2)
    events_path.write_text(proc.stdout, encoding="utf-8")
    (trial_dir / "stderr.log").write_text(proc.stderr, encoding="utf-8")

    pred: dict[str, Any] | None = None
    if pred_path.exists():
        try:
            pred = json.loads(pred_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            pred = None

    graded = grade_prediction(key, pred, sandbox_dir=SANDBOX_DIR, check_sandbox=True)
    meta = _summarize_events(events_path)
    out = {
        **graded,
        "elapsed_s": elapsed,
        "returncode": proc.returncode,
        "commands_run": len(meta["commands"]),
        "commands": meta["commands"],
        "prediction": pred,
    }
    (trial_dir / "grade.json").write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description="Run Codex on Norvale-v3 Pillar 4 Differential RCA.")
    ap.add_argument("--model", default="gpt-6.2-astra")
    ap.add_argument("--split", choices=("all", "dev", "eval"), default="all")
    ap.add_argument("--trials", type=int, default=1)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--timeout-s", type=int, default=180)
    ap.add_argument("--run-id", default=None)
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    all_tasks = [json.loads(line) for line in TASKS_PATH.read_text(encoding="utf-8").splitlines() if line.strip()]
    tasks = all_tasks if args.split == "all" else [t for t in all_tasks if t.get("split") == args.split]
    keys = load_answer_key(KEY_PATH)

    run_id = args.run_id or f"pillar4-rca-{args.split}-{args.model}-k{args.trials}"
    run_dir = TRACES_DIR / run_id

    if args.dry_run:
        print(
            f"[DRY RUN] run_id={run_id} split={args.split} tasks={len(tasks)} trials={args.trials} workers={args.workers}"
        )
        for t in tasks:
            sb = SANDBOX_DIR / t["task_id"]
            cmd = build_codex_cmd(args.model, sb, run_dir / t["task_id"] / "trial_1" / "prediction.json")
            print(f"  [{t['split']:4s}] {t['task_id']:26s} sandbox_exists={sb.exists()} cmd={' '.join(cmd)}")
        return

    run_dir.mkdir(parents=True, exist_ok=True)
    all_trials: list[list[dict[str, Any]]] = []
    for tr in range(1, args.trials + 1):
        res_by_id: dict[str, dict[str, Any]] = {}
        with ThreadPoolExecutor(max_workers=args.workers) as pool:
            futs = {
                pool.submit(
                    run_one,
                    t,
                    keys[t["task_id"]],
                    run_dir / t["task_id"] / f"trial_{tr}",
                    args.model,
                    args.timeout_s,
                ): t["task_id"]
                for t in tasks
            }
            for fut in as_completed(futs):
                tid = futs[fut]
                res = fut.result()
                res_by_id[tid] = res
                st = "PASS" if res["passed"] else "FAIL"
                print(
                    f"[trial {tr}/{args.trials}] [{tid}] {st} | "
                    f"rc={res['pred_root_cause']}/{res['gold_root_cause']} | "
                    f"fork={res['fork_exact_match']} | obs={res['obs_check']['verified']}/{res['obs_check']['total']} | "
                    f"{res['elapsed_s']}s",
                    flush=True,
                )
        all_trials.append([res_by_id[t["task_id"]] for t in tasks])

    summary = {
        "run_id": run_id,
        "model": args.model,
        "split": args.split,
        **grade_trials(all_trials),
    }
    (run_dir / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print("\n=== PILLAR 4 DIFFERENTIAL RCA SUMMARY ===")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
