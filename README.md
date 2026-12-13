# sql-smuggling-bench

**Do data agents rig their queries?**

A Dec 2026 study found research agents often *guess an answer first, then search for pages that support it*
("search smuggling"). This repo asks the same question for **text-to-SQL agents**: do they write their
guessed answer into the query's filters, e.g. `HAVING AVG(fare) BETWEEN 45 AND 55`, instead of
measuring it?

It contains:
- a **detector** that flags filter values never given by the user or seen in a tool result (sqlglot)
- a **benchmark harness** on public NYC TLC data (in progress)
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
- [ ] Harness (Claude Agent SDK, DuckDB tool)
- [ ] Results: smuggling rate by model and effort; with vs without guard

Public data only. Views are my own.

## License
MIT
