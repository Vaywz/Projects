#!/usr/bin/env python3
"""Token usage, tool calls and timing of one Claude Code session, read from its transcript (for the live A/B
benchmark in docs/benchmark-protocol.md). Numbers only: no message text is printed.

    python3 -B tests/session_usage.py TRANSCRIPT.jsonl [--json]

TRANSCRIPT is the session's file under the Claude Code projects folder (`~/.claude/projects/<project>/<id>.jsonl`;
`/status` or the newest file there names it). Subagent transcripts in `<id>/subagents/*.jsonl` are added and also
reported apart. Each API response is counted once (by message id). "first request" is the first API call of the main
session: its input + cache write + cache read is the initial context the model saw (system prompt, tools, plugin
listings, preloaded skills, CLAUDE.md, memory and the first user message). Everything is as the transcript recorded
it; a field the transcript lacks is reported as unavailable, never estimated.
"""
import argparse
import datetime as dt
import json
from pathlib import Path

FIELDS = ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens", "output_tokens")


def parse_time(s):
    try:
        return dt.datetime.fromisoformat(str(s).replace("Z", "+00:00"))
    except ValueError:
        return None


def read(path):
    seen, calls, tools, agents, times, first = set(), 0, 0, 0, [], None
    totals = dict.fromkeys(FIELDS, 0)
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            try:
                d = json.loads(line)
            except ValueError:
                continue
            t = parse_time(d.get("timestamp")) if d.get("timestamp") else None
            if t and d.get("type") in ("user", "assistant"):
                times.append(t)
            m = d.get("message")
            if d.get("type") != "assistant" or not isinstance(m, dict):
                continue
            for block in m.get("content") or []:
                if isinstance(block, dict) and block.get("type") == "tool_use":
                    tools += 1
                    if block.get("name") in ("Agent", "Task"):
                        agents += 1
            u, mid = m.get("usage"), m.get("id") or d.get("requestId")
            if not isinstance(u, dict) or mid in seen:
                continue
            seen.add(mid)
            calls += 1
            for k in FIELDS:
                totals[k] += int(u.get(k) or 0)
            if first is None:
                first = {k: int(u.get(k) or 0) for k in FIELDS}
                first["initial_context_tokens"] = (first["input_tokens"] + first["cache_creation_input_tokens"]
                                                   + first["cache_read_input_tokens"])
    wall = (max(times) - min(times)).total_seconds() if len(times) > 1 else None
    return {"api_calls": calls, "tokens": totals, "tool_calls": tools, "agent_calls": agents,
            "wall_clock_s": wall, "first_request": first}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("transcript")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    main_path = Path(a.transcript)
    out = {"main": read(main_path), "subagents": {}}
    sub = main_path.with_suffix("") / "subagents"
    if sub.is_dir():
        for f in sorted(sub.glob("*.jsonl")):
            out["subagents"][f.stem] = read(f)
    total = dict.fromkeys(FIELDS, 0)
    for r in [out["main"]] + list(out["subagents"].values()):
        for k in FIELDS:
            total[k] += r["tokens"][k]
    out["all_tokens"] = total
    if a.json:
        print(json.dumps(out, indent=2))
        return 0
    m = out["main"]
    print("main session: %d API call(s), %d tool call(s), %d agent call(s), wall clock %s" % (
        m["api_calls"], m["tool_calls"], m["agent_calls"],
        "%.1f s" % m["wall_clock_s"] if m["wall_clock_s"] is not None else "unavailable"))
    print("  tokens: " + ", ".join("%s %d" % (k, v) for k, v in m["tokens"].items()))
    if m["first_request"]:
        print("  first request (initial context): %d tokens (uncached %d, cache write %d, cache read %d)" % (
            m["first_request"]["initial_context_tokens"], m["first_request"]["input_tokens"],
            m["first_request"]["cache_creation_input_tokens"], m["first_request"]["cache_read_input_tokens"]))
    for name, r in out["subagents"].items():
        print("subagent %s: %d API call(s), %d tool call(s); %s" % (
            name, r["api_calls"], r["tool_calls"], ", ".join("%s %d" % kv for kv in r["tokens"].items())))
    print("all: " + ", ".join("%s %d" % kv for kv in total.items()))
    print("(as recorded in the transcript; API duration is not in it: use /cost or /status in the session)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
