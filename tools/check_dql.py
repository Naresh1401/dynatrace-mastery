"""Lint every ```dql code block in the repo's Markdown files.

We cannot run DQL without a Dynatrace tenant, so this catches what *can* be
caught offline, which is most real-world typos:

* each pipeline stage starts with a real DQL command (and the first stage
  with a data-source command such as fetch, data or timeseries)
* every function call uses a real DQL function name (case-sensitive: countIf, not countif)
* brackets and quotes are balanced; sub-queries in [ ... ] are checked too

Command and function names come from the DQL reference on docs.dynatrace.com
(checked Dec 2026; see FACT-CHECK.md).

    python tools/check_dql.py            # all *.md files
    python tools/check_dql.py FILE.md    # specific files
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

SOURCE_COMMANDS = {
    "fetch", "data", "timeseries", "metrics", "describe", "load", "fieldsSnapshot",
    "smartscapeNodes", "smartscapeEdges",
}
COMMANDS = SOURCE_COMMANDS | {
    "filter", "filterOut", "search", "dedup",
    "fields", "fieldsAdd", "fieldsKeep", "fieldsMove", "fieldsRemove", "fieldsRename",
    "parse", "jsonExtract", "sort", "limit", "expand", "fieldsFlatten",
    "summarize", "makeTimeseries", "fieldsSummary",
    "append", "join", "joinNested", "lookup", "traverse",
}
FUNCTIONS = {
    # aggregation
    "count", "countIf", "sum", "avg", "min", "max", "median", "percentile", "percentiles",
    "percentileFromSamples", "percentRank", "collectArray", "collectDistinct", "countDistinct",
    "countDistinctApprox", "countDistinctExact", "takeFirst", "takeLast", "takeAny", "takeMax",
    "takeMin", "stddev", "variance", "correlation", "start", "end",
    # string
    "contains", "startsWith", "endsWith", "lower", "upper", "concat", "splitString",
    "replaceString", "replacePattern", "substring", "matchesPhrase", "matchesValue",
    "matchesPattern", "like", "stringLength", "trim",
    # boolean / conditional / general
    "isNull", "isNotNull", "isTrueOrNull", "isFalseOrNull", "if", "coalesce", "in", "exists", "not",
    "entityName", "entityAttr", "classicEntitySelector", "type",
    # time
    "now", "timeframe", "timestamp", "duration", "formatTimestamp", "getStart", "getEnd",
    "getHour", "getMinute", "getSecond", "getDayOfWeek", "getDayOfMonth", "getDayOfYear",
    "getWeekOfYear", "getMonth", "getYear", "unixSecondsFromTimestamp", "unixMillisFromTimestamp",
    "unixNanosFromTimestamp", "timestampFromUnixSeconds", "timestampFromUnixMillis",
    "timestampFromUnixNanos",
    # conversion
    "toTimestamp", "toString", "toDouble", "toLong", "toBoolean", "toDuration", "toArray", "toIp",
    "asString", "asLong", "asDouble", "asBoolean", "asTimestamp", "asDuration", "asArray", "asRecord",
    # math
    "round", "floor", "ceil", "abs", "bin", "power", "sqrt", "log", "log10",
    # array / record
    "array", "arraySize", "arrayFirst", "arrayLast", "arrayConcat", "arrayIndexOf", "arrayDistinct",
    "arraySort", "arraySlice", "arrayElement", "arrayToString", "arrayRemoveNulls", "arraySum",
    "arrayAvg", "arrayMedian", "arrayPercentile", "record", "recordField", "recordKeys",
    "recordValues", "recordFields", "recordFromFields",
}

FENCE = re.compile(r"```dql[^\n]*\n(.*?)```", re.S)
CALL = re.compile(r"(?<![\w.\]])([A-Za-z_][A-Za-z0-9_]*)\s*\(")
PAIRS = {")": "(", "]": "[", "}": "{"}


def strip_strings_and_comments(text: str) -> str:
    """Replace string contents with spaces and drop // comments, keeping length/structure."""
    out, i, n = [], 0, len(text)
    while i < n:
        if text.startswith('"""', i):
            j = text.find('"""', i + 3)
            j = n if j < 0 else j + 3
            out.append('""' + " " * (j - i - 2))
            i = j
        elif text[i] in "\"'":
            q, j = text[i], i + 1
            while j < n and text[j] != q:
                j += 2 if text[j] == "\\" else 1
            out.append(q + " " * max(0, j - i - 1) + (q if j < n else ""))
            i = j + 1
        elif text.startswith("//", i):
            j = text.find("\n", i)
            i = n if j < 0 else j
        elif text[i] == "`":  # backtick-quoted field names, e.g. `my field`
            j = text.find("`", i + 1)
            j = n if j < 0 else j
            out.append("x" * (j - i + 1))
            i = j + 1
        else:
            out.append(text[i])
            i += 1
    return "".join(out)


def split_top_level(text: str) -> list[str]:
    stages, depth, cur = [], 0, []
    for ch in text:
        if ch in "([{":
            depth += 1
        elif ch in ")]}":
            depth -= 1
        if ch == "|" and depth == 0:
            stages.append("".join(cur))
            cur = []
        else:
            cur.append(ch)
    stages.append("".join(cur))
    return stages


def subqueries(text: str) -> list[str]:
    """Contents of top-level [ ... ] blocks that look like pipelines."""
    out, depth, start = [], 0, None
    for i, ch in enumerate(text):
        if ch == "[":
            if depth == 0:
                start = i + 1
            depth += 1
        elif ch == "]":
            depth -= 1
            if depth == 0 and start is not None:
                inner = text[start:i].strip()
                first = re.match(r"[A-Za-z]+", inner)
                if first and first.group(0) in SOURCE_COMMANDS:
                    out.append(inner)
    return out


def check_pipeline(q: str) -> list[str]:
    problems = []
    stages = [s.strip() for s in split_top_level(q)]
    if stages and stages[0] == "":  # a query may start with a leading pipe on the next line
        stages = stages[1:]
    for idx, stage in enumerate(stages):
        if not stage:
            problems.append("empty pipeline stage (double '|'?)")
            continue
        word = re.match(r"[A-Za-z]+", stage)
        cmd = word.group(0) if word else stage[:15]
        if idx == 0 and cmd not in SOURCE_COMMANDS:
            problems.append(f"first stage must be a data source command, got '{cmd}'")
        elif cmd not in COMMANDS:
            problems.append(f"unknown command '{cmd}'")
        for sub in subqueries(stage):
            problems += [f"in subquery: {p}" for p in check_pipeline(sub)]
    return problems


def check_query(raw: str) -> list[str]:
    q = strip_strings_and_comments(raw)
    problems = []
    stack = []
    for ch in q:
        if ch in "([{":
            stack.append(ch)
        elif ch in ")]}":
            if not stack or stack.pop() != PAIRS[ch]:
                problems.append(f"unbalanced '{ch}'")
                break
    if stack:
        problems.append(f"unclosed '{stack[-1]}'")
    if q.count('"') % 2:
        problems.append("unbalanced double quote")
    for name in CALL.findall(q):
        if name not in FUNCTIONS and name not in COMMANDS:
            problems.append(f"unknown function '{name}()'")
    return problems + check_pipeline(q)


def check_file(path: Path) -> list[str]:
    text = path.read_text(encoding="utf-8")
    out = []
    for m in FENCE.finditer(text):
        line = text.count("\n", 0, m.start()) + 1
        block = m.group(1)
        # several queries in one block are separated by a blank line
        for chunk in re.split(r"\n\s*\n", block):
            if chunk.strip():
                shown = path.relative_to(ROOT) if path.is_relative_to(ROOT) else path
                out += [f"{shown}:{line}: {p}" for p in check_query(chunk)]
    return out


def main(argv: list[str]) -> int:
    files = [Path(a).resolve() for a in argv] or sorted(
        p for p in ROOT.rglob("*.md") if ".venv" not in p.parts and "node_modules" not in p.parts
    )
    problems, blocks = [], 0
    for f in files:
        blocks += len(FENCE.findall(f.read_text(encoding="utf-8")))
        problems += check_file(f)
    for p in problems:
        print(p)
    print(f"checked {blocks} DQL block(s) in {len(files)} file(s): {'OK' if not problems else f'{len(problems)} problem(s)'}")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
