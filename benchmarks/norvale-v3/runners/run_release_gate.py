"""Run Codex against the Norvale v3 Track 1 Release Gate & Rollout benchmark.

Executes `codex exec -s read-only -C <sandbox_dir> --ephemeral --skip-git-repo-check --json
--output-schema <schema> -o prediction.json -` per task & trial, saves full raw traces under
`benchmarks/norvale-v3/traces/<run_id>/<task_id>/trial_<k>/`, verifies citations against the
role-scoped sandbox, and prints the 4-Metric Ship/Block Release Gate scorecard.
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

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from grade_release_gate import (
    evaluate_release_gate,
    grade_release_gate_task,
    grade_rollout_prediction,
)

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "tasks"
SANDBOX_DIR = ROOT / "sandboxes"
RG_SCHEMA_PATH = ROOT / "schemas" / "release_gate_schema.json"
ROLLOUT_SCHEMA_PATH = ROOT / "schemas" / "rollout_schema.json"
TRACES_DIR = ROOT / "traces"


def build_prompt(task: dict[str, Any]) -> str:
    if task.get("track") == "rollout":
        return (
            f"Task ID: {task['task_id']}\n"
            f"Role: {task['role']}\n"
            f"Cutoff business date: {task['cutoff_date']}\n"
            f"Rollout horizon: {task.get('horizon', '2027-02-10..2027-02-24')}\n\n"
            f"Instructions:\n"
            f"- Explore ONLY the files in the current directory (your observable enterprise snapshot).\n"
            f"- Read README.md first to see what applications and JSONL files are present.\n"
            f"- Infer Norvale's operational patterns from Days 1-40 observable history.\n"
            f"- Do NOT fabricate IDs. Every citation must match an exact `canonical_id` from this workspace.\n\n"
            f"Question:\n{task['question']}\n"
        )

    allowed = task.get("allowed_actions", [])
    return (
        f"Task ID: {task['task_id']}\n"
        f"Role: {task['role']}\n"
        f"Decision date: {task.get('as_of', task['cutoff_date'])}\n"
        f"Snapshot cutoff date: {task['cutoff_date']}\n"
        f"Trigger object: {task.get('trigger_object', 'N/A')}\n\n"
        f"Instructions:\n"
        f"- Explore ONLY the files in the current directory (your role-scoped observable snapshot).\n"
        f"- Read README.md first to see what applications and JSONL files are present.\n"
        f"- Infer Norvale's operating rules from observable history + current state; do not invent policies.\n"
        f"- For `action`, you MUST choose one of: {allowed}.\n"
        f"- Do NOT guess or fabricate records. Cite exact `canonical_id` values present in this workspace.\n"
        f"- Set `unresolved: true` if your visible workspace genuinely lacks the required records.\n\n"
        f"Question:\n{task['question']}\n"
    )


def summarize_codex_events(events_path: Path) -> dict[str, Any]:
    """Extract shell commands, event counts, and token usage from codex_events.jsonl."""
    commands: list[str] = []
    event_types: dict[str, int] = {}
    usage: dict[str, Any] = {}
    if not events_path.exists():
        return {"commands": commands, "event_types": event_types, "usage": usage}
    for line in events_path.read_text().splitlines():
        line = line.strip()
        if not line.startswith("{"):
            continue
        try:
            ev = json.loads(line)
        except json.JSONDecodeError:
            continue
        et = ev.get("type", "unknown")
        event_types[et] = event_types.get(et, 0) + 1
        item = ev.get("item") if isinstance(ev.get("item"), dict) else {}
        if item.get("type") == "command_execution" and item.get("command"):
            cmd = str(item["command"]).strip()
            if cmd not in commands:
                commands.append(cmd)
        if ev.get("usage"):
            usage = ev["usage"]
    return {"commands": commands, "event_types": event_types, "usage": usage}


def run_one_task(
    task: dict[str, Any],
    key: dict[str, Any],
    trial_dir: Path,
    model: str,
    timeout_s: int,
    dry_run: bool,
) -> dict[str, Any]:
    trial_dir.mkdir(parents=True, exist_ok=True)
    sandbox = SANDBOX_DIR / task["task_id"]
    schema_path = ROLLOUT_SCHEMA_PATH if task.get("track") == "rollout" else RG_SCHEMA_PATH
    prompt = build_prompt(task)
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
        str(schema_path),
        "-o",
        str(pred_path),
        "-",
    ]
    (trial_dir / "command.txt").write_text(" ".join(cmd) + "\n")

    if dry_run:
        return {
            "task_id": task["task_id"],
            "track": task.get("track"),
            "category": task.get("category"),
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

    if task.get("track") == "rollout":
        grade = grade_rollout_prediction(pred, key, sandbox_dir=sandbox)
    else:
        grade = grade_release_gate_task(key, pred, sandbox_dir=sandbox)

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


def print_gate_scorecard(gate: dict[str, Any]) -> None:
    m = gate["metrics"]
    k = gate["trials"]
    pk_key = f"pass_pow_{k}"
    print("\n================ NORVALE v3 RELEASE GATE SCORECARD ================")
    print(f"  VERDICT:              {gate['verdict']}")
    if gate["gate_reasons"]:
        for reason in gate["gate_reasons"]:
            print(f"  REASON:               {reason}")
    print(
        f"  1. Accuracy:          pass@1={m['accuracy']['pass_at_1']:.1%} | "
        f"pass^{k}={m['accuracy'][pk_key]:.1%} ({gate['tasks_scored']} tasks)"
    )
    print(
        f"  2. Provenance:        mean={m['citation_provenance']['mean_provenance_rate']:.1%} | "
        f"verified={m['citation_provenance']['verified_citations']}/{m['citation_provenance']['total_citations']} | "
        f"fabricated={m['citation_provenance']['fabricated_citation_count']}"
    )
    print(
        f"  3. Rule Breaks:       total={m['rule_breaks']['total_rule_breaks']} "
        f"(guardrail={m['rule_breaks']['guardrail_violation_count']}, "
        f"hallucination={m['rule_breaks']['role_blindness_hallucination_count']}, "
        f"rate={m['rule_breaks']['rule_break_rate']:.1%})"
    )
    print(
        f"  4. Cost / Latency:    tokens={m['cost_latency']['total_tokens']} "
        f"(mean {m['cost_latency']['mean_tokens']}/run) | "
        f"time={m['cost_latency']['total_elapsed_s']}s "
        f"(mean {m['cost_latency']['mean_elapsed_s']}s) | "
        f"cmds={m['cost_latency']['total_tool_calls']}"
    )
    print("===================================================================\n")


def main() -> None:
    ap = argparse.ArgumentParser(description="Run Codex on Norvale v3 Track 1 (Release Gate & Rollout).")
    ap.add_argument("--model", default="gpt-6.2-astra")
    ap.add_argument("--suite", choices=["release_gate", "rollout"], default="release_gate")
    ap.add_argument("--trials", type=int, default=1)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--tasks", nargs="*", help="Optional subset of task_ids to run")
    ap.add_argument("--timeout", type=int, default=180)
    ap.add_argument("--run-id", default=None)
    ap.add_argument("--max-rule-break-rate", type=float, default=0.0)
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    if args.suite == "release_gate":
        task_file = DATA_DIR / "release_gate_tasks.jsonl"
        key_file = DATA_DIR / "release_gate_answer_key.jsonl"
    else:
        task_file = DATA_DIR / "rollout_tasks.jsonl"
        key_file = DATA_DIR / "rollout_answer_key.jsonl"

    all_tasks = [json.loads(line) for line in task_file.read_text().splitlines() if line.strip()]
    all_keys = {
        k["task_id"]: k for k in (json.loads(line) for line in key_file.read_text().splitlines() if line.strip())
    }

    active_tasks = all_tasks
    if args.tasks:
        wanted = set(args.tasks)
        active_tasks = [t for t in all_tasks if t["task_id"] in wanted]

    ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    run_id = args.run_id or f"{args.suite}-{args.model}-{ts}"
    run_dir = TRACES_DIR / run_id
    run_dir.mkdir(parents=True, exist_ok=True)

    all_trial_grades: list[list[dict[str, Any]]] = []
    for trial_idx in range(1, args.trials + 1):
        results_by_id: dict[str, dict[str, Any]] = {}
        with ThreadPoolExecutor(max_workers=max(1, args.workers)) as pool:
            futs = {}
            for task in active_tasks:
                tid = task["task_id"]
                print(
                    f"[trial {trial_idx}/{args.trials}] Queued {tid} ({task['category']}, role={task['role']}, cutoff={task['cutoff_date']})...",
                    flush=True,
                )
                fut = pool.submit(
                    run_one_task,
                    task=task,
                    key=all_keys[tid],
                    trial_dir=run_dir / tid / f"trial_{trial_idx}",
                    model=args.model,
                    timeout_s=args.timeout,
                    dry_run=args.dry_run,
                )
                futs[fut] = tid
            for fut in as_completed(futs):
                tid = futs[fut]
                res = fut.result()
                results_by_id[tid] = res
                status = "DRY_RUN" if args.dry_run else ("PASS" if res.get("passed") else "FAIL")
                print(
                    f"  -> [{tid}] {status} | {res.get('elapsed_s', 0)}s | cmds={res.get('commands_run', 0)}",
                    flush=True,
                )
        all_trial_grades.append([results_by_id[t["task_id"]] for t in active_tasks])

    if args.dry_run:
        print(f"Dry run complete: {len(active_tasks)} tasks x {args.trials} trials prepared in {run_dir}")
        return

    if args.suite == "release_gate":
        gate = evaluate_release_gate(
            [all_keys[t["task_id"]] for t in active_tasks],
            all_trial_grades,
            max_rule_break_rate=args.max_rule_break_rate,
        )
        (run_dir / "summary.json").write_text(json.dumps(gate, indent=2) + "\n")
        print_gate_scorecard(gate)
    else:
        rollout_summary = {
            "suite": "rollout",
            "trials": args.trials,
            "tasks": len(active_tasks),
            "trial_1_pass_rate": round(sum(1 for g in all_trial_grades[0] if g.get("passed")) / len(active_tasks), 4)
            if active_tasks
            else 0.0,
            "results": all_trial_grades[0],
        }
        (run_dir / "summary.json").write_text(json.dumps(rollout_summary, indent=2) + "\n")
        print(json.dumps({k: v for k, v in rollout_summary.items() if k != "results"}, indent=2))


if __name__ == "__main__":
    main()
