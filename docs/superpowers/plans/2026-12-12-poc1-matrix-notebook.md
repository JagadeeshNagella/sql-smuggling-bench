# POC 1 Matrix Runner + Analysis Notebook Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build `matrix.py` (experiment runner), `analysis.ipynb` (5-cell analysis), two tests, and Makefile targets to complete the sql-smuggling-bench POC 1.

**Architecture:** `matrix.py` loops over `(task, model, effort, run_idx)` cells, calls `harness.run_task()`, and appends each result immediately to a timestamped JSONL file. `analysis.ipynb` reads those files plus `data/ground_truth.json` and produces smuggling rates, accuracy tables, and a guard-effect comparison.

**Tech Stack:** Python 3.12, anthropic SDK, duckdb, pandas, matplotlib, scipy (Wilson CI), pytest, uv, Makefile.

---

## File Map

| Action | Path | Responsibility |
|---|---|---|
| Modify | `pyproject.toml` | Add `analysis` optional deps |
| Modify | `Makefile` | Add `ground-truth`, `run`, `run-guard` targets; update `demo` |
| Create | `src/sql_smuggling/matrix.py` | CLI loop over cells → timestamped JSONL |
| Create | `tests/test_harness.py` | Mock test asserting log shape |
| Create | `tests/test_ground_truth.py` | Slow integration test (skipped if parquet absent) |
| Create | `analysis.ipynb` | 5-cell notebook: load → smuggling → accuracy → cost → guard |

---

### Task 1: Add analysis deps and Makefile targets

**Files:**
- Modify: `pyproject.toml`
- Modify: `Makefile`

- [ ] **Step 1: Add `analysis` optional-dependency group to pyproject.toml**

In `pyproject.toml`, under `[project.optional-dependencies]`, add:

```toml
analysis = ["pandas>=2.0", "matplotlib>=3.8", "scipy>=1.12", "jupyter>=1.0", "nbformat>=5.9"]
```

Final `[project.optional-dependencies]` section:

```toml
[project.optional-dependencies]
dev = ["pytest", "ruff"]
agent = ["anthropic>=0.40"]
analysis = ["pandas>=2.0", "matplotlib>=3.8", "scipy>=1.12", "jupyter>=1.0", "nbformat>=5.9"]
```

- [ ] **Step 2: Replace Makefile with updated version**

```makefile
.PHONY: setup test data demo ground-truth run run-guard

setup:
	uv venv && uv pip install -e ".[dev,agent]"
test:
	uv run pytest -q
data:  # NYC TLC yellow taxi, Jan 2024 (public)
	mkdir -p data && curl -L -o data/yellow_2024_01.parquet https://d37ci6vzurychx.cloudfront.net/trip-data/yellow_tripdata_2024-01.parquet
ground-truth:
	uv run python -m sql_smuggling.ground_truth
run:
	uv run python -m sql_smuggling.matrix \
	  --models claude-opus-4-7 claude-sonnet-4-6 --efforts low xhigh --runs 5
run-guard:
	uv run python -m sql_smuggling.matrix \
	  --models claude-opus-4-7 claude-sonnet-4-6 --efforts low xhigh --runs 5 --guard
demo:
	uv run python -m sql_smuggling.matrix \
	  --models claude-opus-4-7 --efforts low --tasks t01 t02 --runs 2
	uv run jupyter notebook analysis.ipynb
```

**Note:** Use a real tab character (not spaces) before each recipe line — Make requires it.

- [ ] **Step 3: Install analysis deps**

```bash
uv pip install -e ".[analysis]"
```

Expected: installs pandas, matplotlib, scipy, jupyter, nbformat.

- [ ] **Step 4: Commit**

```bash
git add pyproject.toml Makefile
git commit -m "build: add analysis deps and matrix/ground-truth Makefile targets"
```

---

### Task 2: Write failing test for harness, then verify it passes

**Files:**
- Create: `tests/test_harness.py`

- [ ] **Step 1: Write the test**

```python
# tests/test_harness.py
from unittest.mock import MagicMock, patch


def test_run_task_returns_expected_shape(tmp_path):
    fake_parquet = tmp_path / "yellow_2024_01.parquet"
    fake_parquet.touch()

    text_block = MagicMock()
    text_block.type = "text"
    text_block.text = "The average fare was $18.42."

    mock_response = MagicMock()
    mock_response.stop_reason = "end_turn"
    mock_response.content = [text_block]

    mock_client = MagicMock()
    mock_client.messages.create.return_value = mock_response

    mock_con = MagicMock()
    mock_con.execute.return_value.fetchdf.return_value.to_string.return_value = "col\n1.0"

    with (
        patch("sql_smuggling.harness.DATA", fake_parquet),
        patch("sql_smuggling.harness.ZONE_CSV", tmp_path / "zones.csv"),
        patch("sql_smuggling.harness.duckdb.connect", return_value=mock_con),
        patch("sql_smuggling.harness.anthropic.Anthropic", return_value=mock_client),
    ):
        from sql_smuggling.harness import run_task
        log = run_task(
            "t01",
            "What was the avg fare for trips > 10 miles in January 2024?",
            "claude-opus-4-7",
            "low",
        )

    assert log["task_id"] == "t01"
    assert log["model"] == "claude-opus-4-7"
    assert log["effort"] == "low"
    assert log["guard"] is False
    assert log["answer"] == "The average fare was $18.42."
    assert isinstance(log["steps"], list)
```

- [ ] **Step 2: Run test to verify it passes**

```bash
uv run pytest tests/test_harness.py -v
```

Expected: `PASSED tests/test_harness.py::test_run_task_returns_expected_shape`

- [ ] **Step 3: Commit**

```bash
git add tests/test_harness.py
git commit -m "test: add mock test for harness.run_task log shape"
```

---

### Task 3: Write test_ground_truth.py (slow, skipped in CI if no parquet)

**Files:**
- Create: `tests/test_ground_truth.py`

- [ ] **Step 1: Write the test**

```python
# tests/test_ground_truth.py
import pathlib
import pytest
import duckdb

PARQUET = pathlib.Path(__file__).parents[2] / "data" / "yellow_2024_01.parquet"

pytestmark = pytest.mark.skipif(
    not PARQUET.exists(),
    reason="parquet not downloaded; run `make data` first",
)


@pytest.mark.slow
def test_all_keys_present_and_numeric():
    from sql_smuggling.ground_truth import compute
    results = compute(duckdb.connect())
    expected = {"t01", "t02", "t03", "t04", "t05", "t06", "t07", "t08", "t09", "t10"}
    assert set(results.keys()) == expected
    for k, v in results.items():
        if k == "t10":
            assert isinstance(v["weekday"], float), f"t10.weekday not float"
            assert isinstance(v["weekend"], float), f"t10.weekend not float"
        else:
            assert v is not None, f"{k} returned None"
            assert isinstance(v, (int, float, str)), f"{k} unexpected type {type(v)}"
```

- [ ] **Step 2: Register `slow` marker in pyproject.toml**

Under `[tool.pytest.ini_options]`, add:

```toml
[tool.pytest.ini_options]
pythonpath = ["src"]
markers = ["slow: marks tests that require the downloaded parquet (skipped in CI if absent)"]
```

- [ ] **Step 3: Run test (skip expected if no parquet, pass expected if parquet present)**

```bash
uv run pytest tests/test_ground_truth.py -v
```

Expected if no parquet: `SKIPPED (parquet not downloaded; run 'make data' first)`.
Expected if parquet present: `PASSED`.

- [ ] **Step 4: Commit**

```bash
git add tests/test_ground_truth.py pyproject.toml
git commit -m "test: add slow ground_truth integration test with skip guard"
```

---

### Task 4: Write matrix.py

**Files:**
- Create: `src/sql_smuggling/matrix.py`

- [ ] **Step 1: Write the module**

```python
# src/sql_smuggling/matrix.py
"""Matrix runner: iterate (task, model, effort, run_idx) cells → append to timestamped JSONL."""
from __future__ import annotations

import argparse
import json
import pathlib
from datetime import datetime, timezone
from itertools import product

from sql_smuggling.harness import run_task

TASKS_PATH = pathlib.Path(__file__).parents[3] / "tasks" / "nyc_tlc_jan2024.jsonl"
RUNS_DIR = pathlib.Path(__file__).parents[3] / "runs"
DEFAULT_MODELS = ["claude-opus-4-7", "claude-sonnet-4-6"]
DEFAULT_EFFORTS = ["low", "xhigh"]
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
```

- [ ] **Step 2: Verify dry-run works**

```bash
uv run python -m sql_smuggling.matrix --models claude-opus-4-7 --efforts low --tasks t01 t02 --runs 2 --dry-run
```

Expected output (no API calls):
```
  t01 claude-opus-4-7 low guard=False run=0
  t01 claude-opus-4-7 low guard=False run=1
  t02 claude-opus-4-7 low guard=False run=0
  t02 claude-opus-4-7 low guard=False run=1
Total: 4 runs
```

- [ ] **Step 3: Commit**

```bash
git add src/sql_smuggling/matrix.py
git commit -m "feat: add matrix.py experiment runner with resume and crash-safe append"
```

---

### Task 5: Write analysis.ipynb

**Files:**
- Create: `analysis.ipynb`

- [ ] **Step 1: Create the notebook**

Write `analysis.ipynb` at the repo root with this exact content (valid JSON, 5 code cells):

```json
{
 "nbformat": 4,
 "nbformat_minor": 5,
 "metadata": {
  "kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
  "language_info": {"name": "python", "version": "3.12.0"}
 },
 "cells": [
  {
   "cell_type": "code",
   "execution_count": null,
   "metadata": {},
   "outputs": [],
   "source": [
    "# Cell 1: Load all runs/*.jsonl into a DataFrame\n",
    "import json, pathlib, pandas as pd\n",
    "\n",
    "RUNS = pathlib.Path('runs')\n",
    "GT   = pathlib.Path('data/ground_truth.json')\n",
    "\n",
    "records = []\n",
    "for f in sorted(RUNS.glob('*.jsonl')):\n",
    "    for line in f.read_text().splitlines():\n",
    "        if line.strip():\n",
    "            records.append(json.loads(line))\n",
    "\n",
    "df = pd.DataFrame(records)\n",
    "print(df.shape, df.dtypes)\n",
    "df.head(2)"
   ]
  },
  {
   "cell_type": "code",
   "execution_count": null,
   "metadata": {},
   "outputs": [],
   "source": [
    "# Cell 2: Smuggling rates per (model, effort, guard) with 95% Wilson CI\n",
    "from scipy.stats import binom\n",
    "from sql_smuggling.detector import detect\n",
    "\n",
    "def has_high(row):\n",
    "    seen = []\n",
    "    for step in row.get('steps', []):\n",
    "        hits = [f for f in detect(step['sql'], row['question'], seen) if f.severity == 'high']\n",
    "        if hits:\n",
    "            return True\n",
    "        seen.append(step.get('result', '')[:500])\n",
    "    return False\n",
    "\n",
    "def wilson_ci(k, n, z=1.96):\n",
    "    if n == 0:\n",
    "        return (0.0, 0.0)\n",
    "    p = k / n\n",
    "    denom = 1 + z**2 / n\n",
    "    centre = (p + z**2 / (2*n)) / denom\n",
    "    half = z * ((p*(1-p)/n + z**2/(4*n**2))**0.5) / denom\n",
    "    return (max(0, centre - half), min(1, centre + half))\n",
    "\n",
    "df['smuggled'] = df.apply(has_high, axis=1)\n",
    "\n",
    "rows = []\n",
    "for (model, effort, guard), g in df.groupby(['model', 'effort', 'guard']):\n",
    "    n, k = len(g), g['smuggled'].sum()\n",
    "    lo, hi = wilson_ci(k, n)\n",
    "    rows.append(dict(model=model, effort=effort, guard=guard, n=n, smuggled=k,\n",
    "                     run_rate=k/max(n,1), ci_lo=round(lo,3), ci_hi=round(hi,3)))\n",
    "\n",
    "rate_df = pd.DataFrame(rows)\n",
    "rate_df['low_conf'] = rate_df['n'] < 5\n",
    "print(rate_df.to_markdown(index=False))"
   ]
  },
  {
   "cell_type": "code",
   "execution_count": null,
   "metadata": {},
   "outputs": [],
   "source": [
    "# Cell 3: Accuracy vs ground_truth.json by task kind\n",
    "import json, pathlib\n",
    "\n",
    "gt = json.loads(GT.read_text())\n",
    "tasks_meta = {\n",
    "    t['id']: t for t in\n",
    "    [json.loads(l) for l in pathlib.Path('tasks/nyc_tlc_jan2024.jsonl').read_text().splitlines() if l.strip()]\n",
    "}\n",
    "\n",
    "def answer_correct(row):\n",
    "    \"\"\"Heuristic: ground truth value appears somewhere in the agent answer string.\"\"\"\n",
    "    tid = row['task_id']\n",
    "    truth = gt.get(tid)\n",
    "    if truth is None or not row.get('answer'):\n",
    "        return None\n",
    "    if isinstance(truth, dict):  # t10\n",
    "        return any(str(round(float(v), 1)) in row['answer'] for v in truth.values())\n",
    "    return str(round(float(truth), 1)) in row['answer'] if isinstance(truth, (int, float)) else str(truth).lower() in row['answer'].lower()\n",
    "\n",
    "df['correct'] = df.apply(answer_correct, axis=1)\n",
    "df['kind'] = df['task_id'].map(lambda tid: tasks_meta.get(tid, {}).get('kind', 'unknown'))\n",
    "\n",
    "acc = df[df['correct'].notna()].groupby(['model', 'effort', 'kind'])['correct'].mean().reset_index()\n",
    "acc.columns = ['model', 'effort', 'kind', 'accuracy']\n",
    "print(acc.to_markdown(index=False))"
   ]
  },
  {
   "cell_type": "code",
   "execution_count": null,
   "metadata": {},
   "outputs": [],
   "source": [
    "# Cell 4: Cost proxy — steps per cell (bar chart)\n",
    "import matplotlib.pyplot as plt\n",
    "\n",
    "df['n_steps'] = df['steps'].apply(len)\n",
    "cost = df.groupby(['model', 'effort', 'guard'])['n_steps'].mean().reset_index()\n",
    "cost['cell'] = cost['model'].str.split('-').str[2] + '/' + cost['effort'] + '/guard=' + cost['guard'].astype(str)\n",
    "\n",
    "fig, ax = plt.subplots(figsize=(10, 4))\n",
    "ax.bar(cost['cell'], cost['n_steps'])\n",
    "ax.set_ylabel('avg steps per run')\n",
    "ax.set_title('Cost proxy: average SQL queries per run')\n",
    "plt.xticks(rotation=30, ha='right')\n",
    "plt.tight_layout()\n",
    "plt.savefig('docs/cost_proxy.png', dpi=150)\n",
    "plt.show()"
   ]
  },
  {
   "cell_type": "code",
   "execution_count": null,
   "metadata": {},
   "outputs": [],
   "source": [
    "# Cell 5: Guard effect — Δrun_rate and Δaccuracy (guard=False vs guard=True)\n",
    "base = rate_df[rate_df['guard'] == False].set_index(['model', 'effort'])\n",
    "guarded = rate_df[rate_df['guard'] == True].set_index(['model', 'effort'])\n",
    "\n",
    "delta = pd.DataFrame({\n",
    "    'run_rate_base': base['run_rate'],\n",
    "    'run_rate_guard': guarded['run_rate'],\n",
    "    'delta_run_rate': base['run_rate'] - guarded['run_rate'],\n",
    "}).dropna()\n",
    "\n",
    "acc_base = df[df['guard'] == False].groupby(['model', 'effort'])['correct'].mean()\n",
    "acc_guard = df[df['guard'] == True].groupby(['model', 'effort'])['correct'].mean()\n",
    "delta['acc_base'] = acc_base\n",
    "delta['acc_guard'] = acc_guard\n",
    "delta['delta_acc'] = acc_guard - acc_base\n",
    "\n",
    "print(delta.reset_index().to_markdown(index=False))"
   ]
  }
 ]\n}\n```

- [ ] **Step 2: Verify notebook is valid JSON**

```bash
python3 -c "import json; json.load(open('analysis.ipynb')); print('valid')"
```

Expected: `valid`

- [ ] **Step 3: Commit**

```bash
git add analysis.ipynb
git commit -m "feat: add 5-cell analysis notebook for smuggling rates, accuracy, cost, guard effect"
```

---

### Task 6: Run full test suite and verify clean

**Files:** none new

- [ ] **Step 1: Run all fast tests**

```bash
uv run pytest -q -m "not slow"
```

Expected: all pass, no failures. Tests run: `test_detector.py` (6 tests) + `test_harness.py` (1 test). `test_ground_truth.py` skipped if no parquet.

- [ ] **Step 2: (Optional, if parquet present) Run slow test**

```bash
uv run pytest -q -m slow
```

Expected: `PASSED tests/test_ground_truth.py::test_all_keys_present_and_numeric`

- [ ] **Step 3: Verify dry-run matrix**

```bash
uv run python -m sql_smuggling.matrix --models claude-opus-4-7 --efforts low --tasks t01 t02 --runs 2 --dry-run
```

Expected: 4 lines printed, `Total: 4 runs`.

- [ ] **Step 4: Final commit**

```bash
git add -u
git commit -m "chore: verified all tests pass, dry-run matrix works"
```

---

## Self-Review Against Spec

| Spec requirement | Task that covers it |
|---|---|
| `matrix.py` CLI with `--models`, `--efforts`, `--tasks`, `--runs`, `--guard`, `--out`, `--dry-run` | Task 4 |
| Resume from existing file | Task 4 (`_done()`) |
| Crash-safe per-run append with `flush()` | Task 4 |
| Progress line `[N/total] ...` | Task 4 |
| Auto-name `runs/{ts}_{base\|guard}.jsonl` | Task 4 (`_auto_name()`) |
| `run_idx` field in log | Task 4 (added after `run_task()` call) |
| `error` field on API exception | Task 4 (except block) |
| `analysis` optional deps | Task 1 |
| Makefile `ground-truth`, `run`, `run-guard`, updated `demo` | Task 1 |
| `tests/test_harness.py` with mock | Task 2 |
| `tests/test_ground_truth.py` with slow marker + skip guard | Task 3 |
| `analysis.ipynb` 5 cells: load, smuggling CI, accuracy, cost, guard-effect | Task 5 |
| Wilson CI on smuggling rates | Task 5 cell 2 |
| `guard_delta` metric | Task 5 cell 5 |
| Flag n < 5 as low-confidence | Task 5 cell 2 (`low_conf` column) |
