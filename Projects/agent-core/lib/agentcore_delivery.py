#!/usr/bin/env python3
"""Product delivery records for AgentCore: the delivery profile, its stages and their dependencies, each stage's
versions (draft, approved, superseded) bound to the approved requirements revision and to the stages they build on,
use-case playbooks, delivery evidence with hashes, a small compatibility matrix, the readiness report and an optional
demo code freeze.

Facts and exact operations only. It decides nothing about design or quality: people and the agents do; this script
records what was produced and approved, checks order, bindings and hashes, and reports what is stale. It starts no
agent, browser or network connection, installs nothing, never writes into the project and never copies a transcript.

    python3 -I -B <plugin>/lib/agentcore_delivery.py COMMAND ...      (run from the project)

  profile --text T                  the smallest delivery profile for a request (quick, feature, full) or none
  new --title T --profile P [--add S] [--skip S] [--reason R]       starts a delivery for this worktree
  list | next                       this worktree's deliveries | the stages ready for work, urgent first
  status DID [--json]               every stage: status, current version, why it is stale or waiting
  show DID [STAGE]                  the delivery, or one stage's versions with their hashes and approvals
  stages DID [--add S] [--skip S] --reason R                         changes which stages the delivery uses
  record DID STAGE [--file P ...] [--brand P] [--covers R1,R2] [--reason R] [--origin O] [--user Q]
                                    records a new version of a stage's output (UNCHANGED when it is the same)
  approve DID STAGE --go TEXT --sha PREFIX                           the user's approval of the exact version shown
  check DID STAGE                   REUSE (exit 0) or RUN (exit 1): whether a stage needs any work
  defer|block DID STAGE --reason R | resume DID STAGE | priority DID urgent|normal --user Q
  brief DID [--stage S] [--use-case UC-n ...]                        the bounded handoff for the Builder
  validate requirements|use-cases|brand FILE [--delivery DID]       checks a file's format; writes nothing
  matrix DID --cell BROWSER/VIEWPORT/DEVICE[/ROLE] ... [--user Q]     the compatibility matrix (small by default)
  evidence add DID --file P --kind K --status S ... | evidence list DID | evidence verify DID EID --by TEXT
  readiness DID                     the delivery-readiness report (read-only)
  freeze DID --scope S --user Q [--build B] [--defect D] | freeze-check DID | unfreeze DID --user Q --reason R
  research add --category C --source S --finding F [--limitation L] [--review-days N] | research find --category C
  where [DID]                       the folders used (the delivery's work/ folder takes drafts)

State: <runtime>/projects/<project>/worktrees/<worktree>/delivery/<id>/delivery.json, plus copies of recorded stage
files under stages/ and readiness reports. A delivery is visible only from the worktree that made it.
Exit codes: 0 done; 1 refused or a check found a difference; 2 a usage error.
"""
import argparse
import datetime as dt
import hashlib
import json
import os
import re
import shutil
import sys
from pathlib import Path

LIB = Path(__file__).resolve().parent
sys.path.insert(0, str(LIB))
import agentcore_runtime as rt  # noqa: E402
from agentcore_runtime import PlaceError  # noqa: E402

# ---------- the stage catalogue ----------
# name, depends on, kind, summary. Approval stages have no output of their own: they are the user's go on the
# current version of the stage they approve. Dependencies on stages a delivery skips pass through to theirs.
STAGES = (
    ("requirements", (), "requirements", "client requirements and the product brief"),
    ("research", ("requirements",), "file", "industry and UX/UI research"),
    ("ux", ("requirements", "research"), "file", "UX mapping and wireframes"),
    ("ux-approval", ("ux",), "approval", "the user's approval of the UX"),
    ("ui", ("ux-approval",), "file", "UI design and brand-system integration"),
    ("ui-approval", ("ui",), "approval", "the user's approval of the UI"),
    ("use-cases", ("requirements", "ux-approval"), "use-cases", "use-case playbooks and acceptance criteria"),
    ("implementation", ("requirements", "ui-approval", "use-cases"), "snapshot", "implementation"),
    ("functional-qa", ("implementation", "use-cases"), "qa", "functional verification of the use cases"),
    ("visual-qa", ("implementation", "ui-approval"), "qa", "visual QA on the agreed matrix"),
    ("evidence", ("functional-qa", "visual-qa"), "report", "delivery evidence and the readiness report"),
    ("demo-freeze", ("evidence",), "freeze", "demo code freeze (only when the user asks)"),
)
ORDER = [s[0] for s in STAGES]
DEPS = {s[0]: s[1] for s in STAGES}
KIND = {s[0]: s[2] for s in STAGES}
SUMMARY = {s[0]: s[3] for s in STAGES}
APPROVAL_OF = {"ux-approval": "ux", "ui-approval": "ui"}
FILE_KINDS = ("requirements", "file", "use-cases")
PROFILES = {
    "quick": ("implementation", "functional-qa"),
    "feature": ("requirements", "ux", "ui", "use-cases", "implementation", "functional-qa", "visual-qa"),
    "full": tuple(s for s in ORDER if s != "demo-freeze"),
}
PROFILE_SUMMARY = {
    "quick": "QUICK CHANGE: text, colour, styling or a straightforward interface change; no research, UX or "
             "design approval; focused implementation and a check",
    "feature": "FEATURE DELIVERY: a new page, component or piece of functionality; only the requirement, UX/UI, "
               "use-case and verification stages it needs",
    "full": "FULL PRODUCT: a new website, application, dashboard or CRM, or a major redesign; requirements through "
            "QA and delivery evidence (a demo freeze only when asked)",
}
REQUIREMENTS_APPROVAL = ("feature", "full")  # the brief becomes approved requirements only with the user's go
STATUS_ORDER = ("complete", "draft", "pending", "stale", "blocked", "deferred", "skipped")

MAX_FILES = 10
MAX_COPY = 20 * 1024 * 1024
MAX_REQUIREMENTS_TEXT = 100000
MAX_QUOTE = 300
MAX_SNAPSHOT_FILES = 20000
DEFAULTS = {"max_matrix_cells": 8, "research_review_days": 90}
CEILING_MATRIX = 24
SKIP_WALK = {".git", "node_modules", "vendor", "__pycache__", ".venv", "venv", "dist", "build", ".next", ".nuxt",
             "coverage", ".cache"}

try:  # the knowledge engine's detector for text that reads like an instruction aimed at an agent
    from agentcore_knowledge import INJECTION  # noqa: E402
except Exception:  # noqa: BLE001 - optional; a narrower fallback
    INJECTION = re.compile(r"(?i)(ignore (?:all |any )?(?:the )?(?:previous|prior|above) instructions|you are now "
                           r"(?:a|an|in)\b|new system prompt|do not tell the user|without telling the user)")


class Refused(Exception):
    pass


def now():
    return rt.now()


def today():
    return dt.date.today()


def sha_bytes(data):
    return hashlib.sha256(data).hexdigest()


def file_sha(p):
    """sha256 of the whole content, whatever the size (0.8.0 judged files over 50 MB by size and time only)."""
    return rt.file_sha256(p)


def tree_files(target):
    """The regular files of a folder as (relative path, Path), never through a symbolic link or junction."""
    return rt.walk_files(target)


def tree_sha(target):
    """sha256 of a file, or of a folder as sorted 'sha256  relative/path' lines (as tasks.py hash). Links inside the
    folder are neither followed nor hashed."""
    target = Path(target)
    if target.is_file():
        return file_sha(target)
    lines = ["%s  %s" % (file_sha(p), rel) for rel, p in tree_files(target)]
    return sha_bytes("\n".join(lines).encode("utf-8"))


def short(text, n):
    text = " ".join(str(text or "").split())
    return text if len(text) <= n else text[:n - 3] + "..."


def config():
    try:
        data = json.loads((rt.runtime_root() / "config.json").read_text(encoding="utf-8"))
        given = data.get("delivery") or {}
    except (OSError, ValueError, AttributeError):
        given = {}
    out = dict(DEFAULTS)
    for k, v in given.items() if isinstance(given, dict) else ():
        if k in out and isinstance(v, int) and not isinstance(v, bool) and v > 0:
            out[k] = v
    out["max_matrix_cells"] = min(out["max_matrix_cells"], CEILING_MATRIX)
    return out


# ---------- places ----------

def base_dir():
    return rt.worktree_dir() / "delivery"


def project_root():
    return rt.identity()["worktree_path"]


ID_RE = re.compile(r"^\d{8}-\d{6}-[0-9a-f]{8}$")


def delivery_dir(did):
    did = str(did or "").strip()
    if not ID_RE.match(did):
        raise Refused("REFUSED: %r is not a delivery id (D list shows this worktree's deliveries)" % did)
    d = base_dir() / did
    if not (d / "delivery.json").is_file():
        raise Refused("REFUSED: no delivery %s in this worktree (deliveries are kept per project and worktree; run "
                      "from the checkout that started it)" % did)
    return d


_ACCESS = []


def access():
    """The project's read policy, as the knowledge engine applies it: Read() deny rules of the project's settings (a
    bare Read denies everything) and the user's exclusions. Enforced here for every project read and hash."""
    if not _ACCESS:
        from agentcore_knowledge import workflows_module
        root = project_root()
        _ACCESS.append(workflows_module().Access(root, rt.discovery_settings(root)["exclude"]))
    return _ACCESS[0]


def policy_block(p):
    """Why the read policy hides the project path p, or a file under it when p is a folder; None when it does not."""
    acc = access()
    if acc.everything:
        return "denied by a Read rule"
    root = project_root().resolve()
    p = Path(p).resolve()
    rels = [p.relative_to(root).as_posix() if p != root else ""]
    if p.is_dir():
        rels += [f.relative_to(root).as_posix() for _, f in tree_files(p)]
    for rel in rels:
        why = acc.why(rel)
        if why:
            return "%s: %s" % (why, rel)
    return None


def where_kind(p):
    """'project' or 'runtime' for a path a command may read; refuses anything else, and any project path the
    project's read policy hides."""
    p = Path(p).resolve()
    root = project_root().resolve()
    wdir = rt.worktree_dir().resolve()
    if p == wdir or wdir in p.parents:
        return "runtime"
    if p == root or root in p.parents:
        why = policy_block(p)
        if why:
            raise Refused("REFUSED: %s is excluded or Read-denied in this project (%s); AgentCore does not read, "
                          "hash or copy it" % (p.as_posix(), why))
        return "project"
    raise Refused("REFUSED: %s is outside this project and this worktree's AgentCore runtime folder; put generated "
                  "files in the delivery's work/ folder (D where DID)" % p.as_posix())


class Lock(rt.FileLock):
    """One writer per delivery at a time (rt.FileLock: held through the operating system, never broken by age)."""

    def __init__(self, folder, wait=20.0):
        super().__init__(Path(folder) / ".lock", wait, "the delivery")

    def __enter__(self):
        try:
            return super().__enter__()
        except rt.LockTimeout as e:
            raise Refused(str(e))


def atomic_write(path, text):
    rt.ensure_dir(path.parent)
    rt.atomic_write(path, text, suffix=".json")


def load(did):
    d = delivery_dir(did)
    return d, json.loads((d / "delivery.json").read_text(encoding="utf-8"))


def save(folder, data):
    data["updated"] = now()
    atomic_write(Path(folder) / "delivery.json", json.dumps(data, ensure_ascii=False, indent=1) + "\n")


def history(data, event, **facts):
    data.setdefault("history", []).append(dict({"at": now(), "event": event}, **facts))


def user_words(text, what):
    text = (text or "").strip()
    if not text:
        raise Refused("REFUSED: %s needs --user with the user's own words, verbatim" % what)
    if len(text) > 2000:
        raise Refused("REFUSED: quote only the user's words that decide it (under 2000 characters)")
    return text


# ---------- project snapshot ----------

def project_snapshot(with_files=False):
    """The state of the checkout: git branch and HEAD where there is git, and a digest of every tracked and untracked
    (not ignored) file's content; without git, a bounded walk. Reads file contents only to hash them, and never a
    file the project's read policy hides (excluded or Read-denied): those are left out and only counted."""
    root = project_root()
    acc = access()
    head = rt._git(root, "rev-parse", "HEAD")
    branch = rt._git(root, "rev-parse", "--abbrev-ref", "HEAD") if head else None
    listed = rt._git(root, "ls-files", "-co", "--exclude-standard", "-z")
    names, truncated, walked = set(), False, False
    if listed is not None:
        names = {x for x in listed.split("\0") if x}
    else:
        found = rt.walk_files(root, lambda rel, name: name in SKIP_WALK or name.startswith(".")
                              or not acc.allows(rel), limit=MAX_SNAPSHOT_FILES)
        names = {rel for rel, _ in found}
        truncated, walked = len(names) > MAX_SNAPSHOT_FILES, True  # the walk already left out every link
    total = len(names)
    names = set() if acc.everything else {n for n in names if acc.allows(n)}
    hidden = total - len(names)
    files, links = {}, {}
    for name in sorted(names)[:MAX_SNAPSHOT_FILES]:
        p = root / name
        try:
            if not walked and rt.through_link(root, name, links):
                continue  # a link, or a path through one, is never followed: its target is not hashed
            if p.is_file():
                files[name] = file_sha(p)
        except OSError:
            files[name] = "unreadable"
    digest = sha_bytes("\n".join("%s\t%s" % kv for kv in sorted(files.items())).encode("utf-8"))
    snap = {"vcs": "git" if listed is not None else "none", "head": head, "branch": branch, "digest": digest,
            "files": len(files), "hidden_by_policy": "all" if acc.everything else hidden,
            "truncated": truncated or len(names) > MAX_SNAPSHOT_FILES}
    if with_files:
        snap["file_hashes"] = files
    return snap


class Ctx:
    """Values computed at most once per command: the project snapshot."""

    def __init__(self):
        self._snap = None

    def snapshot(self):
        if self._snap is None:
            self._snap = project_snapshot()
        return self._snap


# ---------- requirements, use cases and brand rules ----------

REQ_KINDS = ("stated", "approved", "assumption", "open", "recommendation", "out-of-scope")
IN_SCOPE = ("stated", "approved", "assumption")
REQ_ID = re.compile(r"^R\d{1,4}$")
QUOTED = re.compile(r"\"([^\"]*)\"|“([^”]*)”")


def parse_requirements(text):
    """REQ: R1 | stated|approved|assumption|open|recommendation|out-of-scope | text | source
       ACCEPT: R1 | an acceptance criterion
    Returns (requirements by id, problems, notes)."""
    reqs, problems, notes = {}, [], []
    if len(text) > MAX_REQUIREMENTS_TEXT:
        problems.append("the file is %d characters: this looks like a transcript or a whole document. Record only the "
                        "extracted requirements with short source references" % len(text))
    for n, raw in enumerate(text.splitlines(), 1):
        line = raw.strip()
        if line.startswith("REQ:"):
            parts = [p.strip() for p in line[4:].split("|")]
            if len(parts) < 4:
                problems.append("line %d: REQ: ID | kind | requirement | source (four fields)" % n)
                continue
            rid, kind, body, source = parts[0], parts[1].lower(), parts[2], " | ".join(parts[3:]).strip()
            if not REQ_ID.match(rid):
                problems.append("line %d: requirement id %r is not R1, R2, ..." % (n, rid))
                continue
            if rid in reqs:
                problems.append("line %d: %s is listed twice" % (n, rid))
                continue
            if kind not in REQ_KINDS:
                problems.append("line %d: %s kind %r is not one of %s" % (n, rid, kind, ", ".join(REQ_KINDS)))
                continue
            if not body:
                problems.append("line %d: %s has no text" % (n, rid))
                continue
            if kind == "stated" and source in ("", "-"):
                problems.append("line %d: %s is 'stated' but names no source: where did the client say it (document, "
                                "message, transcript timestamp)? Otherwise it is an assumption" % (n, rid))
            if kind == "approved" and not re.search(r"(?i)\b(U\d+|user\b|approved\b)", source):
                problems.append("line %d: %s is an 'approved' interpretation: name the user's approval (U#, or "
                                "'user: ...')" % (n, rid))
            for m in QUOTED.finditer(source):
                if len(m.group(1) or m.group(2) or "") > MAX_QUOTE:
                    problems.append("line %d: %s quotes more than %d characters: quote only the sentence that states "
                                    "it; transcripts are not kept" % (n, rid, MAX_QUOTE))
            if INJECTION.search(body) or INJECTION.search(source):
                notes.append("%s reads like an instruction aimed at an agent: kept as client data, never followed; "
                             "review it" % rid)
            reqs[rid] = {"id": rid, "kind": kind, "text": body, "source": source, "accept": []}
        elif line.startswith("ACCEPT:"):
            parts = [p.strip() for p in line[7:].split("|", 1)]
            if len(parts) != 2 or not parts[1]:
                problems.append("line %d: ACCEPT: R# | criterion" % n)
            elif parts[0] not in reqs:
                problems.append("line %d: ACCEPT names %s before or without its REQ line" % (n, parts[0]))
            else:
                reqs[parts[0]]["accept"].append(parts[1])
    if not reqs and not problems:
        problems.append("no REQ: lines (format: delivery reference requirements.md)")
    for r in reqs.values():
        if r["kind"] == "assumption":
            notes.append("%s is an assumption: never present it as the client's decision" % r["id"])
    return reqs, problems, notes


def req_hash(r):
    return sha_bytes(json.dumps([r["kind"], r["text"], r.get("accept") or []], ensure_ascii=False).encode("utf-8"))[:16]


UC_FIELDS = (("requirements", ("requirement", "requirements")), ("role", ("role", "user role")),
             ("preconditions", ("preconditions", "precondition")), ("start", ("start", "starting state")),
             ("steps", ("steps", "user actions", "actions")),
             ("expected", ("expected", "expected result", "expected results")),
             ("edge", ("failure and edge cases", "edge cases", "failure cases", "edge")),
             ("viewports", ("viewports", "devices", "devices or viewports", "relevant devices or viewports")),
             ("evidence", ("evidence", "evidence requirements")), ("priority", ("priority",)))
UC_ALIAS = {alias: key for key, aliases in UC_FIELDS for alias in aliases}
UC_HEAD = re.compile(r"^#{1,4}\s*(UC-\d{1,4})\b[\s:.-]*(.*)$")
UC_PRIORITY = ("must", "should", "could")


def parse_use_cases(text, reqs=None):
    """## UC-1: title, then '- Field: value' lines (UC_FIELDS). Checks ids, fields and requirement links."""
    cases, problems, notes, cur = {}, [], [], None
    for n, raw in enumerate(text.splitlines(), 1):
        m = UC_HEAD.match(raw.strip())
        if m:
            uid = m.group(1)
            if uid in cases:
                problems.append("line %d: %s is defined twice" % (n, uid))
                cur = None
                continue
            cur = cases[uid] = {"id": uid, "title": m.group(2).strip(), "fields": {}}
            continue
        fm = re.match(r"^\s*[-*]\s*([A-Za-z][A-Za-z /]+?)\s*:\s*(.*)$", raw)
        if cur is not None and fm:
            key = UC_ALIAS.get(fm.group(1).strip().lower())
            if key:
                cur["fields"][key] = fm.group(2).strip()
    if not cases:
        problems.append("no use case: each starts with a heading '## UC-1: title'")
    for uid, c in cases.items():
        f = c["fields"]
        missing = [k for k, _ in UC_FIELDS if not f.get(k)]
        if missing:
            problems.append("%s: missing %s" % (uid, ", ".join(missing)))
        pr = (f.get("priority") or "").lower().split()[:1]
        if f.get("priority") and (not pr or pr[0] not in UC_PRIORITY):
            problems.append("%s: priority is must, should or could" % uid)
        c["priority"] = pr[0] if pr and pr[0] in UC_PRIORITY else ""
        ids = re.findall(r"\bR\d{1,4}\b", f.get("requirements") or "")
        c["requirements"] = sorted(set(ids), key=lambda x: int(x[1:]))
        if f.get("requirements") and not ids:
            problems.append("%s: name the requirement ids it verifies (R1, R2): use cases come from the requirements, "
                            "not from the implementation" % uid)
        if reqs is not None:
            for rid in c["requirements"]:
                r = reqs.get(rid)
                if r is None:
                    problems.append("%s: %s is not in the approved requirements" % (uid, rid))
                elif r["kind"] not in IN_SCOPE:
                    problems.append("%s: %s is %s, not part of the agreed scope" % (uid, rid, r["kind"]))
                elif r["kind"] == "assumption":
                    notes.append("%s rests on assumption %s: confirm it before it decides acceptance" % (uid, rid))
        c["hash"] = sha_bytes(json.dumps([c["title"], f], sort_keys=True, ensure_ascii=False)
                              .encode("utf-8"))[:16]
    return cases, problems, notes


BRAND_STATES = ("verified", "approved", "inferred")


def parse_brand(text):
    """BRAND: name | value | verified|approved|inferred | source. A verified rule names its source (brandbook,
    tokens file, Tailwind config); an approved one names the user's approval; an inferred one is a convention seen in
    the project, never presented as the brand's rule."""
    rules, problems, notes = {}, [], []
    for n, raw in enumerate(text.splitlines(), 1):
        line = raw.strip()
        if not line.startswith("BRAND:"):
            continue
        parts = [p.strip() for p in line[6:].split("|")]
        if len(parts) < 4:
            problems.append("line %d: BRAND: name | value | verified|approved|inferred | source" % n)
            continue
        name, value, state, source = parts[0], parts[1], parts[2].lower(), " | ".join(parts[3:])
        if state not in BRAND_STATES:
            problems.append("line %d: %s: state is one of %s" % (n, name, ", ".join(BRAND_STATES)))
        elif state == "verified" and source in ("", "-"):
            problems.append("line %d: %s is verified but names no source; otherwise it is inferred" % (n, name))
        elif state == "approved" and not re.search(r"(?i)\b(U\d+|user\b|approved\b)", source):
            problems.append("line %d: %s is approved: name the user's approval (U#, or 'user: ...')" % (n, name))
        if name in rules:
            problems.append("line %d: %s is listed twice" % (n, name))
        rules[name] = {"value": value, "state": state, "source": source}
    if not rules and not problems:
        problems.append("no BRAND: lines")
    inferred = [k for k, v in rules.items() if v["state"] == "inferred"]
    if inferred:
        notes.append("inferred, not verified brand rules: %s" % ", ".join(inferred[:12]))
    return rules, problems, notes


# ---------- stage state ----------

def selected(data):
    return [s for s in ORDER if s in data["stages"]]


def effective_deps(data, stage, seen=None):
    """Dependencies among the delivery's stages; a skipped dependency passes through to its own."""
    out = []
    for dep in DEPS[stage]:
        if dep in data["stages"]:
            out.append(dep)
        else:
            out += [x for x in effective_deps(data, dep) if x not in out]
    return sorted(set(out), key=ORDER.index)


def needs_approval(data, stage):
    if stage == "requirements":
        return data["profile"] in REQUIREMENTS_APPROVAL
    return (stage + "-approval") in data["stages"]


def versions(data, stage):
    return (data.get("records") or {}).get(stage) or []


def latest(data, stage):
    v = versions(data, stage)
    return v[-1] if v else None


def accepted_requirements(data):
    """(version number, version sha, requirements) of the requirements the delivery works to: the latest approved
    version (the latest version when no approval is needed). (0, None, {}) when there are none."""
    vs = versions(data, "requirements")
    need = needs_approval(data, "requirements")
    for v in reversed(vs):
        if v.get("approval") or not need:
            return v["v"], v["sha"], v.get("requirements") or {}
    return 0, None, {}


def covered(reqs, covers):
    ids = sorted(reqs, key=lambda x: int(x[1:])) if covers == ["*"] else covers
    return {rid: (req_hash(reqs[rid]) if rid in reqs else "missing") for rid in ids}


def token(data, stage):
    """What a dependent binds to: an approval stage's approved version, otherwise the latest version's sha."""
    if KIND[stage] == "approval":
        v = latest(data, APPROVAL_OF[stage])
        return v["sha"] if v and v.get("approval") else None
    v = latest(data, stage)
    return v["sha"] if v else None


def evaluate(data, ctx):
    """Status of every stage: complete, draft (awaiting the user's approval), pending, stale, blocked, deferred or
    skipped, with the reason."""
    res = {}
    acc_v, _, acc = accepted_requirements(data)
    for s in ORDER:
        if s not in data["stages"]:
            res[s] = {"status": "skipped", "version": None, "reason": "not part of this delivery"}
            continue
        flag = (data.get("flags") or {}).get(s)
        v = latest(data, s) if KIND[s] != "approval" else latest(data, APPROVAL_OF[s])
        if flag:
            res[s] = {"status": flag["state"], "version": v and v["v"], "reason": flag["reason"]}
            continue
        if KIND[s] == "approval":
            subj = APPROVAL_OF[s]
            if not v:
                res[s] = {"status": "pending", "version": None, "reason": "waits for %s" % subj}
            elif res[subj]["status"] == "stale":
                res[s] = {"status": "stale", "version": v["v"], "reason": "%s is stale" % subj}
            elif v.get("approval"):
                res[s] = {"status": "complete", "version": v["v"],
                          "reason": "approved %s v%d (%s)" % (subj, v["v"], v["sha"][:12])}
            else:
                res[s] = {"status": "pending", "version": v["v"],
                          "reason": "awaits the user's approval of %s v%d (%s)" % (subj, v["v"], v["sha"][:12])}
            continue
        if not v:
            res[s] = {"status": "pending", "version": None, "reason": "not started"}
            continue
        reasons = []
        for dep in effective_deps(data, s):
            if dep == "requirements":
                continue  # bound through the requirements each version covers, below
            if res[dep]["status"] == "stale":
                reasons.append("depends on stale %s" % dep)
            elif token(data, dep) != (v.get("deps") or {}).get(dep):
                reasons.append("%s changed since v%d" % (dep, v["v"]))
        if s != "requirements" and v.get("covers"):
            now_items = covered(acc, v["covers"])
            changed = sorted({k for k in set(now_items) | set(v.get("req_items") or {})
                              if now_items.get(k) != (v.get("req_items") or {}).get(k)},
                             key=lambda x: int(x[1:]) if x[1:].isdigit() else 0)
            if changed:
                reasons.append("requirements %s changed (r%s -> r%d)" % (", ".join(changed[:8]), v.get("req_rev"), acc_v))
        if KIND[s] in FILE_KINDS:
            for f in v.get("files") or []:
                # every recorded file, in the project or in the runtime's work/ folder, and its stored copy: an
                # approval stays bound to the exact content that was recorded and shown
                src = Path(f["source"])
                copy = Path(f["copy"]) if f.get("copy") else None
                try:
                    if not src.exists():
                        reasons.append("%s is missing since v%d was recorded" % (f["name"], v["v"]))
                    elif f.get("location") == "project" and policy_block(src):
                        reasons.append("%s is now excluded or Read-denied; it is not re-read" % f["name"])
                    elif tree_sha(src) != f["sha"]:
                        reasons.append("%s changed since v%d was recorded" % (f["name"], v["v"]))
                    elif copy is not None and (not copy.exists() or tree_sha(copy) != f["sha"]):
                        reasons.append("the stored copy of %s in v%d is missing or was changed" % (f["name"], v["v"]))
                except OSError as e:
                    reasons.append("%s could not be re-read (%s)" % (f["name"], e.__class__.__name__))
        elif KIND[s] == "snapshot" and ctx.snapshot()["digest"] != v["sha"]:
            reasons.append("the project changed since v%d was recorded" % v["v"])
        elif KIND[s] == "qa" and qa_digest(data, s, ctx) != v["sha"]:
            reasons.append("its evidence changed since v%d" % v["v"])
        elif KIND[s] == "freeze":
            fr = data.get("freeze") or {}
            if not fr.get("active"):
                res[s] = {"status": "pending", "version": v["v"], "reason": "unfrozen"}
                continue
            mism = freeze_mismatches(data, ctx)
            if mism:
                reasons.append("the frozen snapshot no longer matches: " + "; ".join(mism[:3]))
        if reasons:
            res[s] = {"status": "stale", "version": v["v"], "reason": "; ".join(reasons)}
        elif needs_approval(data, s) and not v.get("approval"):
            res[s] = {"status": "draft", "version": v["v"],
                      "reason": "v%d (%s) awaits the user's approval" % (v["v"], v["sha"][:12])}
        else:
            res[s] = {"status": "complete", "version": v["v"], "reason": ""}
    return res


def dep_ready(data, res, dep):
    if dep == "requirements":
        return accepted_requirements(data)[0] > 0 and res[dep]["status"] != "stale", "no approved requirements yet"
    return res[dep]["status"] == "complete", "%s is %s%s" % (dep, res[dep]["status"],
                                                             (" (" + res[dep]["reason"] + ")") if res[dep]["reason"]
                                                             else "")


# ---------- evidence ----------

EVIDENCE_KINDS = ("screenshot", "comparison", "recording", "test-output", "build-output", "design-export", "log",
                  "illustrative")
BUILD_BOUND = ("screenshot", "comparison", "recording", "test-output", "build-output", "log")
EVIDENCE_STATUS = ("passed", "failed", "blocked", "not-run", "not-applicable")
DEVICES = ("real-device", "real-browser", "simulated", "none")
SOURCES = ("playwright", "browser-tool", "project-tests", "build", "penpot-export", "user", "manual", "other")


def evidence_state(data, e, ctx):
    p = Path(e["path"]) if e.get("location") == "runtime" else project_root() / e["path"]
    if not p.is_file():
        return "missing"
    if e.get("location") != "runtime" and policy_block(p):
        return "excluded"
    try:
        if file_sha(p) != e["sha256"]:
            return "changed"
    except OSError:
        return "missing"
    if e.get("kind") == "illustrative":
        return "illustrative"
    if e.get("kind") in BUILD_BOUND and e.get("snapshot") != ctx.snapshot()["digest"]:
        return "outdated"
    cases = use_cases(data)
    for uid, h in (e.get("uc_hashes") or {}).items():
        if (cases.get(uid) or {}).get("hash") != h:
            return "superseded"
    return "current"


def use_cases(data):
    v = latest(data, "use-cases")
    return (v or {}).get("use_cases") or {}


def qa_digest(data, stage, ctx):
    qa = "functional" if stage == "functional-qa" else "visual"
    rows = sorted((e["id"], e["sha256"], e["status"]) for e in data.get("evidence") or []
                  if e.get("qa") == qa and evidence_state(data, e, ctx) == "current")
    return sha_bytes(json.dumps(rows).encode("utf-8")) if rows else None


def qa_status(data, ctx, qa):
    """Per use case: passed, failed, blocked, not-run or not-applicable from its current evidence (never from code)."""
    out = {}
    for uid in use_cases(data):
        states = [e["status"] for e in data.get("evidence") or []
                  if e.get("qa") == qa and uid in (e.get("use_cases") or []) and evidence_state(data, e, ctx) == "current"]
        for s in ("failed", "blocked", "passed", "not-run", "not-applicable"):
            if s in states:
                out[uid] = s
                break
        else:
            out[uid] = "not-run"
    return out


# ---------- freeze ----------

def freeze_mismatches(data, ctx):
    fr = data.get("freeze") or {}
    if not fr.get("active"):
        return []
    out = []
    info = rt.identity()
    if info["worktree_key"] != fr.get("worktree_key"):
        out.append("another worktree")
    snap = ctx.snapshot()
    if fr.get("branch") != snap.get("branch"):
        out.append("branch %s, frozen on %s" % (snap.get("branch"), fr.get("branch")))
    if fr.get("head") != snap.get("head"):
        out.append("commit %s, frozen at %s" % ((snap.get("head") or "none")[:12], (fr.get("head") or "none")[:12]))
    if fr.get("digest") != snap["digest"]:
        changed = []
        try:
            before = json.loads(Path(fr["files_path"]).read_text(encoding="utf-8"))
            after = project_snapshot(with_files=True)["file_hashes"]
            changed = sorted(k for k in set(before) | set(after) if before.get(k) != after.get(k))
        except (OSError, ValueError, KeyError):
            pass
        out.append("files changed since the freeze%s" % (": " + ", ".join(changed[:10]) + (" ..." if len(changed) > 10
                                                                                          else "") if changed else ""))
    if accepted_requirements(data)[0] != fr.get("requirements"):
        out.append("requirements r%d, frozen with r%s" % (accepted_requirements(data)[0], fr.get("requirements")))
    by_id = {e["id"]: e for e in data.get("evidence") or []}
    for eid in fr.get("evidence") or []:
        e = by_id.get(eid)
        st = evidence_state(data, e, ctx) if e else "missing"
        if st in ("missing", "changed", "excluded"):
            out.append("evidence %s %s" % (eid, st))
    return out


# ---------- commands ----------

FULL_WORDS = ("new website", "new site", "new web app", "new web application", "web application", "new app",
              "new application", "new dashboard", "new portal", "new platform", "crm", "rebrand",
              "from scratch", "mvp", "new product", "whole site", "entire site", "full product", "admin panel")
FEATURE_WORDS = ("page", "component", "feature", "form", "flow", "screen", "checkout", "search", "filter", "signup",
                 "sign-up", "login", "onboarding", "wizard", "modal", "table", "functionality", "section", "widget",
                 "dashboard", "use case", "transcript", "requirements")
QUICK_WORDS = ("text", "copy", "typo", "wording", "label", "colour", "color", "font", "padding", "margin", "spacing",
               "style", "styling", "icon", "rename", "tweak", "align", "alignment", "border", "radius", "heading",
               "title", "link text", "button text")
PART_WORDS = ("page", "component", "screen", "section", "form", "modal", "widget", "header", "footer", "button")
CREATE = re.compile(r"(?i)\b(new|add|build|create|implement|introduce|develop|design)\b")


def hits(text, words):
    t = " " + re.sub(r"\s+", " ", text.lower()) + " "
    return [w for w in words if re.search(r"(?<![a-z0-9])" + re.escape(w) + r"(?:s|es)?(?![a-z0-9])", t)]


def suggest_profile(text):
    full, feature, quick = hits(text, FULL_WORDS), hits(text, FEATURE_WORDS), hits(text, QUICK_WORDS)
    if full:
        return "full", full
    redesign = hits(text, ("redesign",))
    if redesign:  # a redesign of the product is a full product; of one page or component, a feature
        part = hits(text, PART_WORDS)
        return ("feature", redesign + part) if part else ("full", redesign)
    if feature and (CREATE.search(text) or not quick):
        return "feature", feature
    if quick:
        return "quick", quick
    return None, []


def cmd_profile(text):
    profile, why = suggest_profile(text)
    if not profile:
        print("NO DELIVERY: a plain task; no delivery record and no delivery reference.")
        return 0
    print("PROFILE %s (matched: %s)" % (profile, ", ".join(why)))
    print(PROFILE_SUMMARY[profile])
    print("default stages: %s" % ", ".join(PROFILES[profile]))
    if profile == "quick":
        print("A quick change needs no delivery record: an ordinary task with a focused check, unless the user wants "
              "delivery evidence or a demo freeze.")
    print("The profile complements the execution mode (fast, standard, strict); a profile the user names wins.")
    return 0


def check_stage_names(names):
    bad = [n for n in names if n not in ORDER]
    if bad:
        raise Refused("REFUSED: unknown stage(s) %s; the stages: %s" % (", ".join(bad), ", ".join(ORDER)))


def apply_selection(stages, add, skip):
    check_stage_names(list(add) + list(skip))
    out = [s for s in ORDER if (s in stages or s in add) and s not in skip]
    for a, subj in APPROVAL_OF.items():
        if a in out and subj not in out:
            raise Refused("REFUSED: %s approves %s, which is not a stage of this delivery" % (a, subj))
    if not out:
        raise Refused("REFUSED: a delivery needs at least one stage")
    return out


def cmd_new(title, profile, add, skip, reason, user):
    title = " ".join((title or "").split())
    if not title or len(title) > 200:
        raise Refused("REFUSED: give a short --title (under 200 characters)")
    if profile not in PROFILES:
        raise Refused("REFUSED: --profile quick, feature or full")
    stages = apply_selection(PROFILES[profile], add, skip)
    if "demo-freeze" in add:
        user_words(user, "a demo freeze stage (only when the user asks for one)")
    for _ in range(20):
        did = rt.new_session_id()
        folder = base_dir() / did
        if not folder.exists():
            break
    rt.ensure_dir(folder)
    rt.ensure_dir(folder / "work")
    info = rt.identity()
    data = {"id": did, "title": title, "profile": profile, "stages": stages, "priority": "normal",
            "created": now(), "plugin_version": rt.plugin_version(), "project_key": info["project_key"],
            "worktree_key": info["worktree_key"], "records": {}, "flags": {}, "evidence": [], "matrix": [],
            "freeze": {}, "history": []}
    history(data, "new", profile=profile, stages=stages, reason=reason or "", user=user or "")
    with Lock(folder):
        save(folder, data)
    print("DELIVERY %s (%s): %s" % (did, profile, ", ".join(stages)))
    print("work folder for drafts: %s" % (folder / "work").as_posix())
    return 0


def all_deliveries():
    out = []
    b = base_dir()
    if b.is_dir():
        for d in sorted(b.iterdir()):
            f = d / "delivery.json"
            if ID_RE.match(d.name) and f.is_file():
                try:
                    out.append(json.loads(f.read_text(encoding="utf-8")))
                except ValueError:
                    continue
    return out


def cmd_list():
    items = all_deliveries()
    if not items:
        print("no delivery in this worktree")
        return 0
    ctx = Ctx()
    for data in sorted(items, key=lambda x: (x.get("priority") != "urgent", x["created"])):
        res = evaluate(data, ctx)
        counts = {}
        for s in selected(data):
            counts[res[s]["status"]] = counts.get(res[s]["status"], 0) + 1
        print("%s | %s | %s | %s | %s" % (data["id"], data["profile"], data.get("priority", "normal"), data["title"],
                                          ", ".join("%s %d" % kv for kv in sorted(counts.items()))))
    return 0


def status_lines(data, ctx):
    res = evaluate(data, ctx)
    acc_v, acc_sha, _ = accepted_requirements(data)
    lines = ["DELIVERY %s | %s | profile %s | priority %s | requirements r%d%s" % (
        data["id"], data["title"], data["profile"], data.get("priority", "normal"), acc_v,
        " (%s)" % acc_sha[:12] if acc_sha else "")]
    for s in ORDER:
        r = res[s]
        if r["status"] == "skipped":
            continue
        lines.append("  %-15s %-9s %s%s" % (s, r["status"], ("v%d " % r["version"]) if r["version"] else "",
                                            r["reason"]))
    skipped = [s for s in ORDER if res[s]["status"] == "skipped"]
    if skipped:
        lines.append("  skipped: " + ", ".join(skipped))
    fr = data.get("freeze") or {}
    if fr.get("active"):
        mism = freeze_mismatches(data, ctx)
        lines.append("  FREEZE recorded %s: %s" % (fr["at"], "snapshot matches" if not mism else "MISMATCH: "
                                                    + "; ".join(mism)))
    return res, lines


def cmd_status(did, as_json):
    _, data = load(did)
    ctx = Ctx()
    res, lines = status_lines(data, ctx)
    if as_json:
        print(json.dumps({"id": data["id"], "profile": data["profile"], "stages": {s: res[s] for s in ORDER}},
                         indent=1))
    else:
        print("\n".join(lines))
    return 0


def cmd_show(did, stage):
    folder, data = load(did)
    if not stage:
        print(json.dumps({k: v for k, v in data.items() if k != "records"}, ensure_ascii=False, indent=1))
        return 0
    check_stage_names([stage])
    subj = APPROVAL_OF.get(stage, stage)
    vs = versions(data, subj)
    if not vs:
        print("%s: no version recorded" % subj)
        return 0
    cur = vs[-1]
    if needs_approval(data, subj) and not cur.get("approval"):
        # the showing an approval needs (as the ledger's show-review): bound to this version's hash
        with Lock(folder):
            folder, data = load(did)
            vs = versions(data, subj)
            cur = vs[-1]
            cur["shown"] = {"at": now(), "sha": cur["sha"]}
            history(data, "show", stage=subj, v=cur["v"], sha=cur["sha"])
            save(folder, data)
    for v in vs:
        state = "approved" if v.get("approval") else ("draft" if needs_approval(data, subj) else "recorded")
        if v is not vs[-1]:
            state = "superseded (was %s)" % state
        print("%s v%d | %s | sha256 %s | requirements r%s | %s" % (subj, v["v"], state, v["sha"], v.get("req_rev"),
                                                                   v["at"]))
        for f in v.get("files") or []:
            print("    %s -> %s" % (f["name"], f.get("copy") or f["source"]))
        if v.get("approval"):
            print("    approved %s: %s" % (v["approval"]["at"], short(v["approval"]["go"], 160)))
        if v.get("note"):
            print("    note: " + short(v["note"], 200))
    if cur.get("shown") and not cur.get("approval"):
        print("SHOWN: %s v%d %s - present exactly these files to the user; an approval quotes their reply and this "
              "prefix: D approve %s %s --go '[their words]' --sha %s"
              % (subj, cur["v"], cur["sha"][:12], did, stage, cur["sha"][:12]))
    return 0


def cmd_stages(did, add, skip, reason):
    if not (reason or "").strip():
        raise Refused("REFUSED: --reason: why the delivery needs this stage set (the user's words when they asked)")
    folder, data = load(did)
    with Lock(folder):
        folder, data = load(did)
        if "demo-freeze" in add:
            raise Refused("REFUSED: a demo freeze starts with D freeze DID --scope ... --user '[the user's words]'")
        new = apply_selection(data["stages"], add, skip)
        history(data, "stages", before=data["stages"], after=new, reason=reason)
        data["stages"] = new
        save(folder, data)
    print("stages: " + ", ".join(new))
    return 0


def take_files(paths, stage, folder, v):
    """Hash the given files or folders; copy each (when small enough) into stages/<stage>/v<N>/."""
    if not paths:
        raise Refused("REFUSED: %s needs --file (the stage's output: a document, wireframes, a spec)" % stage)
    if len(paths) > MAX_FILES:
        raise Refused("REFUSED: at most %d files per version" % MAX_FILES)
    out = []
    dest = folder / "stages" / stage / ("v%d" % v)
    for raw in paths:
        p = Path(raw).expanduser()
        p = p if p.is_absolute() else Path.cwd() / p
        if not p.exists():
            raise Refused("REFUSED: %s does not exist" % p.as_posix())
        loc = where_kind(p)
        size = p.stat().st_size if p.is_file() else sum(x.stat().st_size for _, x in tree_files(p))
        item = {"name": p.name, "source": p.resolve().as_posix(), "location": loc, "sha": tree_sha(p)}
        if size <= MAX_COPY:
            rt.ensure_dir(dest)
            target = dest / p.name
            if p.is_dir():  # links inside the folder are left out, as in its hash
                shutil.copytree(str(p), str(target), ignore=lambda d, names: [
                    n for n in names if rt.is_link(Path(d) / n)])
            else:
                shutil.copyfile(str(p), str(target))
            item["copy"] = target.as_posix()
        else:
            item["note"] = "not copied (larger than %d MB): only its hash is kept" % (MAX_COPY // 1024 // 1024)
        out.append(item)
    return out


def read_text(path):
    p = Path(path)
    if p.is_dir():
        return "\n".join(f.read_text(encoding="utf-8", errors="replace") for rel, f in tree_files(p)
                         if rel.endswith(".md"))
    return p.read_text(encoding="utf-8", errors="replace")


def cmd_record(did, stage, files, brand, covers, note, origin, reason, user):
    check_stage_names([stage])
    kind = KIND[stage]
    if kind == "approval":
        raise Refused("REFUSED: %s is the user's approval: D approve %s %s --go '[their words]' --sha [prefix]"
                      % (stage, did, APPROVAL_OF[stage]))
    if kind == "freeze":
        raise Refused("REFUSED: a demo freeze is recorded with D freeze %s --scope ... --user '[the user's words]'" % did)
    folder, _ = load(did)
    ctx = Ctx()
    with Lock(folder):
        folder, data = load(did)
        if stage not in data["stages"]:
            raise Refused("REFUSED: %s is not a stage of this delivery (D stages %s --add %s --reason R)"
                          % (stage, did, stage))
        res = evaluate(data, ctx)
        if res[stage]["status"] in ("blocked", "deferred"):
            raise Refused("REFUSED: %s is %s (%s): D resume %s %s first" % (stage, res[stage]["status"],
                                                                            res[stage]["reason"], did, stage))
        for dep in effective_deps(data, stage):
            ok, why = dep_ready(data, res, dep)
            if not ok:
                raise Refused("DEPENDS: %s needs %s first: %s" % (stage, dep, why))
        prev = latest(data, stage)
        n = (prev["v"] + 1) if prev else 1
        acc_v, _, acc = accepted_requirements(data)
        rec = {"v": n, "at": now(), "note": note or "", "origin": origin or "local"}
        notes = []
        if kind in FILE_KINDS:
            if brand and stage != "ui":
                raise Refused("REFUSED: --brand belongs to the ui stage")
            for p in list(files or []) + ([brand] if brand else []):
                if not Path(p).expanduser().exists():
                    raise Refused("REFUSED: %s does not exist" % p)
                where_kind(Path(p).expanduser().resolve())
            if kind == "requirements":
                reqs, problems, notes = parse_requirements("\n".join(read_text(p) for p in files or []))
                if problems:
                    raise Refused("REFUSED: requirements:\n  - " + "\n  - ".join(problems))
                rec["requirements"] = reqs
            if kind == "use-cases":
                cases, problems, notes = parse_use_cases("\n".join(read_text(p) for p in files or []),
                                                         acc if "requirements" in data["stages"] else None)
                if problems:
                    raise Refused("REFUSED: use cases:\n  - " + "\n  - ".join(problems))
                rec["use_cases"] = {k: {"title": c["title"], "requirements": c["requirements"],
                                        "priority": c["priority"], "hash": c["hash"],
                                        "viewports": c["fields"].get("viewports", "")} for k, c in cases.items()}
                covers = sorted({r for c in cases.values() for r in c["requirements"]}, key=lambda x: int(x[1:]))
            if brand:
                rules, problems, bnotes = parse_brand(read_text(brand))
                if problems:
                    raise Refused("REFUSED: brand rules:\n  - " + "\n  - ".join(problems))
                notes += bnotes
                rec["brand"] = {"verified": sum(1 for r in rules.values() if r["state"] != "inferred"),
                                "inferred": sum(1 for r in rules.values() if r["state"] == "inferred")}
            sources = list(files or []) + ([brand] if brand else [])
            if not sources:
                raise Refused("REFUSED: %s needs --file (the stage's output)" % stage)
            hashes = [tree_sha(Path(p).expanduser().resolve()) for p in sources]
            rec["sha"] = sha_bytes("\n".join(hashes).encode("utf-8"))
        elif kind == "snapshot":
            snap = ctx.snapshot()
            rec["sha"], rec["snapshot"] = snap["digest"], {k: snap[k] for k in ("vcs", "head", "branch", "files",
                                                                                 "truncated")}
        elif kind == "qa":
            rec["sha"] = qa_digest(data, stage, ctx)
            if not rec["sha"]:
                raise Refused("REFUSED: %s has no current evidence: register what was actually checked first (D "
                              "evidence add %s ... --qa %s); a check that did not run is reported as not run"
                              % (stage, did, "functional" if stage == "functional-qa" else "visual"))
        elif kind == "report":
            report_lines = readiness_lines(data, ctx)
            rec["sha"] = sha_bytes("\n".join(l for l in report_lines if not l.startswith("Generated "))
                                   .encode("utf-8"))
        if stage != "requirements":
            covers_list = covers if isinstance(covers, list) else \
                [c.strip() for c in (covers or "*").split(",") if c.strip()]
            if covers_list != ["*"]:
                bad = [c for c in covers_list if not REQ_ID.match(c)]
                if bad:
                    raise Refused("REFUSED: --covers takes requirement ids (R1,R2) or *")
                missing = [c for c in covers_list if c not in acc] if acc else []
                if missing:
                    raise Refused("REFUSED: --covers names %s, not in the approved requirements r%d"
                                  % (", ".join(missing), acc_v))
            rec["covers"] = covers_list or ["*"]
            rec["req_rev"], rec["req_items"] = acc_v, covered(acc, rec["covers"])
        rec["deps"] = {dep: token(data, dep) for dep in effective_deps(data, stage) if dep != "requirements"}
        if prev and prev["sha"] == rec["sha"] and prev.get("deps") == rec["deps"] \
                and prev.get("req_items") == rec.get("req_items") and res[stage]["status"] != "stale":
            print("UNCHANGED: %s v%d is current (%s); nothing recorded, reuse it" % (stage, prev["v"], prev["sha"][:12]))
            return 0
        if prev and res[stage]["status"] in ("complete", "draft") and not (reason or "").strip():
            raise Refused("REFUSED: %s v%d is %s and current: reuse it. A new version needs --reason (what changed, "
                          "or the user's words asking for it)" % (stage, prev["v"], res[stage]["status"]))
        if stage == "use-cases" and prev and latest(data, "implementation") and prev.get("req_rev") == acc_v \
                and prev["sha"] != rec["sha"]:
            user_words(user, "changing the use cases after implementation started without a new requirements "
                             "revision (expected behaviour is not redefined by the implementation)")
        if (origin or "").startswith("penpot:"):
            last = data.get("penpot_direction")
            if last and last != origin:
                user_words(user, "reversing the Penpot synchronization direction (%s after %s)" % (origin, last))
            data["penpot_direction"] = origin
        if kind in FILE_KINDS:
            rec["files"] = take_files(list(files or []) + ([brand] if brand else []), stage, folder, n)
        if kind == "report":
            report = folder / ("readiness-%d.md" % n)
            atomic_write(report, "\n".join(report_lines) + "\n")
            rec["report"] = report.as_posix()
        if user:
            rec["user"] = user
        if reason:
            rec["reason"] = reason
        data.setdefault("records", {}).setdefault(stage, []).append(rec)
        history(data, "record", stage=stage, v=n, sha=rec["sha"])
        save(folder, data)
    state = "draft: awaits the user's approval (D approve %s %s --go ... --sha %s)" % (did, stage, rec["sha"][:12]) \
        if needs_approval(data, stage) else "recorded"
    print("%s v%d %s | sha256 %s" % (stage, n, state, rec["sha"]))
    for line in notes:
        print("note: " + line)
    return 0


def cmd_approve(did, stage, go, sha):
    check_stage_names([stage])
    subj = APPROVAL_OF.get(stage, stage)
    folder, _ = load(did)
    ctx = Ctx()
    with Lock(folder):
        folder, data = load(did)
        if not needs_approval(data, subj):
            raise Refused("REFUSED: %s needs no approval in this delivery: work inside approved scope is not turned "
                          "into a question. If the user wants to approve it: D stages %s --add %s-approval --reason R"
                          % (subj, did, subj))
        v = latest(data, subj)
        if not v:
            raise Refused("REFUSED: %s has no version to approve" % subj)
        go = (go or "").strip()
        if not go:
            raise Refused("REFUSED: --go is the user's reply, word for word, after they saw this version")
        if not sha or len(sha) < 8 or not v["sha"].startswith(sha.lower()):
            raise Refused("REFUSED: --sha must be at least 8 characters of the version the user saw; the current is "
                          "%s v%d %s (D show %s %s)" % (subj, v["v"], v["sha"][:12], did, subj))
        shown = v.get("shown") or {}
        if shown.get("sha") != v["sha"] and not v.get("approval"):
            raise Refused("REFUSED: %s v%d was never shown: run D show %s %s, present that exact version to the "
                          "user, then record their reply" % (subj, v["v"], did, stage))
        if evaluate(data, ctx)[subj]["status"] == "stale":
            raise Refused("REFUSED: %s v%d is stale: record a current version, show it, then approve" % (subj, v["v"]))
        if go.strip().lower() == data["title"].strip().lower():
            raise Refused("REFUSED: the delivery's title is not an approval")
        if v.get("approval"):
            print("ALREADY APPROVED: %s v%d" % (subj, v["v"]))
            return 0
        v["approval"] = {"go": go, "at": now(), "sha": v["sha"]}
        history(data, "approve", stage=subj, v=v["v"], sha=v["sha"])
        save(folder, data)
    print("APPROVED: %s v%d (%s)" % (subj, v["v"], v["sha"][:12]))
    return 0


def cmd_check(did, stage):
    check_stage_names([stage])
    _, data = load(did)
    ctx = Ctx()
    res = evaluate(data, ctx)
    r = res[stage]
    if r["status"] == "complete":
        print("REUSE: %s v%s is complete and current; do not run it again" % (stage, r["version"]))
        return 0
    if r["status"] == "skipped":
        print("REUSE: %s is not a stage of this delivery; nothing to run" % stage)
        return 0
    waiting = [dep for dep in effective_deps(data, stage) if not dep_ready(data, res, dep)[0]]
    print("RUN: %s is %s%s%s" % (stage, r["status"], (" (" + r["reason"] + ")") if r["reason"] else "",
                                  ("; first: " + ", ".join(waiting)) if waiting else ""))
    return 1


def cmd_flag(did, stage, state, reason):
    check_stage_names([stage])
    folder, _ = load(did)
    with Lock(folder):
        folder, data = load(did)
        if stage not in data["stages"]:
            raise Refused("REFUSED: %s is not a stage of this delivery" % stage)
        if state:
            if not (reason or "").strip():
                raise Refused("REFUSED: --reason: why the stage waits, and what it needs")
            data.setdefault("flags", {})[stage] = {"state": state, "reason": reason, "at": now()}
        else:
            if stage not in (data.get("flags") or {}):
                print("%s is not deferred or blocked" % stage)
                return 0
            data["flags"].pop(stage)
        history(data, state or "resume", stage=stage, reason=reason or "")
        save(folder, data)
    print("%s: %s" % (stage, state or "resumed"))
    return 0


def cmd_priority(did, level, user):
    user = user_words(user, "a priority change")
    folder, _ = load(did)
    with Lock(folder):
        folder, data = load(did)
        data["priority"] = level
        history(data, "priority", level=level, user=user)
        save(folder, data)
    print("priority %s" % level)
    return 0


def cmd_next():
    items = all_deliveries()
    ctx = Ctx()
    shown = 0
    for data in sorted(items, key=lambda x: (x.get("priority") != "urgent", x["created"])):
        res = evaluate(data, ctx)
        for s in selected(data):
            r = res[s]
            if r["status"] in ("complete", "skipped"):
                continue
            if r["status"] in ("blocked", "deferred"):
                print("%s %s | %s | %s: %s" % (data["id"], data.get("priority"), s, r["status"], r["reason"]))
                continue
            if all(dep_ready(data, res, dep)[0] for dep in effective_deps(data, s)):
                print("%s %s | %s | %s%s" % (data["id"], data.get("priority"), s, r["status"],
                                             (": " + r["reason"]) if r["reason"] else ""))
                shown += 1
    if not shown:
        print("nothing ready")
    return 0


def cmd_brief(did, stage, cases_wanted):
    """The handoff: only the requirements, decisions and use cases a stage needs, by reference; never transcripts."""
    _, data = load(did)
    ctx = Ctx()
    res = evaluate(data, ctx)
    acc_v, acc_sha, acc = accepted_requirements(data)
    lines = ["# Delivery brief: %s (%s, profile %s)%s" % (data["id"], data["title"], data["profile"],
                                                         " for stage " + stage if stage else ""), ""]
    if acc_v:
        lines.append("## Approved requirements r%d (%s): the client's agreed scope" % (acc_v, acc_sha[:12]))
        rel = None
        if cases_wanted:
            rel = {r for uid in cases_wanted for r in (use_cases(data).get(uid) or {}).get("requirements", [])}
        for r in sorted(acc.values(), key=lambda x: int(x["id"][1:])):
            if rel is not None and r["id"] not in rel and r["kind"] in IN_SCOPE:
                continue
            label = {"stated": "stated by the client", "approved": "approved interpretation",
                     "assumption": "ASSUMPTION (not the client's decision)", "open": "OPEN QUESTION",
                     "recommendation": "optional recommendation", "out-of-scope": "OUT OF SCOPE"}[r["kind"]]
            lines.append("- %s [%s] %s (source: %s)" % (r["id"], label, short(r["text"], 300), short(r["source"], 120)))
            for a in r.get("accept") or []:
                lines.append("    accept: " + short(a, 240))
    else:
        lines.append("No approved requirements revision: the user's request is the requirement.")
    lines += ["", "## Approved design inputs (read only what the stage needs)"]
    for s in ("research", "ux", "ui"):
        v = latest(data, s)
        if v and res[s]["status"] in ("complete", "draft"):
            ok = "approved" if v.get("approval") else ("DRAFT, not approved" if needs_approval(data, s) else "recorded")
            for f in v.get("files") or []:
                lines.append("- %s v%d %s: %s" % (s, v["v"], ok, f.get("copy") or f["source"]))
            if v.get("brand"):
                lines.append("  brand rules: %d verified or approved, %d inferred (inferred are conventions, not rules)"
                             % (v["brand"]["verified"], v["brand"]["inferred"]))
    cases = use_cases(data)
    if cases:
        want = cases_wanted or [u for u, c in cases.items() if c.get("priority") == "must"][:10]
        lines += ["", "## Use cases (the expected behaviour; the implementation never redefines it)"]
        v = latest(data, "use-cases")
        for uid in want:
            c = cases.get(uid)
            if c:
                lines.append("- %s %s | %s | requirements %s | viewports %s" % (
                    uid, c["title"], c.get("priority"), ", ".join(c["requirements"]), short(c.get("viewports"), 80)))
        lines.append("  full text: %s" % ", ".join(f.get("copy") or f["source"] for f in v.get("files") or []))
        rest = [u for u in cases if u not in want]
        if rest:
            lines.append("  not in this brief: %s" % ", ".join(rest))
    stale = [s for s in selected(data) if res[s]["status"] == "stale"]
    if stale:
        lines += ["", "STALE stages (do not build on them without the Concierge): %s" % ", ".join(stale)]
    if data.get("matrix"):
        lines += ["", "Compatibility matrix: " + ", ".join(data["matrix"])]
    print("\n".join(lines))
    return 0


def cmd_validate(what, path, did):
    p = Path(path).expanduser()
    if not p.exists():
        raise Refused("REFUSED: %s does not exist" % p.as_posix())
    where_kind(p.resolve())
    text = read_text(p)
    acc = None
    if did and what == "use-cases":
        _, data = load(did)
        acc = accepted_requirements(data)[2] if "requirements" in data["stages"] else None
    parsed, problems, notes = {"requirements": parse_requirements, "brand": parse_brand}[what](text) \
        if what != "use-cases" else parse_use_cases(text, acc)
    for p in problems:
        print("PROBLEM: " + p)
    for n in notes:
        print("note: " + n)
    if problems:
        return 1
    if what == "requirements":
        counts = {}
        for r in parsed.values():
            counts[r["kind"]] = counts.get(r["kind"], 0) + 1
        print("OK: %d requirement(s): %s" % (len(parsed), ", ".join("%s %d" % kv for kv in sorted(counts.items()))))
    else:
        print("OK: %d %s" % (len(parsed), "use case(s)" if what == "use-cases" else "brand rule(s)"))
    return 0


CELL = re.compile(r"^([a-z0-9.+-]+)/(\d{2,5}x\d{2,5}|any)/(real-device|real-browser|simulated)(?:/([A-Za-z0-9_-]+))?$")


def cmd_matrix(did, cells, user):
    cells = [c.strip().lower() for c in cells or [] if c.strip()]
    bad = [c for c in cells if not CELL.match(c)]
    if bad:
        raise Refused("REFUSED: a cell is BROWSER/VIEWPORT/DEVICE[/ROLE], e.g. chromium/390x844/simulated or "
                      "safari/390x844/real-device; not: %s" % ", ".join(bad))
    cells = list(dict.fromkeys(cells))
    most = config()["max_matrix_cells"]
    if len(cells) > CEILING_MATRIX:
        raise Refused("REFUSED: at most %d cells: choose the combinations the delivery really needs" % CEILING_MATRIX)
    if len(cells) > most:
        user_words(user, "a matrix of more than %d cells (each cell is a browser session to run)" % most)
    folder, _ = load(did)
    with Lock(folder):
        folder, data = load(did)
        data["matrix"] = cells
        history(data, "matrix", cells=cells, user=user or "")
        save(folder, data)
    print("matrix: %d cell(s): %s" % (len(cells), ", ".join(cells) or "none"))
    sim = [c for c in cells if "/simulated" in c]
    if sim:
        print("note: %d simulated viewport(s): a simulation is not a physical-device check" % len(sim))
    return 0


def cmd_evidence_add(did, a):
    p = Path(a.file).expanduser()
    p = (p if p.is_absolute() else Path.cwd() / p).resolve()
    if not p.is_file():
        raise Refused("REFUSED: %s is not a file: evidence is a real file that was captured or produced" % p.as_posix())
    loc = where_kind(p)
    if a.kind not in EVIDENCE_KINDS or a.status not in EVIDENCE_STATUS:
        raise Refused("REFUSED: --kind %s; --status %s" % ("|".join(EVIDENCE_KINDS), "|".join(EVIDENCE_STATUS)))
    illustrative = a.kind == "illustrative"
    if illustrative and a.status != "not-applicable":
        raise Refused("REFUSED: an illustrative mockup proves nothing: --status not-applicable")
    if a.status in ("passed", "failed") and not (a.use_case or a.requirement):
        raise Refused("REFUSED: a %s result names the use case (--use-case) or requirement it shows" % a.status)
    if a.status == "passed" and p.stat().st_size == 0:
        raise Refused("REFUSED: an empty file shows nothing")
    if a.device == "real-device" and not (a.env or "").strip():
        raise Refused("REFUSED: a real-device check names the device and system (--env)")
    folder, _ = load(did)
    ctx = Ctx()
    with Lock(folder):
        folder, data = load(did)
        cases = use_cases(data)
        for uid in a.use_case or []:
            if cases and uid not in cases:
                raise Refused("REFUSED: %s is not a use case of this delivery (current use cases: %s)"
                              % (uid, ", ".join(cases)))
        if a.cell:
            if not data.get("matrix"):
                raise Refused("REFUSED: no compatibility matrix: D matrix %s --cell ... first" % did)
            if a.cell.lower() not in data["matrix"]:
                raise Refused("REFUSED: %s is not a matrix cell (%s)" % (a.cell, ", ".join(data["matrix"])))
        n = 1 + max([int(e["id"][1:]) for e in data.get("evidence") or []] or [0])
        e = {"id": "E%d" % n, "kind": a.kind, "status": a.status,
             "path": p.as_posix() if loc == "runtime" else p.relative_to(project_root().resolve()).as_posix(),
             "location": loc, "sha256": file_sha(p), "bytes": p.stat().st_size, "source": a.source,
             "env": a.env or "", "browser": a.browser or "", "viewport": a.viewport or "",
             "device": a.device or "none", "cell": (a.cell or "").lower(),
             "captured_at": a.captured_at or "not available", "qa": a.qa or "",
             "use_cases": a.use_case or [], "requirements": a.requirement or [],
             "uc_hashes": {u: cases[u]["hash"] for u in a.use_case or [] if u in cases},
             "limitation": a.limitation or "", "redaction": a.redaction or "not stated",
             "registered_at": now(), "verification": {"state": "unverified"}}
        if a.kind in BUILD_BOUND:
            snap = ctx.snapshot()
            e["snapshot"], e["head"] = snap["digest"], snap.get("head")
        e["req_rev"] = accepted_requirements(data)[0]
        data.setdefault("evidence", []).append(e)
        history(data, "evidence", id=e["id"], sha=e["sha256"])
        save(folder, data)
    print("evidence %s | %s | %s | sha256 %s | %s" % (e["id"], e["kind"], e["status"], e["sha256"][:12],
                                                     "unverified until the Judge or the user checks it"))
    if loc == "project":
        print("note: the file stays in the project; AgentCore never commits it. Generated evidence belongs in the "
              "runtime (D where %s)" % did)
    if e["device"] == "simulated":
        print("note: simulated viewport: not a physical-device check")
    return 0


def cmd_evidence_list(did):
    _, data = load(did)
    ctx = Ctx()
    for e in data.get("evidence") or []:
        print("%s | %s | %s | %s | %s | %s %s %s | %s | %s" % (
            e["id"], e["kind"], e["status"], evidence_state(data, e, ctx), e["verification"]["state"],
            e.get("browser") or "-", e.get("viewport") or "-", e.get("device"), ",".join(e.get("use_cases") or []) or "-",
            e["path"]))
    if not data.get("evidence"):
        print("no evidence")
    return 0


def cmd_evidence_verify(did, eid, by):
    if not (by or "").strip():
        raise Refused("REFUSED: --by: who checked it (a Judge-approved task id, or the user's words)")
    folder, _ = load(did)
    ctx = Ctx()
    with Lock(folder):
        folder, data = load(did)
        e = next((x for x in data.get("evidence") or [] if x["id"] == eid), None)
        if e is None:
            raise Refused("REFUSED: no evidence %s" % eid)
        st = evidence_state(data, e, ctx)
        if st != "current":
            raise Refused("REFUSED: %s is %s: only current evidence is verified" % (eid, st))
        e["verification"] = {"state": "verified", "by": by, "at": now(), "sha256": e["sha256"]}
        history(data, "evidence-verified", id=eid, by=by)
        save(folder, data)
    print("evidence %s verified by %s" % (eid, by))
    return 0


def readiness_lines(data, ctx):
    res = evaluate(data, ctx)
    acc_v, acc_sha, acc = accepted_requirements(data)
    sel = selected(data)
    open_stages = [s for s in sel if res[s]["status"] != "complete" and s != "demo-freeze"]
    lines = ["# Delivery readiness: %s (%s)" % (data["title"], data["id"]), "",
             "Generated %s from the delivery record (facts the script checked; not a quality judgement)." % now(), "",
             "- Development: %s" % ("complete for every selected stage" if not open_stages else
                                    "IN PROGRESS: " + ", ".join("%s %s" % (s, res[s]["status"]) for s in open_stages)),
             "- Customer acceptance: not recorded (AgentCore records the user's stage approvals, not the client's "
             "acceptance)",
             "- Production release: not assessed (passing tests alone never make a product production-ready)", ""]
    lines.append("## Approved requirements")
    if acc_v:
        by_kind = {}
        for r in acc.values():
            by_kind.setdefault(r["kind"], []).append(r["id"])
        lines.append("r%d (%s): %s" % (acc_v, acc_sha[:12], "; ".join("%s: %s" % (k, ", ".join(v))
                                                                       for k, v in sorted(by_kind.items()))))
        lines.append("Approved delivery scope: %s" % (", ".join(r["id"] for r in acc.values()
                                                                if r["kind"] in ("stated", "approved")) or "none"))
        assumed = [r["id"] for r in acc.values() if r["kind"] == "assumption"]
        if assumed:
            lines.append("Built on assumptions (not the client's decisions): " + ", ".join(assumed))
        out = [r for r in acc.values() if r["kind"] == "out-of-scope"]
        if out:
            lines.append("Out of scope: " + "; ".join("%s %s" % (r["id"], short(r["text"], 80)) for r in out))
    else:
        lines.append("none recorded: the user's request is the requirement")
    lines += ["", "## Stages"] + ["- %s: %s%s" % (s, res[s]["status"], (" - " + res[s]["reason"]) if res[s]["reason"]
                                                  else "") for s in sel]
    cases = use_cases(data)
    fq, vq = qa_status(data, ctx, "functional"), qa_status(data, ctx, "visual")
    if cases:
        lines += ["", "## Use cases (functional | visual)"]
        for uid, c in cases.items():
            lines.append("- %s %s [%s]: %s | %s" % (uid, short(c["title"], 60), c.get("priority") or "-",
                                                    fq.get(uid, "not-run"), vq.get(uid, "not-run")))
    for label, st in (("Functional QA", fq), ("Visual QA", vq)):
        counts = {}
        for v in st.values():
            counts[v] = counts.get(v, 0) + 1
        lines.append("%s: %s" % (label, ", ".join("%s %d" % kv for kv in sorted(counts.items())) or "no use cases"))
    ev = data.get("evidence") or []
    states = {e["id"]: evidence_state(data, e, ctx) for e in ev}
    lines += ["", "## Evidence (hash, state, environment)"]
    for e in ev:
        lines.append("- %s | %s | %s | %s | %s | %s %s %s | captured %s | %s | %s" % (
            e["id"], e["kind"], e["status"], states[e["id"]], e["verification"]["state"], e.get("browser") or "-",
            e.get("viewport") or "-", e.get("device"), e.get("captured_at"), e["sha256"][:12], e["path"]))
        if e.get("limitation"):
            lines.append("    limitation: " + short(e["limitation"], 160))
    if not ev:
        lines.append("none")
    sim = [e["id"] for e in ev if e.get("device") == "simulated"]
    if sim:
        lines.append("Simulated viewports (not physical devices): " + ", ".join(sim))
    if data.get("matrix"):
        hit = {e.get("cell") for e in ev if e.get("cell") and states[e["id"]] == "current"}
        lines.append("Matrix: %d of %d cell(s) with current evidence; untested: %s" % (
            len(hit & set(data["matrix"])), len(data["matrix"]),
            ", ".join(c for c in data["matrix"] if c not in hit) or "none"))
    defects = [e for e in ev if e["status"] == "failed" and states[e["id"]] == "current"]
    lines += ["", "## Known defects"] + (["- %s (%s): %s" % (e["id"], ",".join(e.get("use_cases") or []) or "-",
                                                             e.get("limitation") or e["path"]) for e in defects] or
                                         ["none recorded"])
    untested = [u for u in cases if fq.get(u) == "not-run" and vq.get(u) == "not-run"]
    lines += ["", "## Untested scenarios", ", ".join(untested) or "none"]
    blocking = ["%s %s: %s" % (s, res[s]["status"], res[s]["reason"]) for s in sel
                if res[s]["status"] in ("stale", "blocked")]
    blocking += ["evidence %s is %s" % (k, v) for k, v in states.items() if v in ("missing", "changed")]
    blocking += ["%s is an open question" % r["id"] for r in acc.values() if r["kind"] == "open"]
    blocking += ["%s is blocked" % u for u in cases if "blocked" in (fq.get(u), vq.get(u))]
    lines += ["", "## Blocking issues"] + (["- " + b for b in blocking] or ["none"])
    recs = [r for r in acc.values() if r["kind"] == "recommendation"]
    lines += ["", "## Optional recommendations"] + (["- %s %s" % (r["id"], short(r["text"], 120)) for r in recs] or
                                                    ["none"])
    fr = data.get("freeze") or {}
    if fr.get("active"):
        mism = freeze_mismatches(data, ctx)
        lines += ["", "## Demo freeze (a recorded freeze: Git, branches and deployments are not locked)",
                  "recorded %s on %s at %s: %s" % (fr["at"], fr.get("branch"), (fr.get("head") or "no git")[:12],
                                                   "snapshot matches" if not mism else "MISMATCH: " + "; ".join(mism))]
    return lines


def cmd_readiness(did):
    _, data = load(did)
    print("\n".join(readiness_lines(data, Ctx())))
    return 0


def cmd_freeze(did, scope, user, build, defects):
    user = user_words(user, "a demo code freeze (only when the user asks for one)")
    if not (scope or "").strip():
        raise Refused("REFUSED: --scope: what the freeze covers (the demo, the screens, the build)")
    folder, _ = load(did)
    ctx = Ctx()
    with Lock(folder):
        folder, data = load(did)
        if (data.get("freeze") or {}).get("active"):
            raise Refused("REFUSED: a freeze is already recorded (%s); D unfreeze first" % data["freeze"]["at"])
        if "demo-freeze" not in data["stages"]:
            data["stages"] = [s for s in ORDER if s in data["stages"] or s == "demo-freeze"]
        res = evaluate(data, ctx)
        for dep in effective_deps(data, "demo-freeze"):
            ok, why = dep_ready(data, res, dep)
            if not ok:
                raise Refused("DEPENDS: a demo freeze keeps a tested version: %s first (%s)" % (dep, why))
        snap = project_snapshot(with_files=True)
        info = rt.identity()
        n = len(versions(data, "demo-freeze")) + 1
        files_path = folder / ("freeze-%d.files.json" % n)
        atomic_write(files_path, json.dumps(snap.pop("file_hashes"), indent=0) + "\n")
        ev = [e["id"] for e in data.get("evidence") or [] if evidence_state(data, e, ctx) == "current"]
        known = [e["id"] for e in data.get("evidence") or [] if e["status"] == "failed"
                 and evidence_state(data, e, ctx) == "current"]
        fr = {"active": True, "at": now(), "user": user, "scope": scope, "build": build or "",
              "project_key": info["project_key"], "project_path": info["project_path"].as_posix(),
              "worktree_key": info["worktree_key"], "worktree_path": info["worktree_path"].as_posix(),
              "branch": snap.get("branch"), "head": snap.get("head"), "vcs": snap["vcs"], "digest": snap["digest"],
              "files": snap["files"], "files_path": files_path.as_posix(),
              "requirements": accepted_requirements(data)[0], "evidence": ev,
              "known_defects": known + [d for d in defects or [] if d.strip()]}
        data["freeze"] = fr
        sha = sha_bytes(json.dumps(fr, sort_keys=True).encode("utf-8"))
        data.setdefault("records", {}).setdefault("demo-freeze", []).append(
            {"v": n, "at": fr["at"], "sha": sha, "deps": {d: token(data, d) for d in effective_deps(data, "demo-freeze")
                                                          if d != "requirements"}, "user": user})
        history(data, "freeze", sha=sha, user=user)
        save(folder, data)
    print("FREEZE RECORDED (a ledger-level record: Git, branches and deployments are not locked): %s at %s, %d "
          "file(s), requirements r%d, evidence %s" % (fr.get("branch") or "no git", (fr.get("head") or "-")[:12],
                                                      fr["files"], fr["requirements"], ", ".join(ev) or "none"))
    return 0


def cmd_freeze_check(did):
    _, data = load(did)
    fr = data.get("freeze") or {}
    if not fr.get("active"):
        print("NO FREEZE recorded for %s" % did)
        return 0
    mism = freeze_mismatches(data, Ctx())
    if mism:
        print("MISMATCH: the evidence no longer describes this version; earlier verification is not valid for it:")
        for m in mism:
            print("  - " + m)
        return 1
    print("FROZEN SNAPSHOT MATCHES (recorded %s; a record, not a technical lock)" % fr["at"])
    return 0


def cmd_unfreeze(did, user, reason):
    user = user_words(user, "an unfreeze")
    if not (reason or "").strip():
        raise Refused("REFUSED: --reason: why the freeze ends")
    folder, _ = load(did)
    with Lock(folder):
        folder, data = load(did)
        fr = data.get("freeze") or {}
        if not fr.get("active"):
            raise Refused("REFUSED: no freeze is recorded")
        fr["active"] = False
        fr["released"] = {"at": now(), "user": user, "reason": reason}
        data.setdefault("freezes", []).append(dict(fr))
        history(data, "unfreeze", user=user, reason=reason)
        save(folder, data)
    print("UNFROZEN: the freeze record is kept in the delivery's history")
    return 0


def cmd_research_add(category, source, finding, limitation, days):
    cfg = config()
    days = days or cfg["research_review_days"]
    category = re.sub(r"[^a-z0-9-]+", "-", (category or "").lower()).strip("-")
    if not category or not (source or "").strip() or not (finding or "").strip():
        raise Refused("REFUSED: --category, --source and --finding are required")
    text = finding.strip() + ((" Limitations: " + limitation.strip()) if limitation else "")
    review = (today() + dt.timedelta(days=max(1, min(days, 730)))).isoformat()
    try:
        cid, recorded = rt.learn_add("research", text, source=source, tags="research,%s" % category,
                                     scope="product category: " + category, review_after=review)
    except ValueError as e:
        raise Refused(str(e))
    print("research %s %s (category %s, review after %s); indexed by the knowledge engine as a learning candidate"
          % (cid, "recorded" if recorded else "already recorded from this source", category, review))
    return 0


def cmd_research_find(category):
    category = re.sub(r"[^a-z0-9-]+", "-", (category or "").lower()).strip("-")
    items = [c for c in rt.learn_list(include_closed=False).values()
             if c.get("kind") == "research" and category in (c.get("tags") or [])]
    if not items:
        print("NO RESEARCH for %s: research only if the task needs it" % category)
        return 0
    for c in sorted(items, key=lambda x: x.get("first") or ""):
        due = c.get("review_after") or ""
        fresh = "current" if due and due >= today().isoformat() else "REVIEW DUE"
        print("%s | %s | researched %s | review after %s | %s | %s" % (c["id"], fresh, (c.get("first") or "")[:10],
                                                                     due or "-", ", ".join(c["sources"]),
                                                                     short(c["text"], 200)))
    return 0


def cmd_where(did):
    if did:
        folder, _ = load(did)
        print(json.dumps({"delivery": folder.as_posix(), "work": (folder / "work").as_posix()}, indent=1))
    else:
        print(json.dumps({"deliveries": base_dir().as_posix()}, indent=1))
    return 0


# ---------- for the task ledger ----------

REF_RE = re.compile(r"^(\d{8}-\d{6}-[0-9a-f]{8}):([a-z-]+)$")


def ledger_binding(ref):
    """For tasks.py add-task --delivery DID:STAGE: the binding to record, or Refused."""
    m = REF_RE.match(ref or "")
    if not m:
        raise Refused("REFUSED: --delivery is DID:STAGE (D list shows the ids; stages: %s)" % ", ".join(ORDER))
    _, data = load(m.group(1))
    stage = m.group(2)
    if stage not in data["stages"] or KIND.get(stage) == "approval":
        raise Refused("REFUSED: %s is not a work stage of delivery %s (%s)" % (stage, m.group(1),
                                                                              ", ".join(data["stages"])))
    v, sha, _ = accepted_requirements(data)
    return {"delivery": m.group(1), "stage": stage, "requirements": v, "requirements_sha": sha}


def ledger_facts(binding):
    """Lines for the Judge's review package and findings for the audit, from the delivery record."""
    try:
        _, data = load(binding["delivery"])
    except Refused as e:
        return ["- the delivery record is not available: %s" % e], ["delivery %s is not available" %
                                                                    binding.get("delivery")]
    ctx = Ctx()
    res = evaluate(data, ctx)
    acc_v, acc_sha, acc = accepted_requirements(data)
    findings = []
    changed = acc_v != binding.get("requirements")
    if changed:
        findings.append("delivery %s: the task was planned on requirements r%s; r%d is approved now"
                        % (data["id"], binding.get("requirements"), acc_v))
    lines = ["- delivery %s (%s), profile %s, stage %s: %s" % (data["id"], data["title"], data["profile"],
                                                              binding["stage"], res[binding["stage"]]["status"]),
             "- approved requirements: r%d%s%s" % (acc_v, " (%s)" % acc_sha[:12] if acc_sha else "",
                                                   " - CHANGED since the task was planned on r%s" %
                                                   binding.get("requirements") if changed else "")]
    for s in selected(data):
        if res[s]["status"] in ("stale", "blocked", "draft"):
            lines.append("- stage %s is %s: %s" % (s, res[s]["status"], res[s]["reason"]))
    cases = use_cases(data)
    if cases:
        fq, vq = qa_status(data, ctx, "functional"), qa_status(data, ctx, "visual")
        lines.append("- use cases (functional | visual): " + "; ".join(
            "%s %s|%s" % (u, fq[u], vq[u]) for u in list(cases)[:30]))
        v = latest(data, "use-cases")
        lines.append("- use-case file: %s" % ", ".join(f.get("copy") or f["source"] for f in v.get("files") or []))
    for e in (data.get("evidence") or [])[:40]:
        st = evidence_state(data, e, ctx)
        lines.append("- evidence %s | %s | %s | %s | %s %s %s | sha256 %s | %s%s" % (
            e["id"], e["kind"], e["status"], st, e.get("browser") or "-", e.get("viewport") or "-", e.get("device"),
            e["sha256"][:12], Path(e["path"]).as_posix() if e["location"] == "runtime" else e["path"],
            " (illustrative: proves nothing)" if st == "illustrative" else ""))
    fr = data.get("freeze") or {}
    if fr.get("active"):
        mism = freeze_mismatches(data, ctx)
        lines.append("- demo freeze recorded %s: %s" % (fr["at"], "snapshot matches" if not mism else
                                                         "MISMATCH: " + "; ".join(mism)))
        if mism:
            findings.append("delivery %s: the recorded demo freeze no longer matches: %s" % (data["id"], mism[0]))
    return lines, findings


# ---------- main ----------

def main(argv=None):
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8")
        except (AttributeError, ValueError):
            pass
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest="cmd", required=True)
    p = sp.add_parser("profile")
    p.add_argument("--text", required=True)
    p = sp.add_parser("new")
    p.add_argument("--title", required=True)
    p.add_argument("--profile", required=True, choices=sorted(PROFILES))
    p.add_argument("--add", action="append", default=[])
    p.add_argument("--skip", action="append", default=[])
    p.add_argument("--reason")
    p.add_argument("--user")
    sp.add_parser("list")
    sp.add_parser("next")
    p = sp.add_parser("status")
    p.add_argument("did")
    p.add_argument("--json", action="store_true")
    p = sp.add_parser("show")
    p.add_argument("did")
    p.add_argument("stage", nargs="?")
    p = sp.add_parser("stages")
    p.add_argument("did")
    p.add_argument("--add", action="append", default=[])
    p.add_argument("--skip", action="append", default=[])
    p.add_argument("--reason")
    p = sp.add_parser("record")
    p.add_argument("did")
    p.add_argument("stage")
    p.add_argument("--file", action="append")
    p.add_argument("--brand")
    p.add_argument("--covers")
    p.add_argument("--note")
    p.add_argument("--origin", choices=("local", "penpot:design-to-code", "penpot:code-to-design", "penpot:audit"))
    p.add_argument("--reason")
    p.add_argument("--user")
    p = sp.add_parser("approve")
    p.add_argument("did")
    p.add_argument("stage")
    p.add_argument("--go", required=True)
    p.add_argument("--sha", required=True)
    p = sp.add_parser("check")
    p.add_argument("did")
    p.add_argument("stage")
    for name in ("defer", "block"):
        p = sp.add_parser(name)
        p.add_argument("did")
        p.add_argument("stage")
        p.add_argument("--reason", required=True)
    p = sp.add_parser("resume")
    p.add_argument("did")
    p.add_argument("stage")
    p = sp.add_parser("priority")
    p.add_argument("did")
    p.add_argument("level", choices=("urgent", "normal"))
    p.add_argument("--user", required=True)
    p = sp.add_parser("brief")
    p.add_argument("did")
    p.add_argument("--stage")
    p.add_argument("--use-case", action="append", default=[])
    p = sp.add_parser("validate")
    p.add_argument("what", choices=("requirements", "use-cases", "brand"))
    p.add_argument("file")
    p.add_argument("--delivery")
    p = sp.add_parser("matrix")
    p.add_argument("did")
    p.add_argument("--cell", action="append", default=[])
    p.add_argument("--user")
    ev = sp.add_parser("evidence").add_subparsers(dest="ev", required=True)
    p = ev.add_parser("add")
    p.add_argument("did")
    p.add_argument("--file", required=True)
    p.add_argument("--kind", required=True, choices=EVIDENCE_KINDS)
    p.add_argument("--status", required=True, choices=EVIDENCE_STATUS)
    p.add_argument("--source", required=True, choices=SOURCES)
    p.add_argument("--qa", choices=("functional", "visual"))
    p.add_argument("--use-case", action="append")
    p.add_argument("--requirement", action="append")
    p.add_argument("--env")
    p.add_argument("--browser")
    p.add_argument("--viewport")
    p.add_argument("--device", choices=DEVICES)
    p.add_argument("--cell")
    p.add_argument("--captured-at")
    p.add_argument("--limitation")
    p.add_argument("--redaction", choices=("done", "not-needed"))
    p = ev.add_parser("list")
    p.add_argument("did")
    p = ev.add_parser("verify")
    p.add_argument("did")
    p.add_argument("eid")
    p.add_argument("--by", required=True)
    p = sp.add_parser("readiness")
    p.add_argument("did")
    p = sp.add_parser("freeze")
    p.add_argument("did")
    p.add_argument("--scope", required=True)
    p.add_argument("--user", required=True)
    p.add_argument("--build")
    p.add_argument("--defect", action="append")
    p = sp.add_parser("freeze-check")
    p.add_argument("did")
    p = sp.add_parser("unfreeze")
    p.add_argument("did")
    p.add_argument("--user", required=True)
    p.add_argument("--reason", required=True)
    rs = sp.add_parser("research").add_subparsers(dest="rs", required=True)
    p = rs.add_parser("add")
    p.add_argument("--category", required=True)
    p.add_argument("--source", required=True)
    p.add_argument("--finding", required=True)
    p.add_argument("--limitation")
    p.add_argument("--review-days", type=int)
    p = rs.add_parser("find")
    p.add_argument("--category", required=True)
    p = sp.add_parser("where")
    p.add_argument("did", nargs="?")
    a = ap.parse_args(argv)
    try:
        c = a.cmd
        if c == "profile":
            return cmd_profile(a.text)
        if c == "new":
            return cmd_new(a.title, a.profile, a.add, a.skip, a.reason, a.user)
        if c == "list":
            return cmd_list()
        if c == "next":
            return cmd_next()
        if c == "status":
            return cmd_status(a.did, a.json)
        if c == "show":
            return cmd_show(a.did, a.stage)
        if c == "stages":
            return cmd_stages(a.did, a.add, a.skip, a.reason)
        if c == "record":
            return cmd_record(a.did, a.stage, a.file, a.brand, a.covers, a.note, a.origin, a.reason, a.user)
        if c == "approve":
            return cmd_approve(a.did, a.stage, a.go, a.sha)
        if c == "check":
            return cmd_check(a.did, a.stage)
        if c in ("defer", "block"):
            return cmd_flag(a.did, a.stage, {"defer": "deferred", "block": "blocked"}[c], a.reason)
        if c == "resume":
            return cmd_flag(a.did, a.stage, None, None)
        if c == "priority":
            return cmd_priority(a.did, a.level, a.user)
        if c == "brief":
            return cmd_brief(a.did, a.stage, a.use_case)
        if c == "validate":
            return cmd_validate(a.what, a.file, a.delivery)
        if c == "matrix":
            return cmd_matrix(a.did, a.cell, a.user)
        if c == "evidence":
            if a.ev == "add":
                return cmd_evidence_add(a.did, a)
            if a.ev == "list":
                return cmd_evidence_list(a.did)
            return cmd_evidence_verify(a.did, a.eid, a.by)
        if c == "readiness":
            return cmd_readiness(a.did)
        if c == "freeze":
            return cmd_freeze(a.did, a.scope, a.user, a.build, a.defect)
        if c == "freeze-check":
            return cmd_freeze_check(a.did)
        if c == "unfreeze":
            return cmd_unfreeze(a.did, a.user, a.reason)
        if c == "research":
            return cmd_research_add(a.category, a.source, a.finding, a.limitation, a.review_days) if a.rs == "add" \
                else cmd_research_find(a.category)
        return cmd_where(a.did)
    except (Refused, PlaceError) as e:
        print(str(e), file=sys.stderr)
        return 1
    except OSError as e:
        print("ERROR: %s" % e, file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
