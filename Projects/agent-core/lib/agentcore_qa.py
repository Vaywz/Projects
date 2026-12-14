#!/usr/bin/env python3
"""Deterministic QA checks for AgentCore (1.0.0-rc.3). Standard library only: no network, no agent, writes nothing.

  python3 -I -B <plugin>/lib/agentcore_qa.py isolation check FILE [--max-age-hours N] [--json]
      An isolation record (JSON, written by the Builder of an isolation task) against the rules of
      specialized-workflows references/qa/runtime-qa.md: VERIFIED (exit 0), PARTIAL or UNVERIFIED (exit 1), with
      every reason. It checks the record's structure and consistency; it cannot observe the environment itself.
  python3 -I -B <plugin>/lib/agentcore_qa.py matrix check FILE [--previous FILE] [--sample N] [--evidence-root DIR]
                                                          [--json]
      A coverage matrix (CSV with a header row, or JSONL): unique scenario ids, known statuses, evidence that fits
      each status, unreviewed results, duplicate findings, invalid evidence paths and the difference from an earlier
      matrix; prints the status counts and a deterministic review sample. CONSISTENT (exit 0) or INCONSISTENT (1).
  python3 -I -B <plugin>/lib/agentcore_qa.py env-check "COMMAND"
      Whether a command is one of the pre-authorized, non-destructive environment checks a task may name at planning
      (`add-task --env-check`): ALLOWED (exit 0) or REFUSED (exit 1) with the reason.

Statuses of a matrix row (references/qa/runtime-qa.md, "Result semantics"):
  PASS_RUNTIME, FAIL_RUNTIME        executed at runtime, with runtime evidence
  SOURCE_VERIFIED, SOURCE_FINDING   read in the source, never executed: not a functional test
  RUNTIME_UNREVIEWED                executed, evidence present, not reviewed by the Judge
  PARTIAL, INCONCLUSIVE             some evidence, no conclusion (notes say why)
  BLOCKED, NOT_RUN, NOT_APPLICABLE  not executed (notes give the reason)
"""
import argparse
import csv
import datetime as dt
import hashlib
import io
import json
import os
import re
import subprocess
import sys
from pathlib import Path

# ---------- coverage matrix ----------

STATUSES = ("PASS_RUNTIME", "FAIL_RUNTIME", "SOURCE_VERIFIED", "SOURCE_FINDING", "RUNTIME_UNREVIEWED", "PARTIAL",
            "INCONCLUSIVE", "BLOCKED", "NOT_RUN", "NOT_APPLICABLE")
RUNTIME = {"PASS_RUNTIME", "FAIL_RUNTIME", "RUNTIME_UNREVIEWED"}
SOURCE = {"SOURCE_VERIFIED", "SOURCE_FINDING"}
NEEDS_NOTES = {"PARTIAL", "INCONCLUSIVE", "BLOCKED", "NOT_APPLICABLE"}
NOT_EXECUTED = {"BLOCKED", "NOT_RUN", "NOT_APPLICABLE"}
FINDINGS = {"FAIL_RUNTIME", "SOURCE_FINDING"}
EVIDENCE_TYPES = ("runtime", "source", "static", "none", "")
REVIEWED = ("judge", "sample", "no", "")
SEVERITIES = ("critical", "high", "medium", "low", "none", "")
COLUMNS = ("id", "status", "evidence", "evidence_type", "reviewed", "severity", "notes")
DIRECT = FINDINGS | {"PARTIAL", "INCONCLUSIVE", "BLOCKED"}  # always reviewed directly, never only sampled


def load_rows(path):
    """Rows of a CSV (header row) or JSONL matrix as dicts with the known columns (missing ones empty)."""
    text = Path(path).read_text(encoding="utf-8-sig", errors="replace")
    rows = []
    if str(path).lower().endswith((".jsonl", ".ndjson")):
        for n, raw in enumerate(text.splitlines(), 1):
            if raw.strip():
                try:
                    obj = json.loads(raw)
                except ValueError as e:
                    raise ValueError("line %d: invalid JSON (%s)" % (n, e))
                if not isinstance(obj, dict):
                    raise ValueError("line %d: expected an object" % n)
                rows.append((n, obj))
    else:
        reader = csv.DictReader(io.StringIO(text))
        if not reader.fieldnames or "id" not in [f.strip().lower() for f in reader.fieldnames]:
            raise ValueError("the CSV needs a header row with at least: id, status, evidence")
        for n, obj in enumerate(reader, 2):
            rows.append((n, {(k or "").strip().lower(): v for k, v in obj.items()}))
    clean = []
    for n, obj in rows:
        r = {c: str(obj.get(c) if obj.get(c) is not None else "").strip() for c in COLUMNS}
        r["status"], r["evidence_type"] = r["status"].upper(), r["evidence_type"].lower()
        r["reviewed"], r["severity"] = r["reviewed"].lower(), r["severity"].lower()
        clean.append((n, r))
    return clean


def norm(text):
    return re.sub(r"\s+", " ", re.sub(r"[^\w\s]", " ", (text or "").lower())).strip()


def looks_like_path(ref):
    return bool(ref) and ("/" in ref or "\\" in ref or re.search(r"\.[A-Za-z0-9]{1,5}$", ref)) and "://" not in ref


def evidence_problem(ref, root):
    """Why an evidence path is invalid, or None. Paths are relative to the evidence root and stay inside it."""
    if root is None or not looks_like_path(ref):
        return None
    ref = ref.split("#", 1)[0].split("::", 1)[0]
    p = Path(ref)
    if p.is_absolute() or re.match(r"^[A-Za-z]:", ref) or ".." in ref.replace("\\", "/").split("/"):
        return "evidence %s must be a path relative to the evidence root, inside it" % ref
    if not (Path(root) / p).exists():
        return "evidence %s does not exist under the evidence root" % ref
    return None


def sample_ids(rows, n):
    """A deterministic sample of rows that are only sampled (passes and source verifications): ordered by the sha256
    of their id, so the same matrix always gives the same sample and nobody chooses it."""
    pool = sorted((r for _, r in rows if r["status"] not in DIRECT and r["status"] not in NOT_EXECUTED
                   and r["severity"] not in ("critical", "high")),
                  key=lambda r: hashlib.sha256(r["id"].encode("utf-8")).hexdigest())
    return [r["id"] for r in pool[:max(0, n)]]


def check_matrix(path, previous=None, sample=10, evidence_root=None):
    problems, warnings = [], []
    rows = load_rows(path)
    seen = {}
    counts = {s: 0 for s in STATUSES}
    for n, r in rows:
        where = "row %d (%s)" % (n, r["id"] or "no id")
        if not r["id"]:
            problems.append("%s: no scenario id" % where)
            continue
        if r["id"] in seen:
            problems.append("%s: duplicate scenario id (first at row %d)" % (where, seen[r["id"]]))
        seen.setdefault(r["id"], n)
        st = r["status"]
        if st not in STATUSES:
            problems.append("%s: status %r is not one of %s" % (where, st, ", ".join(STATUSES)))
            continue
        counts[st] += 1
        et, ev = r["evidence_type"], r["evidence"]
        if et not in EVIDENCE_TYPES:
            problems.append("%s: evidence_type %r is not runtime, source, static or none" % (where, et))
        if r["reviewed"] not in REVIEWED:
            problems.append("%s: reviewed %r is not judge, sample or no" % (where, r["reviewed"]))
        if r["severity"] not in SEVERITIES:
            problems.append("%s: severity %r is not critical, high, medium, low or none" % (where, r["severity"]))
        if st in RUNTIME:
            if not ev:
                problems.append("%s: %s needs a reference to its runtime evidence" % (where, st))
            if et != "runtime":
                problems.append("%s: %s needs evidence_type runtime, not %r (a source review is not an executed test)"
                                % (where, st, et or "empty"))
        if st in SOURCE:
            if not ev:
                problems.append("%s: %s needs a reference to the source it read" % (where, st))
            if et == "runtime":
                problems.append("%s: %s with runtime evidence: record the runtime result instead" % (where, st))
        if st == "RUNTIME_UNREVIEWED" and r["reviewed"] in ("judge", "sample"):
            problems.append("%s: RUNTIME_UNREVIEWED cannot be marked reviewed (%s)" % (where, r["reviewed"]))
        if st in NEEDS_NOTES and not r["notes"]:
            problems.append("%s: %s needs notes with the reason" % (where, st))
        if st in NOT_EXECUTED and et == "runtime":
            problems.append("%s: %s with runtime evidence: an executed check is not %s" % (where, st, st))
        p = evidence_problem(ev, evidence_root)
        if p:
            problems.append("%s: %s" % (where, p))
    found = {}
    for n, r in rows:
        if r["status"] in FINDINGS and r["id"]:
            key = norm(r["notes"]) + "|" + norm(r["evidence"])
            if key.strip("|") and key in found:
                warnings.append("row %d (%s): the same finding as %s (notes and evidence); count it once"
                                % (n, r["id"], found[key]))
            found.setdefault(key, r["id"])
    unreviewed = [r["id"] for _, r in rows if r["status"] in RUNTIME and r["reviewed"] in ("", "no")]
    diff = None
    if previous:
        before = {r["id"]: r for _, r in load_rows(previous) if r["id"]}
        now_ = {r["id"]: r for _, r in rows if r["id"]}
        removed = sorted(set(before) - set(now_))
        if removed:
            problems.append("scenarios of the earlier matrix are missing: %s" % ", ".join(removed[:50]))
        changed = sorted(i for i in set(before) & set(now_) if before[i]["status"] != now_[i]["status"])
        regressions = sorted(i for i in changed if before[i]["status"] == "PASS_RUNTIME"
                             and now_[i]["status"] == "FAIL_RUNTIME")
        diff = {"added": sorted(set(now_) - set(before)), "removed": removed,
                "status_changed": {i: "%s -> %s" % (before[i]["status"], now_[i]["status"]) for i in changed},
                "regressions": regressions}
    direct = [r["id"] for _, r in rows if r["status"] in DIRECT or r["severity"] in ("critical", "high")]
    sampled = sample_ids(rows, sample)
    executed = sum(counts[s] for s in RUNTIME)
    security = [r["id"] for _, r in rows if r["status"] == "SOURCE_FINDING" and r["severity"] in ("critical", "high")]
    return {
        "verdict": "INCONSISTENT" if problems else "CONSISTENT",
        "rows": len(rows), "counts": counts,
        "executed_at_runtime": executed, "source_only": sum(counts[s] for s in SOURCE),
        "not_executed": sum(counts[s] for s in NOT_EXECUTED),
        "runtime_unreviewed": unreviewed,
        "review": {"direct": direct, "sample": sampled,
                   "not_reviewed": len(rows) - len(set(direct) | set(sampled)),
                   "note": "review FAIL, SOURCE_FINDING, PARTIAL, INCONCLUSIVE, BLOCKED and critical or high rows "
                           "directly and the sample; report the rest as not individually reviewed"},
        "source_based_concerns": security,
        "problems": problems, "warnings": warnings, "diff": diff,
    }


# ---------- isolation record ----------

OS_LEVEL = {"container-network-none", "container-egress-firewall", "os-firewall", "claude-sandbox",
            "network-namespace", "vm-no-network"}
NOT_ISOLATION = {"proxy-only", "app-config", "dummy-credentials", "disabled-mail", "dns-sinkhole", "none", ""}
PATHS = ("app-http", "queue", "browser", "http-client", "webhook", "mail", "subprocess")
STORAGE = ("uploads", "logs", "cache", "views", "sessions", "tmp")
BLOCKED_OBSERVED = {"blocked", "refused", "timeout"}


def inside(child, parent):
    c = str(child).replace("\\", "/").rstrip("/").lower()
    p = str(parent).replace("\\", "/").rstrip("/").lower()
    return bool(p) and (c == p or c.startswith(p + "/"))


def check_isolation(record, max_age_hours=24, now=None):
    """(verdict, problems, facts) for an isolation record: VERIFIED only for an OS- or container-level outbound
    restriction, every network path probed against a controlled endpoint that was otherwise reachable (or named not
    applicable with a reason), nothing reachable, a separate synthetic database, writable storage outside the original
    project and a recent verification time."""
    problems, gaps = [], []
    if not isinstance(record, dict):
        return "UNVERIFIED", ["the record is not a JSON object"], {}
    env = record.get("environment") or {}
    net = record.get("network") or {}
    data = record.get("data") or {}
    storage = record.get("storage") or {}
    mech = str(net.get("mechanism") or "").strip().lower()
    original = str(env.get("original_project") or "").strip()
    if not str(env.get("id") or "").strip():
        problems.append("environment.id is missing: name the disposable environment the tests run in")
    if not original:
        gaps.append("environment.original_project is missing: writes cannot be checked against it")
    if mech not in OS_LEVEL:
        problems.append("network.mechanism %r is not an OS- or container-level outbound restriction (%s); proxy "
                        "variables, dummy credentials, disabled mail, DNS failures and application settings are "
                        "additional layers, never network isolation" % (mech or "missing", ", ".join(sorted(OS_LEVEL))))
    probes = record.get("probes") or []
    na = record.get("not_applicable") or {}
    if not isinstance(na, dict):
        na, problems = {}, problems + ["not_applicable is an object: {path: reason}"]
    covered = {}
    for i, pr in enumerate(probes if isinstance(probes, list) else [], 1):
        if not isinstance(pr, dict):
            problems.append("probe %d is not an object" % i)
            continue
        path_ = str(pr.get("path") or "").strip().lower()
        obs = str(pr.get("observed") or "").strip().lower()
        where = "probe %d (%s)" % (i, path_ or "no path")
        if path_ not in PATHS:
            problems.append("%s: path is one of %s" % (where, ", ".join(PATHS)))
            continue
        if str(pr.get("target_kind") or "").lower() != "controlled":
            problems.append("%s: target_kind must be controlled (a local test endpoint); real external services are "
                            "never probed" % where)
            continue
        if str(pr.get("control") or "").lower() != "reachable":
            problems.append("%s: no positive control: the same endpoint must be shown reachable from outside the "
                            "isolated environment, or a failure proves nothing" % where)
            continue
        if obs in ("dns-failure", "unresolved", "nxdomain"):
            problems.append("%s: a name that does not resolve proves no network boundary" % where)
            continue
        if obs == "reachable" or obs == "connected":
            problems.append("%s: the endpoint was REACHABLE from inside the environment: not isolated" % where)
            covered[path_] = "reachable"
            continue
        if obs not in BLOCKED_OBSERVED:
            problems.append("%s: observed %r is not blocked, refused, timeout or reachable" % (where, obs))
            continue
        if not str(pr.get("evidence") or "").strip():
            problems.append("%s: no evidence reference for the probe's output" % where)
            continue
        covered.setdefault(path_, "blocked")
    for path_ in PATHS:
        if path_ in covered:
            continue
        reason = str(na.get(path_) or "").strip()
        if reason:
            continue
        gaps.append("network path %s is neither probed nor named not applicable with a reason" % path_)
    for u in record.get("uncovered") or []:
        gaps.append("uncovered path recorded: %s" % u)
    db, orig_db = str(data.get("database") or "").strip(), str(data.get("original_database") or "").strip()
    if not db:
        problems.append("data.database is missing: the test database must be named")
    elif orig_db and db.lower() == orig_db.lower():
        problems.append("data.database is the original database: tests never run against it")
    if not orig_db:
        gaps.append("data.original_database is missing: its identity is not compared")
    if data.get("synthetic") is not True:
        problems.append("data.synthetic must be true: only synthetic data and users, never copied real records")
    if data.get("seeders_checked") is not True:
        gaps.append("data.seeders_checked is not true: migrations and seeders may create real accounts")
    if data.get("real_accounts_found") is not False:
        problems.append("data.real_accounts_found must be false")
    for k in STORAGE:
        v = str(storage.get(k) or "").strip()
        if not v:
            gaps.append("storage.%s is missing: every writable path of the application is named" % k)
        elif original and inside(v, original):
            problems.append("storage.%s (%s) is inside the original project: writes must stay in the disposable "
                            "environment" % (k, v))
    for link in record.get("links") or []:
        if isinstance(link, dict) and link.get("writable") and original and inside(link.get("target", ""), original):
            problems.append("a writable link or junction reaches the original project: %s" % link.get("path"))
    at = record.get("verified_at")
    try:
        when = dt.datetime.fromisoformat(str(at))
        if when.tzinfo is None:
            when = when.astimezone()
        age = ((now or dt.datetime.now().astimezone()) - when).total_seconds() / 3600
        if age > max_age_hours:
            problems.append("verified %.1f hours ago (more than %d): verify again before live tests"
                            % (age, max_age_hours))
        if age < -0.1:
            problems.append("verified_at lies in the future")
    except (TypeError, ValueError):
        problems.append("verified_at is not an ISO time")
    facts = {"mechanism": mech, "environment": env.get("id"), "verified_at": at,
             "covered": covered, "not_applicable": sorted(na)}
    if problems:
        return "UNVERIFIED", problems + gaps, facts
    if gaps:
        return "PARTIAL", gaps, facts
    return "VERIFIED", [], facts


# ---------- pre-authorized environment checks ----------

NAME = r"[A-Za-z0-9][A-Za-z0-9._+-]*"
TOOL = r"(?:%s|vendor/bin/%s|\./vendor/bin/%s|node_modules/\.bin/%s)" % (NAME, NAME, NAME, NAME)
ENV_CHECKS = [
    ("version", re.compile(r"^%s(?:\.exe)? (?:--version|-v|-V|version)$" % TOOL)),
    ("version", re.compile(r"^(?:php|node|python3?|composer|npm|pnpm|yarn) %s (?:--version|-V)$" % NAME)),
    ("version", re.compile(r"^npx --no-install %s (?:--version|-V)$" % NAME)),
    ("modules", re.compile(r"^php -m$")),
    ("existence", re.compile(r"^(?:where|which|command -v|Get-Command) %s(?:\.exe)?$" % NAME)),
    ("browsers", re.compile(r"^npx --no-install playwright install --dry-run(?: (?:chromium|firefox|webkit))?$")),
    ("port", re.compile(r"^Get-NetTCPConnection -LocalPort \d{1,5} -State Listen$")),
    ("port", re.compile(r"^lsof -nP -iTCP:\d{1,5} -sTCP:LISTEN$")),
    ("port", re.compile(r"^netstat -ano -p tcp$")),
    ("process", re.compile(r"^Get-Process -Id \d{1,10}$")),
    ("process", re.compile(r"^ps -o pid=,lstart=,comm= -p \d{1,10}$")),
]
SECRETISH = re.compile(r"(?i)(\.env|secret|token|passw|credential|\.ssh|\.aws|\.config/gcloud|id_rsa|keychain|"
                       r"printenv|\benv\b|\bset\b|php -i|phpinfo)")


def classify_env_check(command):
    """('ALLOWED', class) or ('REFUSED', reason) for one environment-check command named at planning."""
    c = " ".join((command or "").split())
    if not c:
        return "REFUSED", "empty command"
    if re.search(r"[;&|<>`$(){}\[\]*?!]|\.\.", c):
        return "REFUSED", "one plain command: no pipes, redirects, chaining, substitution, globs or parent paths"
    if SECRETISH.search(c):
        return "REFUSED", "it could read secrets or the whole environment (credential folders, .env, env, php -i)"
    for kind, rx in ENV_CHECKS:
        if rx.match(c):
            return "ALLOWED", kind
    return "REFUSED", ("not a pre-authorized environment check (versions, an executable's existence, project-local "
                       "tool versions, installed browsers with --dry-run, a port's listener, a process by id)")


# ---------- process identity (used by the ledger's `owns` check; never stops anything) ----------

def process_identity(pid):
    """{'pid', 'start', 'command_sha256'} for a running process, or None when it is not running or this platform
    gives no reliable start time. The command line is hashed, never stored. Read-only."""
    try:
        pid = int(pid)
    except (TypeError, ValueError):
        return None
    if pid <= 0:
        return None
    start = cmd = None
    try:
        if sys.platform.startswith("linux"):
            stat = Path("/proc/%d/stat" % pid).read_text()
            start = stat.rsplit(")", 1)[1].split()[19]  # field 22: start time in clock ticks since boot
            cmd = Path("/proc/%d/cmdline" % pid).read_bytes().replace(b"\0", b" ").decode("utf-8", "replace")
        elif os.name == "nt":
            q = ("$p = Get-CimInstance Win32_Process -Filter 'ProcessId=%d'; if ($p) "
                 "{ $p.CreationDate.ToUniversalTime().ToString('o'); $p.CommandLine }" % pid)
            r = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", q], capture_output=True,
                               timeout=30)
            lines = r.stdout.decode("utf-8", "replace").splitlines()
            if r.returncode != 0 or not lines or not lines[0].strip():
                return None
            start, cmd = lines[0].strip(), "\n".join(lines[1:]).strip()
        else:
            r = subprocess.run(["ps", "-o", "lstart=", "-p", str(pid)], capture_output=True, timeout=30)
            start = r.stdout.decode("utf-8", "replace").strip()
            r2 = subprocess.run(["ps", "-o", "command=", "-p", str(pid)], capture_output=True, timeout=30)
            cmd = r2.stdout.decode("utf-8", "replace").strip()
            if not start:
                return None
    except (OSError, IndexError, ValueError, subprocess.SubprocessError):
        return None
    if not start:
        return None
    return {"pid": pid, "start": start, "command_sha256": hashlib.sha256((cmd or "").encode("utf-8")).hexdigest()}


# ---------- command line ----------

def main():
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8")
        except (AttributeError, ValueError):
            pass
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    iso = sub.add_parser("isolation").add_subparsers(dest="sub", required=True).add_parser("check")
    iso.add_argument("file")
    iso.add_argument("--max-age-hours", type=int, default=24)
    iso.add_argument("--json", action="store_true")
    mx = sub.add_parser("matrix").add_subparsers(dest="sub", required=True).add_parser("check")
    mx.add_argument("file")
    mx.add_argument("--previous")
    mx.add_argument("--sample", type=int, default=10)
    mx.add_argument("--evidence-root")
    mx.add_argument("--json", action="store_true")
    ec = sub.add_parser("env-check")
    ec.add_argument("command")
    a = p.parse_args()
    if a.cmd == "env-check":
        verdict, why = classify_env_check(a.command)
        print("%s: %s" % (verdict, why))
        return 0 if verdict == "ALLOWED" else 1
    try:
        if a.cmd == "isolation":
            record = json.loads(Path(a.file).read_text(encoding="utf-8-sig"))
            verdict, problems, facts = check_isolation(record, a.max_age_hours)
            if a.json:
                print(json.dumps({"verdict": verdict, "problems": problems, "facts": facts}, indent=2))
            else:
                print("ISOLATION: %s (%s, environment %s)" % (verdict, facts.get("mechanism") or "no mechanism",
                                                              facts.get("environment")))
                for x in problems:
                    print("  - " + x)
            return 0 if verdict == "VERIFIED" else 1
        res = check_matrix(a.file, a.previous, a.sample, a.evidence_root)
    except (OSError, ValueError) as e:
        print("REFUSED: %s" % e, file=sys.stderr)
        return 1
    if a.json:
        print(json.dumps(res, indent=2))
    else:
        print("MATRIX: %s (%d rows; executed at runtime %d, source only %d, not executed %d, runtime unreviewed %d)"
              % (res["verdict"], res["rows"], res["executed_at_runtime"], res["source_only"], res["not_executed"],
                 len(res["runtime_unreviewed"])))
        print("counts: " + ", ".join("%s %d" % kv for kv in res["counts"].items() if kv[1]))
        print("review directly: %s" % (", ".join(res["review"]["direct"][:100]) or "none"))
        print("review sample: %s | not individually reviewed: %d" % (", ".join(res["review"]["sample"]) or "none",
                                                                     res["review"]["not_reviewed"]))
        if res["source_based_concerns"]:
            print("source-based concerns (not confirmed at runtime): %s" % ", ".join(res["source_based_concerns"]))
        if res["diff"]:
            d = res["diff"]
            print("since the earlier matrix: %d added, %d removed, %d changed, regressions: %s"
                  % (len(d["added"]), len(d["removed"]), len(d["status_changed"]), ", ".join(d["regressions"]) or
                     "none"))
        for x in res["problems"]:
            print("  - " + x)
        for x in res["warnings"]:
            print("  ~ " + x)
    return 0 if res["verdict"] == "CONSISTENT" else 1


if __name__ == "__main__":
    sys.exit(main())
