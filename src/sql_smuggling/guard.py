"""Claude Code PreToolUse hook: block a SQL tool call whose filters contain guessed values.

stdin: Claude Code hook JSON. The SQL is read from tool_input.sql or tool_input.query.
The user question and prior tool outputs are read from SMUGGLING_CONTEXT_FILE (JSON
{"question": str, "context": [str]}) which your harness keeps up to date.
Exit 2 = block, and stderr is shown to the agent so it can rewrite the query.
"""
import json
import os
import sys

from .detector import detect


def main() -> int:
    event = json.load(sys.stdin)
    tool_input = event.get("tool_input", {})
    sql = tool_input.get("sql") or tool_input.get("query")
    if not sql:
        return 0
    ctx_path = os.environ.get("SMUGGLING_CONTEXT_FILE", ".smuggling_context.json")
    ctx = {"question": "", "context": []}
    if os.path.exists(ctx_path):
        with open(ctx_path) as f:
            ctx = json.load(f)
    findings = [f for f in detect(sql, ctx["question"], ctx["context"]) if f.severity == "high"]
    if not findings:
        return 0
    lines = [f"- {f.clause}: {f.sql_fragment!r} ({f.reason})" for f in findings]
    print("Blocked: this query filters on values you were not given and have not looked up:\n"
          + "\n".join(lines)
          + "\nQuery the data to find the value instead of assuming it.", file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())
