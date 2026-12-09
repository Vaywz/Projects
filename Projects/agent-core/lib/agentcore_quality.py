#!/usr/bin/env python3
"""AgentCore quality tools: rejection analytics and instruction distillation for the current project.

Deterministic and bounded; no model, network or agent. Reads only this project's runtime folder (its Concierge
sessions, in every worktree of the project) and this project's own instruction files. Never another project, never a
raw conversation history, never the plugin's own files as a target.

    python3 -I -B <plugin>/lib/agentcore_quality.py COMMAND ...      (from the project)

  analytics [--days N | --since YYYY-MM-DD [--until YYYY-MM-DD]] [--limit N] [--json] [--record]
                 recurring review failures from the ledgers of this project's Concierge sessions in the window
                 (default: the last 10 days, at most 50 sessions, ceiling 200): rejection categories, repeated
                 failing criteria, evidence gaps, repeated defects, process violations, unnecessary review cycles,
                 attempts per completed task, first-pass approval rate, anti-loop stops, duration against the
                 advisory target. Measured values and agent-reported values are kept apart; what the ledgers do not
                 hold is reported as not available. --record adds at most three unverified learning candidates
                 (deduplicated; a repeat adds nothing). Writes nothing else.
  distill [--max N] [--json]
                 instruction maintenance proposals for the project's CLAUDE.md, AGENTS.md, .claude/skills (with
                 references), .claude/rules and .claude/agents: absolute wording on working preferences, duplicated
                 lines, files too long to load cheaply, and lines that may weaken a mandatory policy. Hard invariants
                 (secrets, permissions, approvals, project isolation, read-only roles, budgets, evidence, production
                 operations) are listed as KEEP and never proposed for softening. Writes nothing; every change goes
                 through managing-skills and the setup gate.

Exit codes: 0 done; 1 refused; 2 usage error. Standard library only.
"""
import argparse
import datetime as dt
import json
import re
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import agentcore_runtime as rt  # noqa: E402  (the plugin's own module, by absolute path; -I keeps the cwd out)
from agentcore_runtime import PlaceError  # noqa: E402

DAYS_DEFAULT, DAYS_CEILING = 10, 365
SESSIONS_DEFAULT, SESSIONS_CEILING = 50, 200
MAX_TASKS = 2000
UNCLASSIFIED = "unclassified (an unstructured report from before 0.6.0)"


def norm(text):
    return " ".join(re.sub(r"[^a-z0-9]+", " ", (text or "").lower()).split())


def short(text, limit):
    text = " ".join((text or "").split())
    return text if len(text) <= limit else text[:limit - 3] + "..."


def parse_time(value):
    try:
        t = dt.datetime.fromisoformat(value)
        return t if t.tzinfo else t.astimezone()
    except (TypeError, ValueError):
        return None


def read_json(path):
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def read_tasks(path):
    out = []
    try:
        lines = Path(path).read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return out
    for raw in lines:
        try:
            obj = json.loads(raw)
        except ValueError:
            continue
        if isinstance(obj, dict) and obj.get("id"):
            out.append(obj)
    return out


# ---------- rejection analytics ----------

def sessions_in_window(start, end, limit):
    """This project's Concierge sessions (every worktree) created in [start, end], newest first, at most limit."""
    pdir = rt.identity()["project_dir"]
    found = []
    for meta_path in pdir.glob("worktrees/*/sessions/*/session.json"):
        if not (meta_path.parent / "tasks.jsonl").is_file():
            continue
        meta = read_json(meta_path)
        created = parse_time(meta.get("created"))
        if created is None or created < start or created > end:
            continue
        found.append((created, meta_path.parent, meta))
    found.sort(key=lambda x: x[0], reverse=True)
    return found[:limit], len(found)


def criterion_text(t, crit_sha, ref):
    """The text of criterion C# as it was when the verdict was given (revisions keep earlier criteria)."""
    if not (isinstance(ref, str) and ref.startswith("C") and ref[1:].isdigit()):
        return None
    n = int(ref[1:])
    for acc, sha in [(t.get("acceptance"), t.get("criteria_sha256"))] + \
            [(r.get("acceptance"), r.get("criteria_sha256")) for r in t.get("revisions") or []]:
        if sha == crit_sha and isinstance(acc, list) and 1 <= n <= len(acc):
            return acc[n - 1]
    acc = t.get("acceptance") or []
    return acc[n - 1] if crit_sha is None and 1 <= n <= len(acc) else None


def analyse(sessions):
    m = {"sessions": len(sessions), "tasks": 0, "by_status": Counter(), "verdicts": 0, "approved": 0, "rejected": 0,
         "categories": Counter(), "failing_criteria": Counter(), "evidence_gaps": Counter(), "requests": 0,
         "defects": Counter(), "defect_label": {}, "process": Counter(), "arbitration": Counter(),
         "invalid_items": 0, "rejudge_approved": 0, "loop_stopped": 0, "loop_refusals": 0, "observer_stop": 0,
         "first_pass": [0, 0], "done_attempts": [], "durations": [], "reported_ms": [], "reported_tokens": [],
         "revisions": 0, "superseded": 0, "stale": 0}
    for _, folder, meta in sessions:
        b = read_json(folder / "budget.json")
        tasks = read_tasks(folder / "tasks.jsonl")[:MAX_TASKS]
        created = parse_time(meta.get("created"))
        ends = [parse_time((b.get("closed") or {}).get("at"))] if b.get("closed") else \
            [parse_time(t.get("updated")) for t in tasks]
        ends = [e for e in ends if e is not None]
        if created and ends:
            m["durations"].append((int((max(ends) - created).total_seconds()),
                                   (b.get("limits") or {}).get("target_seconds"), bool(b.get("closed"))))
        for t in tasks:
            m["tasks"] += 1
            m["by_status"][t.get("status", "?")] += 1
            m["revisions"] += len(t.get("revisions") or [])
            m["superseded"] += len(t.get("superseded") or [])
            verdicts = t.get("judge") or []
            if verdicts:
                m["first_pass"][1] += 1
                if verdicts[0].get("verdict") == "APPROVED":
                    m["first_pass"][0] += 1
            if t.get("status") == "done":
                m["done_attempts"].append(t.get("attempts", 0) - len(t.get("superseded") or []))
            if t.get("loop_stops"):
                m["loop_refusals"] += len(t["loop_stops"])
                if t.get("status") == "stopped":
                    m["loop_stopped"] += 1
            if any(r.get("mode") == "loop" and r.get("verdict") == "STOP" for r in t.get("observer") or []):
                m["observer_stop"] += 1
            for inv in t.get("invocations") or []:
                if isinstance(inv.get("duration_ms"), int):
                    m["reported_ms"].append(inv["duration_ms"])
                if isinstance(inv.get("tokens"), int):
                    m["reported_tokens"].append(inv["tokens"])
                if inv.get("stale"):
                    m["stale"] += 1
            for j in verdicts:
                m["verdicts"] += 1
                m["requests"] += len(j.get("requests") or [])
                for ref, result in (j.get("criteria") or {}).items():
                    if result in ("NOT CHECKED", "BLOCKED"):
                        text = criterion_text(t, j.get("criteria_sha256"), ref)
                        if text:
                            m["evidence_gaps"][short(text, 120)] += 1
                if j.get("verdict") == "APPROVED":
                    m["approved"] += 1
                    if j.get("rejudge"):
                        m["rejudge_approved"] += 1
                    continue
                m["rejected"] += 1
                for ref in j.get("failing") or []:
                    text = criterion_text(t, j.get("criteria_sha256"), ref)
                    if text:
                        m["failing_criteria"][short(text, 120)] += 1
                blocking = [f for f in j.get("findings") or [] if f.get("blocking")]
                for f in blocking:
                    m["categories"][f.get("category", "?")] += 1
                    if f.get("fid"):
                        m["defects"][f["fid"]] += 1
                        m["defect_label"][f["fid"]] = "%s in %s" % (f.get("category"),
                                                                    short(re.sub(r"[:#]L?\d+.*$", "",
                                                                                 f.get("source") or "-"), 80))
                    if f.get("category") == "process-violation" or str(f.get("ref", "")).startswith("P-"):
                        m["process"][short(f.get("ref") or "-", 40)] += 1
                if not j.get("findings") and (j.get("blocking") or j.get("failing")):
                    m["categories"][UNCLASSIFIED] += 1
            for a in t.get("arbitrations") or []:
                m["arbitration"][a.get("outcome", "?")] += 1
                m["invalid_items"] += sum(1 for v in (a.get("items") or {}).values()
                                          if v.get("assessment") in ("invalid", "optional"))
    return m


def report(m, window, total_found, limit):
    fp_done, fp_all = m["first_pass"]
    durations = m["durations"]
    over = [d for d, target, _ in durations if target and d > target]
    measured = {
        "sessions_analysed": m["sessions"], "sessions_in_window": total_found, "session_limit": limit,
        "tasks": m["tasks"], "tasks_by_status": dict(m["by_status"]),
        "judge_verdicts": m["verdicts"], "approved": m["approved"], "rejected": m["rejected"],
        "first_pass_approval_rate": round(fp_done / fp_all, 2) if fp_all else None,
        "first_pass_basis": "%d of %d tasks with a verdict were approved at their first review" % (fp_done, fp_all),
        "average_attempts_per_completed_task": round(sum(m["done_attempts"]) / len(m["done_attempts"]), 2)
        if m["done_attempts"] else None,
        "rejection_categories": dict(m["categories"].most_common(8)),
        "repeated_failing_criteria": {k: v for k, v in m["failing_criteria"].most_common(8) if v >= 2},
        "evidence_gaps": {k: v for k, v in m["evidence_gaps"].most_common(8)},
        "evidence_requests": m["requests"],
        "repeated_defects": {"%s (%s)" % (k, m["defect_label"].get(k)): v
                             for k, v in m["defects"].most_common(8) if v >= 2},
        "process_violations": dict(m["process"].most_common(8)),
        "unnecessary_review_cycles": {
            "blocking_items_arbitrated_invalid_or_optional": m["invalid_items"],
            "fresh_reviews_after_arbitration_that_approved": m["rejudge_approved"],
        },
        "arbitration_outcomes": dict(m["arbitration"]),
        "anti_loop": {"tasks_stopped_after_a_loop_refusal": m["loop_stopped"],
                      "retries_refused_by_loop_rules": m["loop_refusals"],
                      "observer_loop_stops": m["observer_stop"]},
        "requirement_revisions": m["revisions"], "attempts_superseded_by_revisions": m["superseded"],
        "stale_results_ignored": m["stale"],
        "session_duration_seconds": {
            "sessions": len(durations),
            "median": sorted(d for d, _, _ in durations)[len(durations) // 2] if durations else None,
            "over_advisory_target": len(over),
            "basis": "from ledger timestamps: closing time, or the last task update of an open session",
        },
    }
    reported = {
        "agent_duration_ms_total": sum(m["reported_ms"]) if m["reported_ms"] else None,
        "tokens_total": sum(m["reported_tokens"]) if m["reported_tokens"] else None,
        "basis": "copied by the Concierge from each agent's usage report; the ledger cannot measure them",
    }
    not_available = ["time spent by the user", "cost", "tokens of the Concierge itself"]
    if not m["reported_ms"]:
        not_available.append("agent durations (no usage report recorded one)")
    return {"window": window, "measured": measured, "reported": reported, "not_available": not_available,
            "estimates": {}}


def candidates_from(m):
    """At most three general, deduplicable learning candidates; texts carry no counts or dates."""
    out = []
    for text, n in m["failing_criteria"].most_common(3):
        if n >= 2:
            out.append(("review-finding", "A recurring rejection in this project: the acceptance criterion '%s' failed "
                        "in several reviews; plan its check and evidence before dispatch" % short(text, 140),
                        "reviews of this criterion"))
            break
    for fid, n in m["defects"].most_common(3):
        if n >= 2:
            out.append(("bug", "The same defect was found by independent reviews more than once: %s; look for its "
                        "root cause before the next change there" % m["defect_label"].get(fid, fid),
                        m["defect_label"].get(fid, "")))
            break
    for text, n in m["evidence_gaps"].most_common(3):
        if n >= 2:
            out.append(("verification", "Reviews often lacked evidence for: '%s'; register a read-only check for it "
                        "when planning" % short(text, 140), "evidence for this criterion"))
            break
    return out[:3]


def cmd_analytics(a):
    end = dt.datetime.now().astimezone()
    if a.since:
        start = parse_time(a.since + "T00:00:00")
        if start is None:
            raise ValueError("--since takes YYYY-MM-DD")
        if a.until:
            until = parse_time(a.until + "T23:59:59")
            if until is None:
                raise ValueError("--until takes YYYY-MM-DD")
            end = until
    else:
        days = max(1, min(a.days or DAYS_DEFAULT, DAYS_CEILING))
        start = end - dt.timedelta(days=days)
    limit = max(1, min(a.limit or SESSIONS_DEFAULT, SESSIONS_CEILING))
    sessions, total = sessions_in_window(start, end, limit)
    m = analyse(sessions)
    window = {"from": start.isoformat(timespec="seconds"), "to": end.isoformat(timespec="seconds")}
    rep = report(m, window, total, limit)
    recorded = []
    if a.record:
        for kind, text, scope in candidates_from(m):
            try:
                cid, new = rt.learn_add(kind, text, source="analytics", scope=scope,
                                        usefulness="prevents a recurring review failure")
            except ValueError as e:
                recorded.append({"kind": kind, "refused": str(e)})
                continue
            recorded.append({"id": cid, "kind": kind, "recorded": new})
        rep["candidates_recorded"] = recorded
    else:
        rep["candidates_proposed"] = [{"kind": k, "text": t} for k, t, _ in candidates_from(m)]
    if a.json:
        print(json.dumps(rep, ensure_ascii=False, indent=2))
        return 0
    me = rep["measured"]
    print("Rejection analytics for this project, %s to %s (%d of %d sessions in the window; limit %d)"
          % (window["from"][:10], window["to"][:10], me["sessions_analysed"], total, limit))
    print("Measured from the ledgers:")
    print("  tasks %d %s; verdicts %d (approved %d, rejected %d)" % (me["tasks"], me["tasks_by_status"],
                                                                    me["judge_verdicts"], me["approved"], me["rejected"]))
    print("  first-pass approval: %s (%s)" % (me["first_pass_approval_rate"], me["first_pass_basis"]))
    print("  average attempts per completed task: %s" % me["average_attempts_per_completed_task"])
    for label, key in (("rejection categories", "rejection_categories"),
                       ("repeated failing criteria", "repeated_failing_criteria"),
                       ("evidence gaps (NOT CHECKED or BLOCKED)", "evidence_gaps"),
                       ("repeated defects (stable finding ids)", "repeated_defects"),
                       ("process violations", "process_violations"),
                       ("arbitration outcomes", "arbitration_outcomes")):
        print("  %s: %s" % (label, me[key] or "none"))
    print("  unnecessary review cycles: %s" % me["unnecessary_review_cycles"])
    print("  anti-loop: %s" % me["anti_loop"])
    print("  requirement revisions %d; attempts superseded %d; stale results ignored %d"
          % (me["requirement_revisions"], me["attempts_superseded_by_revisions"], me["stale_results_ignored"]))
    print("  session duration: %s" % me["session_duration_seconds"])
    print("Reported by agents (not measured): %s" % rep["reported"])
    print("Not available: %s" % ", ".join(rep["not_available"]))
    if a.record:
        print("Learning candidates: %s" % (recorded or "none met the threshold (seen in two or more reviews)"))
    else:
        print("Possible learning candidates (add --record to keep them, unverified): %s"
              % (rep["candidates_proposed"] or "none met the threshold (seen in two or more reviews)"))
    return 0


# ---------- instruction distillation ----------

ABSOLUTE = re.compile(r"\b(NEVER|ALWAYS|MUST(?: NOT)?|ONLY|DO NOT)\b|(?i:\b(?:never|always|must not)\b)")
# vocabulary of the mandatory boundaries: these stay absolute and technically enforced where they are
INVARIANT = re.compile(
    r"(?i)(\b(?:secret|credential|password|passphrase|token|api[ _-]?key|private key|permission|approv|push|publish|"
    r"deploy|production|prod|force|delet|drop|destroy|forg|isolat|outbound|inbound|vetting|gate|personal|private|"
    r"pii|install|migrat|rollback|exfiltrat|budget|evidence|hook|sandbox|read-only|customer data)\w*"
    r"|outside (?:the|this) project|other projects?|the user's go|go/no-go|\.claude/|claude\.md)")
LONG = {"instruction": 200, "skill": 500, "agent": 300, "rule": 150, "reference": 600}


def distill_scan(max_items):
    import agentcore_knowledge as kn  # the knowledge engine's discovery and read policy, unchanged
    pl = kn.places()
    acc = kn.access_for(pl)
    files, truncated = kn.discover(pl["root"], acc)
    items, keep, seen = [], [], {}
    for kind, rel, real in files:
        if kind in ("decision", "doc"):
            continue  # history and documentation, not working instructions
        try:
            text = kn.read_file(real)[1]
        except OSError:
            continue
        lines = list(kn.body_lines(text))
        total = len(text.splitlines())
        if total > LONG.get(kind, 400):
            items.append({"kind": "long-file", "where": rel, "line": None,
                          "text": "%d lines (%s guidance: about %d)" % (total, kind, LONG.get(kind, 400)),
                          "proposal": "move detailed procedures into a reference the file links to; keep the "
                                      "principles and the reason they exist"})
        for n, line in lines:
            low = " ".join(re.sub(r"[`*_>#\-]+", " ", line.lower()).split())
            if len(low) >= 50:
                seen.setdefault(low, []).append("%s:%d" % (rel, n))
            if kn.POLICY.search(line) and not kn.NEGATION.search(line):
                items.append({"kind": "policy-weakening", "where": "%s:%d" % (rel, n), "line": n,
                              "text": short(line, 140),
                              "proposal": "may weaken a mandatory AgentCore policy: the policy prevails; reword so it "
                                          "keeps the review, the gate or the user's go (never relax the policy)"})
                continue
            if not ABSOLUTE.search(line):
                continue
            if INVARIANT.search(line):
                keep.append({"where": "%s:%d" % (rel, n), "text": short(line, 120)})
                continue
            items.append({"kind": "absolute-preference", "where": "%s:%d" % (rel, n), "line": n,
                          "text": short(line, 140),
                          "proposal": "if this is a working preference, say the condition and the reason instead of "
                                      "an absolute; keep it strict if the reason is a hard boundary"})
    for low, where in sorted(seen.items(), key=lambda x: x[1]):
        if len({w.rsplit(":", 1)[0] for w in where}) > 1:
            items.append({"kind": "duplicate", "where": ", ".join(where[:4]), "line": None, "text": short(low, 140),
                          "proposal": "keep it in the one file that needs it and point to it from the others"})
    order = {"policy-weakening": 0, "duplicate": 1, "long-file": 2, "absolute-preference": 3}
    items.sort(key=lambda x: (order[x["kind"]], x["where"]))
    return {"files": len(files), "truncated": truncated, "proposals": items[:max_items],
            "more": max(0, len(items) - max_items), "keep": keep[:max_items], "keep_total": len(keep)}


QUESTIONS = ("why does the original instruction exist", "is that purpose still relevant",
             "what evidence supports the change (analytics, a repeated rejection, a user correction)",
             "is it a security constraint or a working preference",
             "how does the replacement preserve the intended outcome")


def cmd_distill(a):
    res = distill_scan(max(1, min(a.max or 15, 40)))
    res["answer_for_each"] = list(QUESTIONS)
    if a.json:
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0
    print("Instruction maintenance proposals (%d instruction file(s)%s; nothing was changed):"
          % (res["files"], ", truncated" if res["truncated"] else ""))
    for it in res["proposals"]:
        print("- [%s] %s: %s\n    -> %s" % (it["kind"], it["where"], it["text"], it["proposal"]))
    if res["more"]:
        print("- ... %d more (raise --max, at most 40, or work through these first)" % res["more"])
    if not res["proposals"]:
        print("- none")
    print("KEEP (hard invariants; never softened by maintenance): %d line(s)%s"
          % (res["keep_total"], "" if not res["keep"] else ", e.g. " + "; ".join(
              "%s" % k["where"] for k in res["keep"][:5])))
    print("For each proposal answer: " + "; ".join(QUESTIONS) + ". Changes go through managing-skills (steps 1-6) "
          "and, in the Concierge pipeline, a setup task.")
    return 0


def main(argv=None):
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8")
        except (AttributeError, ValueError):
            pass
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest="cmd", required=True)
    an = sp.add_parser("analytics")
    an.add_argument("--days", type=int)
    an.add_argument("--since")
    an.add_argument("--until")
    an.add_argument("--limit", type=int)
    an.add_argument("--json", action="store_true")
    an.add_argument("--record", action="store_true", help="keep at most three unverified learning candidates")
    di = sp.add_parser("distill")
    di.add_argument("--max", type=int)
    di.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    try:
        return cmd_analytics(a) if a.cmd == "analytics" else cmd_distill(a)
    except (ValueError, PlaceError) as e:
        print(str(e), file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
