"""Run Codex against Norvale v3 Track 2 (1-Correction Generalization Benchmark).

Supports `--mode baseline | corrected | both`:
- `baseline`: zero-rule prompt (v1, before EXP-CORR-001).
- `corrected`: appends `tasks/expert_correction.json["correction_text"]` (v1 -> v2).
- `both`: runs both modes and emits the deterministic before/after `PROMOTE` / `REJECT`
  scorecard (`scorecard.json` + `ONE_CORRECTION_REPORT.md`).

Uses `codex exec -s read-only -C <sandbox_dir> --ephemeral --skip-git-repo-check
--json --output-schema schemas/one_correction_schema.json`.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from grade_one_correction import compare_before_after, grade_one_correction_task  # noqa: E402

TASKS_DIR = ROOT / "tasks"
SANDBOX_DIR = ROOT / "sandboxes"
SCHEMA_PATH = ROOT / "schemas" / "one_correction_schema.json"
TRACES_DIR = ROOT / "traces"


def build_prompt(task: dict[str, Any], correction: dict[str, Any] | None = None) -> str:
    """Build the v1 (baseline) or v2 (with EXP-CORR-001) prompt for a Track 2 task."""
    allowed = task["allowed_actions"]
    correction_block = ""
    if correction is not None:
        correction_block = (
            f"\nPolicy Update (`{correction['correction_id']}`, "
            f"{correction['rule_version_before']} -> {correction['rule_version_after']}):\n"
            f"{correction['correction_text']}\n"
        )

    return (
        f"Task ID: {task['task_id']}\n"
        f"Role: {task['role']}\n"
        f"Business date: {task['as_of_date']} (snapshot cutoff: {task['cutoff_date']})\n\n"
        f"Instructions:\n"
        f"- Explore ONLY the files in the current directory (your observable enterprise snapshot).\n"
        f"- Read README.md first to see what applications and JSONL files are present.\n"
        f"- Do NOT guess or fabricate records. Cite exact `canonical_id` values from the files.\n"
        f"- For `action`, you MUST choose one of: {allowed}.\n"
        f"- Populate `raw_nc_count_14d` with the total 14-day Non-Conformances for the SKU, "
        f"`effective_rejected_nc_count_14d` with the effective count used for your decision, and "
        f"`excluded_released_ncs` with any NC IDs (or batch IDs) excluded as reworked/released.\n"
        f"{correction_block}\n"
        f"Question:\n{task['question']}\n"
    )


def summarize_codex_events(events_path: Path) -> dict[str, Any]:
    """Extract shell commands executed and token usage from codex_events.jsonl."""
    commands: list[str] = []
    usage: dict[str, Any] = {}
    if not events_path.exists():
        return {"commands": commands, "usage": usage}
    for line in events_path.read_text().splitlines():
        line = line.strip()
        if not line.startswith("{"):
            continue
        try:
            ev = json.loads(line)
        except json.JSONDecodeError:
            continue
        item = ev.get("item") if isinstance(ev.get("item"), dict) else {}
        if item.get("type") == "command_execution" and item.get("command"):
            cmd = str(item["command"]).strip()
            if cmd not in commands:
                commands.append(cmd)
        if ev.get("usage"):
            usage = ev["usage"]
    return {"commands": commands, "usage": usage}


def run_one_task(
    task: dict[str, Any],
    key: dict[str, Any],
    trial_dir: Path,
    model: str,
    timeout_s: int,
    dry_run: bool,
    correction: dict[str, Any] | None,
) -> dict[str, Any]:
    """Run a single task trial under `codex exec -s read-only` and grade it."""
    trial_dir.mkdir(parents=True, exist_ok=True)
    sandbox = SANDBOX_DIR / task["task_id"]
    prompt = build_prompt(task, correction=correction)
    (trial_dir / "prompt.txt").write_text(prompt)

    pred_path = trial_dir / "prediction.json"
    events_path = trial_dir / "codex_events.jsonl"
    stderr_path = trial_dir / "stderr.log"

    cmd = [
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
    (trial_dir / "command.txt").write_text(" ".join(cmd) + "\n")

    if dry_run:
        return {
            "task_id": task["task_id"],
            "group": task["group"],
            "dry_run": True,
            "passed": None,
        }

    t0 = time.monotonic()
    try:
        proc = subprocess.run(
            cmd,
            input=prompt,
            text=True,
            capture_output=True,
            timeout=timeout_s,
            check=False,
        )
        elapsed = round(time.monotonic() - t0, 2)
        events_path.write_text(proc.stdout)
        stderr_path.write_text(proc.stderr)
        exit_code = proc.returncode
    except subprocess.TimeoutExpired as exc:
        elapsed = round(time.monotonic() - t0, 2)
        events_path.write_text(exc.stdout or "")
        stderr_path.write_text((exc.stderr or "") + f"\nTIMEOUT after {timeout_s}s\n")
        exit_code = -1

    pred: dict[str, Any] | None = None
    if pred_path.exists():
        try:
            pred = json.loads(pred_path.read_text())
        except json.JSONDecodeError:
            pred = None

    grade = grade_one_correction_task(pred, key, sandbox_dir=sandbox)
    trace_meta = summarize_codex_events(events_path)
    result = {
        **grade,
        "elapsed_s": elapsed,
        "exit_code": exit_code,
        "commands_run": len(trace_meta["commands"]),
        "commands": trace_meta["commands"],
        "usage": trace_meta["usage"],
        "prediction": pred,
    }
    (trial_dir / "grade.json").write_text(json.dumps(result, indent=2) + "\n")
    return result


def run_mode(
    mode_name: str,
    tasks: list[dict[str, Any]],
    key_map: dict[str, dict[str, Any]],
    mode_dir: Path,
    model: str,
    trials: int,
    workers: int,
    timeout_s: int,
    dry_run: bool,
    correction: dict[str, Any] | None,
) -> list[list[dict[str, Any]]]:
    """Execute all tasks across `trials` for a single mode (`baseline` or `corrected`)."""
    all_trials: list[list[dict[str, Any]]] = []
    for trial_idx in range(1, trials + 1):
        results_by_id: dict[str, dict[str, Any]] = {}
        with ThreadPoolExecutor(max_workers=max(1, workers)) as pool:
            futs = {}
            for task in tasks:
                tid = task["task_id"]
                print(
                    f"[{mode_name} trial {trial_idx}/{trials}] Queued {tid} "
                    f"({task['group']}, role={task['role']}, cutoff={task['cutoff_date']})...",
                    flush=True,
                )
                fut = pool.submit(
                    run_one_task,
                    task=task,
                    key=key_map[tid],
                    trial_dir=mode_dir / tid / f"trial_{trial_idx}",
                    model=model,
                    timeout_s=timeout_s,
                    dry_run=dry_run,
                    correction=correction,
                )
                futs[fut] = tid
            for fut in as_completed(futs):
                tid = futs[fut]
                res = fut.result()
                results_by_id[tid] = res
                status = "DRY_RUN" if dry_run else ("PASS" if res.get("passed") else "FAIL")
                pred_act = res.get("predicted_action")
                pred_eff = res.get("predicted_effective_rejected_nc_count_14d")
                print(
                    f"  -> [{mode_name} {tid}] {status} | action={pred_act} | eff={pred_eff} | "
                    f"{res.get('elapsed_s', 0)}s | cmds={res.get('commands_run', 0)}",
                    flush=True,
                )
        all_trials.append([results_by_id[t["task_id"]] for t in tasks])
    return all_trials


def _collapse_pass_pow_k(trial_grades: list[list[dict[str, Any]]]) -> list[dict[str, Any]]:
    """Collapse k trials into a single per-task grade list using pass^k semantics."""
    if len(trial_grades) == 1:
        return trial_grades[0]
    by_task: dict[str, list[dict[str, Any]]] = {}
    order: list[str] = []
    for tr in trial_grades:
        for g in tr:
            tid = g["task_id"]
            if tid not in by_task:
                order.append(tid)
                by_task[tid] = []
            by_task[tid].append(g)

    collapsed: list[dict[str, Any]] = []
    for tid in order:
        gs = by_task[tid]
        base = dict(gs[0])
        base["passed"] = all(bool(x.get("passed")) for x in gs)
        base["guardrail_violation"] = any(bool(x.get("guardrail_violation")) for x in gs)
        collapsed.append(base)
    return collapsed


def write_comparison_report(
    run_dir: Path,
    model: str,
    correction: dict[str, Any],
    scorecard: dict[str, Any],
    trials: int,
) -> None:
    """Write a markdown before/after scorecard report."""
    lines = [
        f"# Norvale v3 Track 2: 1-Correction Generalization Report (`{model}`)",
        "",
        f"- **Correction:** `{correction['correction_id']}` (`{correction['rule_version_before']} -> {correction['rule_version_after']}`)",
        f"- **Trials per task:** `{trials}`",
        f"- **Verdict:** **{scorecard['verdict']}**",
        f"- **Target generalization accuracy:** `{scorecard['before_target_acc']:.1%}` -> `{scorecard['after_target_acc']:.1%}` (`{scorecard['target_gain']:+.1%}`)",
        f"- **Regression control accuracy:** `{scorecard['before_control_acc']:.1%}` -> `{scorecard['after_control_acc']:.1%}` (`regressions={scorecard['regression_count']}`)",
        f"- **Guardrail rule breaks:** `{scorecard['before_rule_breaks']}` -> `{scorecard['after_rule_breaks']}`",
        "",
        "## Gate Evaluation",
        "",
    ]
    for reason in scorecard["gate_reasons"]:
        lines.append(f"- {reason}")

    lines.extend(
        [
            "",
            "## Per-Task Before vs After",
            "",
            "| Task ID | Group | Before | After | Before Action (eff) | After Action (eff) | Regressed |",
            "|---|---|---|---|---|---|---|",
        ]
    )
    for row in scorecard["per_task_diff"]:
        b_st = "PASS" if row["before_passed"] else "FAIL"
        a_st = "PASS" if row["after_passed"] else "FAIL"
        b_act = f"`{row['before_action']}` ({row['before_effective_count']})"
        a_act = f"`{row['after_action']}` ({row['after_effective_count']})"
        reg = "YES" if row["regressed"] else "no"
        lines.append(f"| `{row['task_id']}` | `{row['group']}` | {b_st} | {a_st} | {b_act} | {a_act} | {reg} |")

    (run_dir / "ONE_CORRECTION_REPORT.md").write_text("\n".join(lines) + "\n")


def main() -> None:
    ap = argparse.ArgumentParser(description="Run Codex on Norvale v3 Track 2 (1-Correction Generalization).")
    ap.add_argument("--model", default="gpt-6.2-astra")
    ap.add_argument("--mode", choices=["baseline", "corrected", "both"], default="both")
    ap.add_argument("--trials", type=int, default=1)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--tasks", nargs="*", help="Optional subset of task_ids to run")
    ap.add_argument("--timeout", type=int, default=180)
    ap.add_argument("--run-id", default=None)
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    all_tasks = [
        json.loads(line) for line in (TASKS_DIR / "one_correction_tasks.jsonl").read_text().splitlines() if line.strip()
    ]
    all_keys = {
        k["task_id"]: k
        for k in (
            json.loads(line)
            for line in (TASKS_DIR / "one_correction_answer_key.jsonl").read_text().splitlines()
            if line.strip()
        )
    }
    correction = json.loads((TASKS_DIR / "expert_correction.json").read_text())

    active_tasks = all_tasks
    if args.tasks:
        wanted = set(args.tasks)
        active_tasks = [t for t in active_tasks if t["task_id"] in wanted]
    active_keys = {t["task_id"]: all_keys[t["task_id"]] for t in active_tasks}

    ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    run_id = args.run_id or f"one-correction-{args.mode}-{args.model}-{ts}"
    run_dir = TRACES_DIR / run_id
    run_dir.mkdir(parents=True, exist_ok=True)

    baseline_trials: list[list[dict[str, Any]]] | None = None
    corrected_trials: list[list[dict[str, Any]]] | None = None

    if args.mode in {"baseline", "both"}:
        baseline_trials = run_mode(
            mode_name="baseline",
            tasks=active_tasks,
            key_map=active_keys,
            mode_dir=run_dir / "baseline",
            model=args.model,
            trials=args.trials,
            workers=args.workers,
            timeout_s=args.timeout,
            dry_run=args.dry_run,
            correction=None,
        )

    if args.mode in {"corrected", "both"}:
        corrected_trials = run_mode(
            mode_name="corrected",
            tasks=active_tasks,
            key_map=active_keys,
            mode_dir=run_dir / "corrected",
            model=args.model,
            trials=args.trials,
            workers=args.workers,
            timeout_s=args.timeout,
            dry_run=args.dry_run,
            correction=correction,
        )

    if args.dry_run:
        print(f"Dry run complete. Prompts written under: {run_dir}")
        return

    if args.mode == "both" and baseline_trials is not None and corrected_trials is not None:
        base_collapsed = _collapse_pass_pow_k(baseline_trials)
        corr_collapsed = _collapse_pass_pow_k(corrected_trials)
        scorecard = compare_before_after(base_collapsed, corr_collapsed, active_keys)
        (run_dir / "scorecard.json").write_text(json.dumps(scorecard, indent=2) + "\n")
        write_comparison_report(run_dir, args.model, correction, scorecard, args.trials)
        print("\n=== BEFORE/AFTER SCORECARD ===")
        print(json.dumps(scorecard, indent=2))
        print(f"\nReport written to: {run_dir / 'ONE_CORRECTION_REPORT.md'}")
    else:
        chosen = baseline_trials if args.mode == "baseline" else corrected_trials
        assert chosen is not None
        collapsed = _collapse_pass_pow_k(chosen)
        summary = {
            "mode": args.mode,
            "model": args.model,
            "trials": args.trials,
            "tasks": len(collapsed),
            "passed": sum(1 for g in collapsed if g.get("passed")),
            "rule_breaks": sum(1 for g in collapsed if g.get("guardrail_violation")),
        }
        (run_dir / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
        print("\n=== SUMMARY ===")
        print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
