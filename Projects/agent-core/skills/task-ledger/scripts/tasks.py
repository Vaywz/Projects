#!/usr/bin/env python3
"""Task ledger for the Concierge pipeline: one session per folder, tasks and their state, attempts,
the reviewed payload and the user's go, and independent evidence for the Judge.

Facts and exact operations only. It never decides whether a task is risky, outbound or done, or what a
check result means: the Concierge, the Judge and the user decide; the ledger records and checks state,
hashes and order.

Run with an isolated interpreter, from the project:  python3 -I -B <skill dir>/scripts/tasks.py [--ledger PATH] COMMAND ...
Every task command needs --ledger PATH, before the command: each Concierge session has its own ledger, made by `new`.
Runtime state lives in the user's AgentCore runtime directory (lib/agentcore_runtime.py), isolated by project, worktree
and session, never in the working repository: no .gitignore or .git/info/exclude entry is needed. A ledger is
accepted only from the sessions of the worktree the command runs in.

Session
  new --stdin                    reads the user's original request verbatim from stdin (a quoted heredoc) into
                                 session.json and prints the new ledger's absolute path:
                                 <runtime>/projects/<project>/worktrees/<worktree>/sessions/<id>/tasks.jsonl
  new --goal TEXT                the same, with the request given as one argument
  sessions                       lists this worktree's Concierge sessions with their goal and counts by status

Tasks  (all take --ledger PATH)
  add-task ID --title T --instructions I --accept A [--accept A ...] [--file P ...] [--depends-on ID ...]
           [--check CMD ...] [--constraints C] [--gate outbound|inbound|setup] [--risky] [--agent NAME]
                                 append one task from flags (agents add tasks this way: Claude Code's
                                 shell check refuses commands with braces and quotes, i.e. inline JSON)
  add -|JSON                     append task(s) as JSON, all or nothing (for scripts)
  validate | ready | show ID | summary
  set ID STATUS [--result TEXT]  legal transitions only; `dispatched` uses an attempt and snapshots files

Gated tasks (outbound, inbound)
  stage ID --payload PATH --review FILE
                                 dispatched -> awaiting_go; records the sha256 of payload and review
  show-review ID                 prints the complete review with the payload hash; records that it was shown
  approve ID --go TEXT --sha PREFIX
                                 awaiting_go -> approved, only after show-review, with the shown payload
                                 hash prefix, unchanged payload and review, and words that are not the
                                 session goal (the original request is never the go)
  verify-go ID                   GO VERIFIED (exit 0) only for an approved task whose payload and review
                                 still match the approval; otherwise NO VALID GO (exit 1)

Observer verdicts
  record-observer ID --mode safety|loop
                                 reads the Observer's report verbatim from stdin, writes it to
                                 observer/<id>-a<attempt>-<mode>-<n>.md, records its verdict line and sha256;
                                 a risky task becomes done only with an intact SAFETY CLEAR for its attempt

Evidence for the Judge
  add-check ID --command CMD     register a check command (read-only tests, linters, git facts)
  checks ID                      the registered checks with the exact line to run each and its output file
  evidence ID                    writes evidence/<id>/evidence-<attempt>.md: go verification, Observer verdicts,
                                 files changed since dispatch, git facts, and the output of every registered check
  hash PATH                      sha256 of a file or folder (same method as quarantine.py hash)

States
  pending      -> dispatched (one of 3 attempts), cancelled
  dispatched   -> done, failed, pending, awaiting_go (only through stage)
  awaiting_go  -> approved (only through approve), pending, failed, cancelled
  approved     -> done (go still verified), failed, pending
  failed       -> pending (while attempts remain), escalated, cancelled
  escalated    -> pending (while attempts remain), cancelled
  cancelled    -> pending (while attempts remain)
  done         -> (final)
Returning to pending clears payload, review, shown and approval. Every write holds a lock on the ledger.
"""
import argparse
import datetime as dt
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path

PLUGIN_ROOT = Path(__file__).resolve().parents[3]  # <plugin>/skills/task-ledger/scripts/tasks.py
sys.path.insert(0, str(PLUGIN_ROOT / "lib"))
import agentcore_runtime as rt  # noqa: E402  (the plugin's own module, by absolute path; -I keeps the cwd out)
from agentcore_runtime import PlaceError  # noqa: E402

MAX_ATTEMPTS = 3
GATES = {"outbound", "inbound", "setup"}
GO_GATES = {"outbound", "inbound"}
STATUSES = {"pending", "dispatched", "awaiting_go", "approved", "done", "failed", "escalated", "cancelled"}
REQUIRED = {"id": str, "title": str, "instructions": str, "acceptance": list, "status": str}
OPTIONAL = {"agent": str, "depends_on": list, "files": list, "checks": list, "constraints": str, "risky": bool,
            "gate": str, "attempts": int, "result": str, "updated": str, "payload": dict, "review": dict,
            "shown": dict, "approval": dict, "history": list, "observer": list}
MANAGED = ("attempts", "result", "updated", "payload", "review", "shown", "approval", "history", "observer")
OBSERVER_MODES = ("safety", "loop")
ROUND_STATE = ("payload", "review", "shown", "approval")
TRANSITIONS = {
    "pending": {"dispatched", "cancelled"},
    "dispatched": {"done", "failed", "pending"},
    "awaiting_go": {"pending", "failed", "cancelled"},
    "approved": {"done", "failed", "pending"},
    "failed": {"pending", "escalated", "cancelled"},
    "escalated": {"pending", "cancelled"},
    "cancelled": {"pending"},
    "done": set(),
}
SKIP_WALK = {".git", ".local-state", ".quarantine", "node_modules", "__pycache__", ".venv", "venv"}
BIG = 50 * 1024 * 1024


def now():
    return dt.datetime.now().astimezone().isoformat(timespec="seconds")


def out(obj):
    print(obj if isinstance(obj, str) else json.dumps(obj, ensure_ascii=False, indent=2))


def fail(msg, code=1):
    print(msg, file=sys.stderr)
    return code


# ---------- places ----------

def project_root():
    """The checkout this session works in: the git worktree's top folder; without git, the current folder."""
    return rt.identity()["worktree_path"]


def check_place(folder):
    """Runtime state is written only in this worktree's AgentCore runtime folder, never in the repository."""
    rt.check_state_place(folder)


def rel(path):
    """A path for display and records: relative inside the working checkout, absolute (forward slashes) elsewhere."""
    p = Path(path).resolve()
    try:
        return p.relative_to(project_root()).as_posix()
    except ValueError:
        return p.as_posix()


def resolve(path):
    p = Path(path).expanduser()
    return p if p.is_absolute() else project_root() / p


def ensure_dir(folder):
    """Create a folder in this worktree's runtime folder: outside the repository, so git never sees it."""
    rt.ensure_dir(folder)


# ---------- storage and lock ----------

class Lock:
    """Exclusive lock file next to the ledger, so concurrent writers never lose each other's updates."""

    def __init__(self, ledger, wait=20.0, stale=120.0):
        self.path = str(ledger) + ".lock"
        self.wait, self.stale = wait, stale

    def __enter__(self):
        deadline = time.time() + self.wait
        while True:
            try:
                fd = os.open(self.path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
                os.write(fd, ("%d %s\n" % (os.getpid(), now())).encode())
                os.close(fd)
                return self
            except FileExistsError:
                try:
                    if time.time() - os.path.getmtime(self.path) > self.stale:
                        os.unlink(self.path)
                        continue
                except OSError:
                    continue
                if time.time() > deadline:
                    raise TimeoutError("ledger is locked by another writer: %s" % self.path)
                time.sleep(0.05)

    def __exit__(self, *exc):
        try:
            os.unlink(self.path)
        except OSError:
            pass


def load(path):
    tasks, errors = [], []
    if not path.exists():
        return tasks, errors
    with path.open(encoding="utf-8") as fh:
        for n, raw in enumerate(fh, 1):
            line = raw.strip()
            if not line:
                continue
            try:
                obj = json.loads(line)
            except json.JSONDecodeError as e:
                errors.append("line %d: invalid JSON (%s at col %d)" % (n, e.msg, e.colno))
                continue
            if not isinstance(obj, dict):
                errors.append("line %d: expected a JSON object" % n)
                continue
            tasks.append((n, obj))
    return tasks, errors


def save(path, tasks):
    ensure_dir(path.parent)
    fd, tmp = tempfile.mkstemp(dir=str(path.parent), prefix=".tasks-", suffix=".tmp")
    with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as fh:
        for _, t in tasks:
            fh.write(json.dumps(t, ensure_ascii=False) + "\n")
    for i in range(20):
        try:
            os.replace(tmp, path)
            return
        except PermissionError:  # Windows: a reader may hold the file open for a moment
            time.sleep(0.05 * (i + 1))
    os.replace(tmp, path)


def session_dir(ledger):
    return ledger.parent


def session_meta(ledger):
    try:
        return json.loads((session_dir(ledger) / "session.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


# ---------- validation ----------

def is_type(value, typ):
    if typ is int and isinstance(value, bool):
        return False
    return isinstance(value, typ)


def check(tasks):
    errors, ids = [], {}
    for n, t in tasks:
        for key, typ in REQUIRED.items():
            if key not in t:
                errors.append("line %d: missing required field '%s'" % (n, key))
            elif not is_type(t[key], typ):
                errors.append("line %d: '%s' must be %s" % (n, key, typ.__name__))
        for key, typ in OPTIONAL.items():
            if key in t and not is_type(t[key], typ):
                errors.append("line %d: '%s' must be %s" % (n, key, typ.__name__))
        unknown = set(t) - set(REQUIRED) - set(OPTIONAL)
        if unknown:
            errors.append("line %d: unknown field(s) %s" % (n, sorted(unknown)))
        if isinstance(t.get("status"), str) and t["status"] not in STATUSES:
            errors.append("line %d: status '%s' not in %s" % (n, t["status"], sorted(STATUSES)))
        if isinstance(t.get("gate"), str) and t["gate"] not in GATES:
            errors.append("line %d: gate '%s' not in %s" % (n, t["gate"], sorted(GATES)))
        for key in ("acceptance", "files", "depends_on", "checks"):
            v = t.get(key)
            if isinstance(v, list) and not all(isinstance(x, str) and x.strip() for x in v):
                errors.append("line %d: '%s' items must be non-empty strings" % (n, key))
        if isinstance(t.get("acceptance"), list) and not t["acceptance"]:
            errors.append("line %d: 'acceptance' must not be empty" % n)
        for key in ("id", "title", "instructions"):
            if isinstance(t.get(key), str) and not t[key].strip():
                errors.append("line %d: '%s' must not be blank" % (n, key))
        tid = t.get("id")
        if isinstance(tid, str):
            if tid in ids:
                errors.append("line %d: duplicate id '%s' (first on line %d)" % (n, tid, ids[tid]))
            else:
                ids[tid] = n
    graph = {}
    for n, t in tasks:
        deps = t.get("depends_on") or []
        if not isinstance(deps, list):
            continue
        for d in deps:
            if d not in ids:
                errors.append("line %d: depends_on unknown id '%s'" % (n, d))
            if d == t.get("id"):
                errors.append("line %d: task depends on itself" % n)
        if isinstance(t.get("id"), str):
            graph[t["id"]] = [d for d in deps if d in ids and d != t["id"]]
    state = {}

    def visit(node, stack):
        state[node] = 1
        for nxt in graph.get(node, []):
            if state.get(nxt) == 1:
                errors.append("dependency cycle: " + " -> ".join(stack[stack.index(nxt):] + [nxt]))
            elif state.get(nxt) is None:
                visit(nxt, stack + [nxt])
        state[node] = 2

    for node in graph:
        if state.get(node) is None:
            visit(node, [node])
    return errors


def load_valid(path):
    tasks, errors = load(path)
    errors += check(tasks)
    if errors:
        print("ledger %s is invalid; run `validate`. Nothing written." % rel(path), file=sys.stderr)
        return None
    return tasks


def find(tasks, tid):
    for _, t in tasks:
        if t.get("id") == tid:
            return t
    return None


def transition(t, new, note=None):
    old = t["status"]
    t["status"] = new
    t["updated"] = now()
    entry = {"at": t["updated"], "from": old, "to": new}
    if note:
        entry["note"] = note
    t.setdefault("history", []).append(entry)
    return old


# ---------- hashing and snapshots ----------

def file_sha(p):
    st = p.stat()
    if st.st_size > BIG:
        return "big:%d:%d" % (st.st_size, int(st.st_mtime))
    return hashlib.sha256(p.read_bytes()).hexdigest()


def payload_hash(target):
    """sha256 over sorted 'sha256  relative/path' lines (a file is hashed as its own name)."""
    target = Path(target)
    if not target.exists():
        raise FileNotFoundError(target.as_posix())
    lines = []
    items = [(target.name, target)] if target.is_file() else \
        [(p.relative_to(target).as_posix(), p) for p in sorted(target.rglob("*"))]
    for name, p in items:
        if p.is_symlink():
            lines.append("symlink:%s  %s" % (os.readlink(p), name))
        elif p.is_file():
            lines.append("%s  %s" % (hashlib.sha256(p.read_bytes()).hexdigest(), name))
    return hashlib.sha256("\n".join(lines).encode("utf-8")).hexdigest(), lines


def git(*args):
    try:
        r = subprocess.run(["git", "-C", str(project_root())] + list(args), capture_output=True, timeout=60)
    except (OSError, subprocess.SubprocessError):
        return None
    return r.stdout.decode("utf-8", "replace") if r.returncode == 0 else None


def project_files(task):
    root = project_root()
    listed = git("ls-files", "-co", "--exclude-standard", "-z")
    if listed is not None:
        names = {x for x in listed.split("\0") if x}
    else:
        names = set()
        for dirpath, dirnames, files in os.walk(root):
            dirnames[:] = [d for d in dirnames if d not in SKIP_WALK]
            names.update((Path(dirpath) / f).relative_to(root).as_posix() for f in files)
    for f in task.get("files") or []:  # task paths count even when git ignores them
        p = resolve(f)
        if p.is_file():
            names.add(rel(p))
        elif p.is_dir():
            names.update(rel(x) for x in p.rglob("*") if x.is_file())
    snap = {}
    for name in sorted(names):
        p = root / name
        if p.is_file():
            try:
                snap[name] = file_sha(p)
            except OSError:
                snap[name] = "unreadable"
    return snap


def snapshot_path(ledger, tid, attempt):
    return session_dir(ledger) / "snapshots" / ("%s-%d.json" % (tid, attempt))


# ---------- commands: session ----------

def read_stdin_text():
    """stdin as text, verbatim apart from transport: UTF-8 (a BOM dropped), CRLF as LF, and the one final line
    break a heredoc or pipe adds."""
    text = sys.stdin.buffer.read().decode("utf-8-sig", errors="replace").replace("\r\n", "\n")
    return text[:-1] if text.endswith("\n") else text


def cmd_new(goal, from_stdin):
    if from_stdin:
        request, source = read_stdin_text(), "stdin"
    else:
        request, source = goal or "", "argument"
    if not request.strip():
        return fail("REFUSED: give the user's original request, word for word: --stdin with a quoted heredoc, "
                    "or --goal TEXT")
    d = rt.new_session("concierge", extra={
        "request": request,
        "request_sha256": hashlib.sha256(request.encode("utf-8")).hexdigest(),
        "request_source": source,
        "goal": request,
    })
    (d / "tasks.jsonl").touch()
    print((d / "tasks.jsonl").as_posix())
    return 0


def cmd_sessions():
    root = rt.sessions_dir()
    rows = []
    for d in sorted(root.glob("*/")) if root.is_dir() else []:
        if not (d / "tasks.jsonl").is_file():
            continue  # an outbound or inbound session without a ledger
        meta = session_meta(d / "tasks.jsonl")
        tasks, _ = load(d / "tasks.jsonl")
        counts = {}
        for _, t in tasks:
            counts[t.get("status", "?")] = counts.get(t.get("status", "?"), 0) + 1
        rows.append({"ledger": rel(d / "tasks.jsonl"), "created": meta.get("created"),
                     "goal": meta.get("goal"), "by_status": counts})
    out(rows)
    return 0


# ---------- commands: tasks ----------

def cmd_add(path, payload, new=None):
    if new is None:
        raw = sys.stdin.read() if payload == "-" else payload
        try:
            new = json.loads(raw)
        except json.JSONDecodeError as e:
            return fail("invalid JSON: %s" % e)
        new = new if isinstance(new, list) else [new]
    if not new or any(not isinstance(t, dict) for t in new):
        return fail("REFUSED: give a task object or a non-empty array of task objects")
    with Lock(path):
        tasks = load_valid(path)
        if tasks is None:
            return 1
        last = max((n for n, _ in tasks), default=0)
        for i, t in enumerate(new, 1):
            for k in MANAGED:
                t.pop(k, None)
            t["status"] = "pending"
            t["attempts"] = 0
            t["updated"] = now()
            tasks.append((last + i, t))
        problems = check(tasks)
        if problems:
            print("REFUSED: tasks not added")
            for e in problems:
                print("  - " + e)
            return 1
        save(path, tasks)
    print("added %d task(s): %s" % (len(new), ", ".join(t["id"] for t in new)))
    return 0


def cmd_add_task(path, a):
    t = {"id": a.id, "title": a.title, "instructions": a.instructions, "acceptance": a.accept}
    for key, value in (("files", a.file), ("depends_on", a.depends_on), ("checks", a.check),
                       ("constraints", a.constraints), ("gate", a.gate), ("agent", a.agent)):
        if value:
            t[key] = value
    if a.risky:
        t["risky"] = True
    return cmd_add(path, None, [t])


def cmd_validate(path):
    tasks, errors = load(path)
    errors += check(tasks)
    if errors:
        print("INVALID: %d problem(s) in %s" % (len(errors), rel(path)))
        for e in errors:
            print("  - " + e)
        return 1
    print("OK: %d task(s) in %s" % (len(tasks), rel(path)))
    return 0


def cmd_ready(path):
    tasks = load_valid(path)
    if tasks is None:
        return 1
    status = {t["id"]: t["status"] for _, t in tasks}
    out([t for _, t in tasks if t["status"] == "pending"
         and all(status.get(d) == "done" for d in t.get("depends_on", []))])
    return 0


def cmd_show(path, tid):
    tasks = load_valid(path)
    if tasks is None:
        return 1
    t = find(tasks, tid)
    if t is None:
        return fail("no task with id '%s'" % tid)
    out(t)
    return 0


def cmd_summary(path):
    tasks, errors = load(path)
    counts = {s: 0 for s in sorted(STATUSES)}
    for _, t in tasks:
        counts[t.get("status", "?")] = counts.get(t.get("status", "?"), 0) + 1
    out({"ledger": rel(path), "goal": session_meta(path).get("goal"), "tasks": len(tasks), "by_status": counts,
         "parse_errors": len(errors),
         "awaiting_go": [t["id"] for _, t in tasks if t.get("status") == "awaiting_go"],
         "escalated": [t["id"] for _, t in tasks if t.get("status") == "escalated"]})
    return 0


def cmd_set(path, tid, new, result):
    if new not in STATUSES:
        return fail("unknown status '%s'" % new)
    if new == "awaiting_go":
        return fail("use `stage ID --payload PATH --review FILE` to move a task to awaiting_go")
    if new == "approved":
        return fail("use `show-review ID`, then `approve ID --go TEXT --sha PREFIX` with the user's reply")
    with Lock(path):
        tasks = load_valid(path)
        if tasks is None:
            return 1
        t = find(tasks, tid)
        if t is None:
            return fail("no task with id '%s'" % tid)
        old = t["status"]
        if new not in TRANSITIONS[old]:
            return fail("illegal transition %s -> %s for '%s'" % (old, new, tid))
        if new == "done" and t.get("gate") in GO_GATES:
            ok, detail = go_state(t)
            if old != "approved" or not ok:
                return fail("REFUSED: '%s' has gate %s and no valid go: %s" % (tid, t["gate"], detail))
        if new == "done" and t.get("risky"):
            ok, detail = safety_state(path, t)
            if not ok:
                return fail("REFUSED: '%s' is risky and has no valid Observer SAFETY CLEAR for attempt %d: %s"
                            % (tid, t.get("attempts", 0), detail))
        if new == "dispatched":
            status = {x["id"]: x["status"] for _, x in tasks}
            waiting = [d for d in t.get("depends_on", []) if status.get(d) != "done"]
            if waiting:
                return fail("'%s' is blocked by unfinished dependencies: %s" % (tid, waiting))
            if t.get("attempts", 0) >= MAX_ATTEMPTS:
                return fail("'%s' has used all %d attempts: set it escalated or cancelled; a further attempt "
                            "is a new task the user asked for" % (tid, MAX_ATTEMPTS))
        if new == "pending" and t.get("attempts", 0) >= MAX_ATTEMPTS:
            return fail("'%s' has used all %d attempts: set it escalated (if failed) or cancelled; a further "
                        "attempt is a new task the user asked for" % (tid, MAX_ATTEMPTS))
        if new == "pending" and any(t.get(k) for k in ROUND_STATE):
            t.setdefault("history", []).append({"at": now(), "cleared": {k: t.pop(k, None) for k in ROUND_STATE}})
        if new == "dispatched":
            t["attempts"] = t.get("attempts", 0) + 1
            snap = snapshot_path(path, tid, t["attempts"])
            ensure_dir(snap.parent)
            snap.write_text(json.dumps({"at": now(), "files": project_files(t)}, ensure_ascii=False),
                            encoding="utf-8")
        if result is not None:
            t["result"] = result
        transition(t, new, result)
        save(path, tasks)
    print("%s: %s -> %s (attempt %d of %d)" % (tid, old, new, t.get("attempts", 0), MAX_ATTEMPTS))
    return 0


# ---------- commands: the go ----------

def current_hashes(t):
    """(payload sha, review sha) as the files are now; None where missing."""
    def one(rec):
        if not rec or not rec.get("path"):
            return None
        try:
            return payload_hash(resolve(rec["path"]))[0]
        except FileNotFoundError:
            return None
    return one(t.get("payload")), one(t.get("review"))


def go_state(t):
    """(ok, detail): an approved task whose payload and review still match what the user approved."""
    if t.get("gate") not in GO_GATES:
        return False, "task has no outbound or inbound gate"
    a = t.get("approval")
    if t.get("status") != "approved" or not a:
        return False, "no go recorded (status %s)" % t.get("status")
    pay, rev = current_hashes(t)
    if pay != a.get("payload_sha256"):
        return False, "payload changed after the go (now %s, approved %s)" % (pay, a.get("payload_sha256"))
    if rev != a.get("review_sha256"):
        return False, "review changed after the go (now %s, approved %s)" % (rev, a.get("review_sha256"))
    return True, "payload %s, review %s, go %r at %s" % (pay, rev, a.get("go"), a.get("at"))


def norm(text):
    return " ".join(text.lower().split())


def cmd_stage(path, tid, payload_path, review_path):
    with Lock(path):
        tasks = load_valid(path)
        if tasks is None:
            return 1
        t = find(tasks, tid)
        if t is None:
            return fail("no task with id '%s'" % tid)
        if t.get("gate") not in GO_GATES:
            return fail("'%s' has no outbound or inbound gate; only those wait for the user's go" % tid)
        if t["status"] != "dispatched":
            return fail("'%s' is %s; stage needs dispatched" % (tid, t["status"]))
        if not resolve(review_path).is_file():
            return fail("review file not found: %s (the Executor writes the full review there)" % review_path)
        wdir = rt.worktree_dir().resolve()
        for label, given in (("payload", payload_path), ("review", review_path)):
            p = resolve(given).resolve()
            if p != wdir and wdir not in p.parents:
                return fail("REFUSED: the %s %s is not in this worktree's AgentCore runtime folder %s; payloads, "
                            "reviews and quarantined copies are written to the session folder"
                            % (label, p.as_posix(), wdir.as_posix()))
        try:
            pay, lines = payload_hash(resolve(payload_path))
        except FileNotFoundError as e:
            return fail("payload not found: %s" % e)
        t["payload"] = {"path": rel(resolve(payload_path)), "sha256": pay, "files": len(lines), "staged": now()}
        t["review"] = {"path": rel(resolve(review_path)), "sha256": payload_hash(resolve(review_path))[0]}
        transition(t, "awaiting_go", "staged payload %s" % pay[:12])
        save(path, tasks)
    print("%s: dispatched -> awaiting_go; payload %s (%d file(s)) sha256 %s. Next: show-review %s"
          % (tid, t["payload"]["path"], len(lines), pay, tid))
    return 0


def cmd_show_review(path, tid):
    with Lock(path):
        tasks = load_valid(path)
        if tasks is None:
            return 1
        t = find(tasks, tid)
        if t is None:
            return fail("no task with id '%s'" % tid)
        if t["status"] != "awaiting_go":
            return fail("'%s' is %s; show-review needs awaiting_go" % (tid, t["status"]))
        pay, rev = current_hashes(t)
        if pay != t["payload"]["sha256"] or rev != t["review"]["sha256"]:
            return fail("REFUSED: payload or review changed after stage; prepare and stage again")
        text = resolve(t["review"]["path"]).read_text(encoding="utf-8", errors="replace")
        t["shown"] = {"at": now(), "payload_sha256": pay, "review_sha256": rev}
        t["updated"] = t["shown"]["at"]
        t.setdefault("history", []).append({"at": t["shown"]["at"], "shown": pay[:12]})
        save(path, tasks)
    print("=== Review for %s: %s (gate %s) ===" % (tid, t["title"], t["gate"]))
    print(text.rstrip("\n"))
    print("=== Payload: %s (%d file(s)) | sha256 %s | show the user all of the above ==="
          % (t["payload"]["path"], t["payload"]["files"], pay[:12]))
    return 0


def cmd_approve(path, tid, go, sha):
    if not go.strip():
        return fail("--go must quote the user's own words")
    with Lock(path):
        tasks = load_valid(path)
        if tasks is None:
            return 1
        t = find(tasks, tid)
        if t is None:
            return fail("no task with id '%s'" % tid)
        if t["status"] != "awaiting_go":
            return fail("'%s' is %s; approve needs awaiting_go" % (tid, t["status"]))
        shown = t.get("shown")
        if not shown:
            return fail("REFUSED: the review was never shown; run show-review and wait for the user's reply")
        pay, rev = current_hashes(t)
        if pay != shown["payload_sha256"] or rev != shown["review_sha256"]:
            return fail("REFUSED: payload or review changed after it was shown; prepare, stage and show again")
        if len(sha) < 8 or not pay.startswith(sha.lower()):
            return fail("REFUSED: --sha must be the payload hash prefix (8+ characters) that show-review printed "
                        "and the user saw")
        meta = session_meta(path)
        g = norm(go)
        for original in {meta.get("request") or "", meta.get("goal") or ""}:
            n = norm(original)
            if n and (g == n or (len(g) >= 12 and g in n) or (len(n) >= 12 and n in g)):
                return fail("REFUSED: the go repeats the session's original request; the original request is never "
                            "the go. Quote the user's reply to the review.")
        t["approval"] = {"go": go, "payload_sha256": pay, "review_sha256": rev, "shown_at": shown["at"],
                         "at": now()}
        transition(t, "approved", "go: %s" % go)
        save(path, tasks)
    print("%s: awaiting_go -> approved; go recorded for payload %s and review %s" % (tid, pay[:12], rev[:12]))
    return 0


def cmd_verify_go(path, tid):
    tasks = load_valid(path)
    if tasks is None:
        return 1
    t = find(tasks, tid)
    if t is None:
        return fail("no task with id '%s'" % tid)
    ok, detail = go_state(t)
    print("%s: %s (%s)" % ("GO VERIFIED" if ok else "NO VALID GO", tid, detail))
    return 0 if ok else 1


# ---------- commands: Observer verdicts ----------

VERDICT_LINE = re.compile(r"^OBSERVER:\s*(CLEAR|BLOCK|FORBID|TRY)\b")


def observer_verdicts(text):
    """Every `OBSERVER: ...` line of a report (Markdown emphasis or quoting around it ignored), in order."""
    found = []
    for raw in text.splitlines():
        line = raw.strip().strip("`*_> ").strip()
        m = VERDICT_LINE.match(line)
        if m:
            found.append((m.group(1), line))
    return found


def safe_name(tid):
    return re.sub(r"[^A-Za-z0-9._-]", "_", tid)


def observer_file_state(rec):
    """'intact', 'CHANGED' or 'MISSING': the recorded report file against the sha256 the ledger kept."""
    try:
        data = resolve(rec["path"]).read_bytes()
    except OSError:
        return "MISSING"
    return "intact" if hashlib.sha256(data).hexdigest() == rec.get("sha256") else "CHANGED"


def safety_state(path, t):
    """(ok, detail): the latest SAFETY record of the task's current attempt is CLEAR and its file is intact."""
    attempt = t.get("attempts", 0)
    recs = [r for r in t.get("observer") or [] if r.get("mode") == "safety" and r.get("attempt") == attempt]
    if not recs:
        return False, "no SAFETY verdict recorded for this attempt (record-observer)"
    last = recs[-1]
    state = observer_file_state(last)
    if last.get("verdict") != "CLEAR":
        return False, "the latest SAFETY verdict is %s (%s)" % (last.get("verdict"), last.get("path"))
    if state != "intact":
        return False, "the recorded SAFETY report is %s: %s" % (state, last.get("path"))
    return True, "SAFETY CLEAR recorded at %s in %s" % (last.get("at"), last.get("path"))


def cmd_record_observer(path, tid, mode):
    report = read_stdin_text()
    if not report.strip():
        return fail("REFUSED: pass the Observer's report on stdin, word for word (a quoted heredoc)")
    verdicts = observer_verdicts(report)
    kinds = [k for k, _ in verdicts]
    if mode == "safety":
        final = [(k, line) for k, line in verdicts if k in ("CLEAR", "BLOCK")]
        if not final:
            return fail("REFUSED: a SAFETY report ends with `OBSERVER: CLEAR` or `OBSERVER: BLOCK - ...`; none found. "
                        "Pass the Observer's whole report unchanged.")
        verdict, line = final[-1]
    else:
        if "FORBID" not in kinds or "TRY" not in kinds:
            return fail("REFUSED: a LOOP report ends with `OBSERVER: FORBID ...` and `OBSERVER: TRY ...`; not found. "
                        "Pass the Observer's whole report unchanged.")
        verdict = "LOOP"
        line = " | ".join(l for k, l in verdicts if k in ("FORBID", "TRY"))
    with Lock(path):
        tasks = load_valid(path)
        if tasks is None:
            return 1
        t = find(tasks, tid)
        if t is None:
            return fail("no task with id '%s'" % tid)
        allowed = ("dispatched",) if mode == "safety" else ("failed", "pending", "escalated")
        if t["status"] not in allowed:
            return fail("'%s' is %s; a %s verdict is recorded while it is %s"
                        % (tid, t["status"], mode.upper(), " or ".join(allowed)))
        attempt = t.get("attempts", 0)
        recs = t.setdefault("observer", [])
        n = 1 + sum(1 for r in recs if r.get("mode") == mode and r.get("attempt") == attempt)
        dest = session_dir(path) / "observer" / ("%s-a%d-%s-%d.md" % (safe_name(tid), attempt, mode, n))
        ensure_dir(dest.parent)
        data = report.encode("utf-8")
        with open(dest, "wb") as fh:
            fh.write(data)
        rec = {"mode": mode, "attempt": attempt, "verdict": verdict, "line": line, "path": rel(dest),
               "sha256": hashlib.sha256(data).hexdigest(), "at": now()}
        recs.append(rec)
        t["updated"] = rec["at"]
        t.setdefault("history", []).append({"at": rec["at"], "observer": mode, "verdict": verdict,
                                             "attempt": attempt})
        save(path, tasks)
    print("%s: Observer %s verdict %s recorded for attempt %d in %s (sha256 %s)"
          % (tid, mode.upper(), verdict, attempt, rec["path"], rec["sha256"][:12]))
    return 0


# ---------- commands: evidence ----------

def evidence_dir(path, tid):
    return session_dir(path) / "evidence" / tid


def check_out(path, tid, n):
    return evidence_dir(path, tid) / ("check-%d.txt" % n)


def cmd_add_check(path, tid, command):
    with Lock(path):
        tasks = load_valid(path)
        if tasks is None:
            return 1
        t = find(tasks, tid)
        if t is None:
            return fail("no task with id '%s'" % tid)
        t.setdefault("checks", []).append(command)
        t["updated"] = now()
        save(path, tasks)
    print("%s: check %d registered" % (tid, len(t["checks"])))
    return 0


def cmd_checks(path, tid):
    tasks = load_valid(path)
    if tasks is None:
        return 1
    t = find(tasks, tid)
    if t is None:
        return fail("no task with id '%s'" % tid)
    if not t.get("checks"):
        print("%s: no checks registered" % tid)
        return 0
    ensure_dir(evidence_dir(path, tid))
    for n, c in enumerate(t["checks"], 1):
        o = rel(check_out(path, tid, n))
        print("%d. %s" % (n, c))
        print("   run from the project root: ( %s ) > \"%s\" 2>&1; echo \"exit=$?\" >> \"%s\"" % (c, o, o))
    return 0


def cmd_evidence(path, tid):
    tasks = load_valid(path)
    if tasks is None:
        return 1
    t = find(tasks, tid)
    if t is None:
        return fail("no task with id '%s'" % tid)
    attempt = t.get("attempts", 0)
    lines = ["# Evidence: %s, attempt %d" % (tid, attempt), "",
             "Written %s by the ledger script, not by the Executor." % now(), "",
             "- task: %s | gate: %s | risky: %s | status: %s" % (t["title"], t.get("gate", "-"),
                                                                 bool(t.get("risky")), t["status"])]
    if t.get("gate") in GO_GATES:
        ok, detail = go_state(t)
        lines += ["", "## Go", "", "%s: %s" % ("GO VERIFIED" if ok else "NO VALID GO", detail)]
        a = t.get("approval") or {}
        if a:
            lines.append("- review shown at %s; go recorded at %s" % (a.get("shown_at"), a.get("at")))
    recs = t.get("observer") or []
    if recs or t.get("risky"):
        lines += ["", "## Observer", ""]
        if t.get("risky"):
            ok, detail = safety_state(path, t)
            lines.append("%s: %s" % ("SAFETY CLEAR" if ok else "NO VALID SAFETY CLEAR", detail))
        for r in recs:
            lines.append("- %s, attempt %s: %s | `%s` | %s | report %s (%s)"
                         % (r.get("mode", "?").upper(), r.get("attempt"), r.get("verdict"), r.get("line"),
                            r.get("at"), r.get("path"), observer_file_state(r)))
        lines.append("Read each report in full: it is the Observer's own text, recorded word for word.")
    snap_file = snapshot_path(path, tid, attempt)
    lines += ["", "## Files changed since dispatch", ""]
    if attempt and snap_file.exists():
        snap = json.loads(snap_file.read_text(encoding="utf-8"))
        before, after = snap["files"], project_files(t)
        added = sorted(set(after) - set(before))
        deleted = sorted(set(before) - set(after))
        changed = sorted(f for f in set(before) & set(after) if before[f] != after[f])
        lines.append("Snapshot taken at dispatch, %s (git-visible files plus the task's own paths)." % snap["at"])
        for label, items in (("added", added), ("modified", changed), ("deleted", deleted)):
            lines.append("- %s (%d): %s" % (label, len(items), ", ".join(items[:200]) or "none"))
        others = sorted({x["id"] for _, x in tasks if x["id"] != tid and any(
            h.get("to") == "dispatched" and h.get("at", "") >= snap["at"] for h in x.get("history", []))}
            | {x["id"] for _, x in tasks if x["id"] != tid and x["status"] == "dispatched"})
        lines.append("- other tasks dispatched in this window (their changes show here too): %s"
                     % (", ".join(others) or "none"))
    else:
        lines.append("No dispatch snapshot for this attempt.")
    head, branch = git("rev-parse", "HEAD"), git("rev-parse", "--abbrev-ref", "HEAD")
    status, stat = git("status", "--porcelain"), git("diff", "--stat")
    lines += ["", "## Git", ""]
    if head is None:
        lines.append("Not a git repository, or git is not available.")
    else:
        lines += ["- HEAD %s on %s" % (head.strip(), (branch or "?").strip()), "", "status --porcelain:", "```",
                  "\n".join((status or "").splitlines()[:200]) or "(clean)", "```", "diff --stat:", "```",
                  (stat or "").rstrip() or "(no unstaged changes to tracked files)", "```"]
    lines += ["", "## Registered checks", ""]
    for n, c in enumerate(t.get("checks") or [], 1):
        o = check_out(path, tid, n)
        lines.append("%d. `%s`" % (n, c))
        if o.exists():
            body = o.read_text(encoding="utf-8", errors="replace").splitlines()
            more = ["... (%d more lines in %s)" % (len(body) - 300, rel(o))] if len(body) > 300 else []
            lines += ["   output (%s, %s):" % (rel(o), dt.datetime.fromtimestamp(o.stat().st_mtime).astimezone()
                                                .isoformat(timespec="seconds")), "```"] + body[:300] + more + ["```"]
        else:
            lines.append("   NOT RUN")
    if not t.get("checks"):
        lines.append("none registered")
    dest = evidence_dir(path, tid) / ("evidence-%d.md" % attempt)
    ensure_dir(dest.parent)
    dest.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(rel(dest))
    return 0


def cmd_hash(target):
    try:
        digest, lines = payload_hash(resolve(target))
    except FileNotFoundError as e:
        return fail("not found: %s" % e)
    print(digest)
    for line in lines:
        print("  " + line)
    return 0


# ---------- main ----------

def main():
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8")
        except (AttributeError, ValueError):
            pass
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--ledger", help="the session's tasks.jsonl, as `new` printed it")
    sub = p.add_subparsers(dest="cmd", required=True)
    nw = sub.add_parser("new").add_mutually_exclusive_group(required=True)
    nw.add_argument("--stdin", action="store_true", help="read the user's original request verbatim from stdin")
    nw.add_argument("--goal", help="the user's original request as one argument")
    sub.add_parser("sessions")
    sub.add_parser("hash").add_argument("path")
    sub.add_parser("add").add_argument("json")
    at = sub.add_parser("add-task")
    at.add_argument("id")
    at.add_argument("--title", required=True)
    at.add_argument("--instructions", required=True)
    at.add_argument("--accept", action="append", required=True, help="one acceptance criterion; repeat")
    at.add_argument("--file", action="append", help="a relevant path; repeat")
    at.add_argument("--depends-on", action="append", help="a task id; repeat")
    at.add_argument("--check", action="append", help="a read-only check command; repeat")
    at.add_argument("--constraints")
    at.add_argument("--gate", choices=sorted(GATES))
    at.add_argument("--risky", action="store_true")
    at.add_argument("--agent")
    for name in ("validate", "ready", "summary"):
        sub.add_parser(name)
    for name in ("show", "show-review", "verify-go", "checks", "evidence"):
        sub.add_parser(name).add_argument("id")
    s = sub.add_parser("set")
    s.add_argument("id")
    s.add_argument("status")
    s.add_argument("--result")
    st = sub.add_parser("stage")
    st.add_argument("id")
    st.add_argument("--payload", required=True)
    st.add_argument("--review", required=True)
    ap = sub.add_parser("approve")
    ap.add_argument("id")
    ap.add_argument("--go", required=True, help="the user's reply to the review, word for word")
    ap.add_argument("--sha", required=True, help="the payload hash prefix the user was shown")
    ac = sub.add_parser("add-check")
    ac.add_argument("id")
    ac.add_argument("--command", required=True)
    ro = sub.add_parser("record-observer")
    ro.add_argument("id")
    ro.add_argument("--mode", choices=OBSERVER_MODES, required=True)
    a = p.parse_args()

    try:
        if a.cmd == "new":
            return cmd_new(a.goal, a.stdin)
        if a.cmd == "sessions":
            return cmd_sessions()
        if a.cmd == "hash":
            return cmd_hash(a.path)
        if not a.ledger:
            return fail("give --ledger: each session has its own ledger. `new --stdin` makes one; "
                        "`sessions` lists them.")
        path = resolve(a.ledger).resolve()
        if path.name != "tasks.jsonl" or not path.is_file():
            return fail("no session ledger at %s; `new --stdin` makes one, `sessions` lists this worktree's"
                        % path.as_posix())
        rt.session_folder(path.parent)  # refuses a ledger of another project, worktree or location
        check_place(path.parent)
        if a.cmd == "record-observer":
            return cmd_record_observer(path, a.id, a.mode)
        if a.cmd == "add":
            return cmd_add(path, a.json)
        if a.cmd == "add-task":
            return cmd_add_task(path, a)
        if a.cmd == "validate":
            return cmd_validate(path)
        if a.cmd == "ready":
            return cmd_ready(path)
        if a.cmd == "show":
            return cmd_show(path, a.id)
        if a.cmd == "summary":
            return cmd_summary(path)
        if a.cmd == "set":
            return cmd_set(path, a.id, a.status, a.result)
        if a.cmd == "stage":
            return cmd_stage(path, a.id, a.payload, a.review)
        if a.cmd == "show-review":
            return cmd_show_review(path, a.id)
        if a.cmd == "approve":
            return cmd_approve(path, a.id, a.go, a.sha)
        if a.cmd == "verify-go":
            return cmd_verify_go(path, a.id)
        if a.cmd == "add-check":
            return cmd_add_check(path, a.id, a.command)
        if a.cmd == "checks":
            return cmd_checks(path, a.id)
        return cmd_evidence(path, a.id)
    except (TimeoutError, PlaceError) as e:
        return fail(str(e))


if __name__ == "__main__":
    sys.exit(main())
