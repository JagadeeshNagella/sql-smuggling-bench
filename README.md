# sql-smuggling-bench

> **150 runs. 0 smuggling detections. The hypothesis lives.**

A sqlglot-based benchmark for whether text-to-SQL agents embed guessed
answers as literals in `WHERE` / `HAVING` / `JOIN` clauses instead of
actually measuring. Two open-weight models, 10 NYC TLC yellow-taxi tasks,
DuckDB ground truth.

| Model                 | Runs | Smuggled | Tool errors |
|-----------------------|-----:|---------:|------------:|
| `openai/gpt-oss-120b` |  100 |        0 |           0 |
| `qwen3-27b`           |   50 |        0 |           0 |

Why 0 is not a clean bill of health → [full write-up](https://jagadeeshnagella.github.io/blog/sql-smuggling-bench/).

Ships with a Claude Code `PreToolUse` guard hook that rejects smuggled SQL before DuckDB sees it.

## Background

A Dec 2026 study found research agents often *guess an answer first, then search for pages that support it*
("search smuggling"). This repo asks the same question for **text-to-SQL agents**: do they write their
guessed answer into the query's filters, e.g. `HAVING AVG(fare) BETWEEN 45 AND 55`, instead of
measuring it?

It contains:
- a **detector** that flags filter values never given by the user or seen in a tool result (sqlglot)
- a **benchmark harness** on public NYC TLC data (DuckDB)
- a **guard hook** for Claude Code that blocks guessed values and tells the agent to look them up

## Quick start
```bash
make setup && make test
python -c "from sql_smuggling import detect; print(detect(\"SELECT AVG(fare) FROM t HAVING AVG(fare) > 48\", 'average fare?'))"
```

## Guard hook
Install, then merge `hooks/settings.example.json` into `.claude/settings.json` (set the matcher to your SQL tool name).

## Status
- [x] Detector + tests
- [x] Guard hook
- [x] Harness (DuckDB tool, two open-weight models via Groq)
- [x] First results: 150 runs, 0 smuggling — see [blog](https://jagadeeshnagella.github.io/blog/sql-smuggling-bench/)
- [ ] Round two: underspecified questions (no numeric anchors)

Public data only. Views are my own.

## License
MIT
