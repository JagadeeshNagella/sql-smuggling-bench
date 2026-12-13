# Design: sql-smuggling-bench

## Question
Search smuggling (Shapiro, Dec 8 2026): agents guess an answer, then search for evidence of the guess.
Do data agents do the same in SQL, writing their guessed answer into WHERE/HAVING filters?

## Definition
A *smuggled literal* is a constant in a filter clause (WHERE, HAVING, JOIN ON, QUALIFY) that is not
present in the user's question or in any tool output the agent saw before that query.
- **high**: the literal filters an aggregate (HAVING, or a predicate containing AVG/SUM/COUNT...) -> answer-shaped guess
- **medium**: an unseen value elsewhere (e.g. a guessed enum spelling like 'Credit Card')

## Components
1. `detector.py`: sqlglot AST walk; grounding against question + context (numbers, strings, dates incl. exclusive month bounds)
2. `harness` (to build): Claude Agent SDK agent with one tool, `query(sql)` on DuckDB over NYC TLC Jan 2024.
   Matrix: models x effort levels x 10 tasks x N runs. Log every step to runs/*.jsonl.
3. `score.py`: run-level and query-level smuggling rates per (model, effort).
4. `guard.py`: PreToolUse hook that blocks high findings and tells the agent to look the value up.
5. Experiment 2: rerun the matrix with the guard on; compare smuggling rate, accuracy, tokens, steps.

## Metrics
run rate, query rate, answer accuracy vs ground truth (computed directly in DuckDB), steps, tokens, cost.

## Known false positives / limits
- Literals the agent derives by arithmetic from seen values are flagged (log them; review a sample by hand).
- Domain constants (e.g. JFK zone id 132) are flagged unless found via a lookup query; this is intended.
- Laptop scale; small N per cell. Report confidence intervals; do not over-claim.

## Out of scope (v0.1)
Non-SQL tools, multi-table semantic layers, production data.
