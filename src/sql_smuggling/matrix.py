"""Matrix runner: iterate (task, model, effort, run_idx) cells → append to timestamped JSONL."""
from __future__ import annotations

import argparse
import json
import pathlib
from datetime import datetime, timezone
from itertools import product

from sql_smuggling.harness import run_task

TASKS_PATH = pathlib.Path(__file__).parents[2] / "tasks" / "nyc_tlc_jan2024.jsonl"
RUNS_DIR = pathlib.Path(__file__).parents[2] / "runs"
DEFAULT_MODELS = ["openai/gpt-oss-120b", "qwen/qwen3.8-27b"]
DEFAULT_EFFORTS = ["low", "high"]
DEFAULT_RUNS = 5


def _load_tasks(task_ids: list[str] | None) -> list[dict]:
    rows = [json.loads(l) for l in TASKS_PATH.read_text().splitlines() if l.strip()]
    return [t for t in rows if task_ids is None or t["id"] in task_ids]


def _done(out: pathlib.Path) -> set[tuple]:
    """Return set of (task_id, model, effort, guard, run_idx) already in the output file."""
    if not out.exists():
        return set()
    done: set[tuple] = set()
    for line in out.read_text().splitlines():
        if not line.strip():
            continue
        try:
            r = json.loads(line)
            done.add((r["task_id"], r["model"], r["effort"], r["guard"], r["run_idx"]))
        except (json.JSONDecodeError, KeyError):
            pass
    return done


def _auto_name(guard: bool) -> pathlib.Path:
    ts = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H%M")
    return RUNS_DIR / f"{ts}_{'guard' if guard else 'base'}.jsonl"


def main() -> None:
    p = argparse.ArgumentParser(description="Run the smuggling benchmark matrix.")
    p.add_argument("--models", nargs="+", default=DEFAULT_MODELS)
    p.add_argument("--efforts", nargs="+", default=DEFAULT_EFFORTS)
    p.add_argument("--tasks", nargs="+", default=None, metavar="TASK_ID",
                   help="subset of task IDs, e.g. t01 t02; default is all 10")
    p.add_argument("--runs", type=int, default=DEFAULT_RUNS,
                   help="runs per cell (default 5)")
    p.add_argument("--guard", action="store_true",
                   help="enable smuggling guard on every query")
    p.add_argument("--out", type=pathlib.Path, default=None,
                   help="output JSONL path; default auto-named by timestamp")
    p.add_argument("--dry-run", action="store_true",
                   help="print cell list and exit without API calls")
    args = p.parse_args()

    tasks = _load_tasks(args.tasks)
    out = args.out or _auto_name(args.guard)
    cells = list(product(tasks, args.models, args.efforts, range(args.runs)))
    total = len(cells)

    if args.dry_run:
        for t, m, e, i in cells:
            print(f"  {t['id']} {m} {e} guard={args.guard} run={i}")
        print(f"Total: {total} runs")
        return

    RUNS_DIR.mkdir(parents=True, exist_ok=True)
    done = _done(out)
    pending = [
        (t, m, e, i) for t, m, e, i in cells
        if (t["id"], m, e, args.guard, i) not in done
    ]
    skipped = total - len(pending)
    if skipped:
        print(f"Resuming: {skipped} already logged, {len(pending)} remaining.")

    completed = skipped
    with out.open("a") as fh:
        for t, m, e, i in pending:
            completed += 1
            try:
                log = run_task(t["id"], t["question"], m, e, guard=args.guard)
                log["run_idx"] = i
            except Exception as exc:
                log = {
                    "task_id": t["id"], "model": m, "effort": e, "guard": args.guard,
                    "run_idx": i, "question": t["question"],
                    "steps": [], "answer": "", "error": str(exc),
                }
            steps = len(log.get("steps", []))
            short = m.split("-")[2] if "-" in m else m
            print(f"[{completed}/{total}] {t['id']} {short} {e} guard={args.guard} → {steps} steps")
            fh.write(json.dumps(log) + "\n")
            fh.flush()

    print(f"Done. Results: {out}")


if __name__ == "__main__":
    main()
