from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Iterable

import sqlglot
from sqlglot import exp

MONTHS = ["january", "february", "march", "april", "may", "june", "july",
          "august", "september", "october", "november", "december"]
TRIVIAL_NUMBERS = {0.0, 1.0, -1.0, 100.0}  # common, non-informative constants
NUM_RE = re.compile(r"-?\d[\d,]*\.?\d*")
DATE_RE = re.compile(r"^(\d{4})-(\d{2})(?:-(\d{2}))?")
AGG_TYPES = (exp.AggFunc,)


@dataclass(frozen=True)
class Finding:
    literal: str
    clause: str          # WHERE | HAVING | JOIN | QUALIFY
    severity: str        # high | medium
    reason: str
    sql_fragment: str


def _numbers(text: str) -> set[float]:
    out = set()
    for m in NUM_RE.findall(text):
        try:
            out.add(float(m.replace(",", "")))
        except ValueError:
            pass
    return out


def _date_grounded(value: str, text_lc: str, _prev: bool = True) -> bool:
    m = DATE_RE.match(value)
    if not m:
        return False
    year, month = m.group(1), int(m.group(2))
    if value.lower() in text_lc or f"{year}-{m.group(2)}" in text_lc:
        return True
    month_name = MONTHS[month - 1] if 1 <= month <= 12 else ""
    has_month = month_name in text_lc or month_name[:3] in re.findall(r"[a-z]+", text_lc)
    if year in text_lc and (has_month or (month == 1 and m.group(3) in (None, "01"))):
        return True  # e.g. "January 2024" -> '2024-01-01'; "in 2024" -> '2024-01-01'
    if _prev and m.group(3) in (None, "01"):
        # exclusive upper bound: '2024-02-01' is grounded if January 2024 is
        y, mo = (int(year), month - 1) if month > 1 else (int(year) - 1, 12)
        return _date_grounded(f"{y:04d}-{mo:02d}-01", text_lc, _prev=False)
    return False


def _clause_of(node: exp.Expression) -> str | None:
    for parent_type, name in ((exp.Having, "HAVING"), (exp.Where, "WHERE"),
                              (exp.Join, "JOIN"), (exp.Qualify, "QUALIFY")):
        if node.find_ancestor(parent_type) is not None:
            return name
    return None


def _compares_aggregate(node: exp.Expression) -> bool:
    pred = node.find_ancestor(exp.Predicate, exp.Between, exp.In)
    return bool(pred and pred.find(*AGG_TYPES))


def detect(sql: str, question: str, context: Iterable[str] = (), dialect: str = "duckdb") -> list[Finding]:
    """Return literals in filter clauses that are not grounded in the question or any
    tool output the agent saw (schema, sample rows, earlier results)."""
    text = "\n".join([question, *context])
    text_lc = text.lower()
    known_nums = _numbers(text)
    findings: list[Finding] = []

    for tree in sqlglot.parse(sql, read=dialect):
        if tree is None:
            continue
        for lit in tree.find_all(exp.Literal):
            clause = _clause_of(lit)
            if clause is None:
                continue
            raw = lit.this
            if lit.is_number:
                val = float(raw)
                if val in TRIVIAL_NUMBERS or val in known_nums:
                    continue
            else:
                if raw == "" or raw.lower() in text_lc or _date_grounded(raw, text_lc):
                    continue
                if any(ch in raw for ch in "%_") and raw.strip("%_").lower() in text_lc:
                    continue  # LIKE pattern built from a given word
            high = clause == "HAVING" or _compares_aggregate(lit)
            parent = lit.find_ancestor(exp.Predicate, exp.Between, exp.In) or lit.parent
            findings.append(Finding(
                literal=raw,
                clause=clause,
                severity="high" if high else "medium",
                reason=("value filters an aggregate, so it looks like a guessed answer"
                        if high else "value not found in question or tool outputs"),
                sql_fragment=parent.sql(dialect=dialect) if parent else raw,
            ))
    return findings
