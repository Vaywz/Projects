#!/usr/bin/env python3
"""The AgentCore runtime directory: where the plugin keeps runtime state, outside every working repository.

Runtime state (Concierge ledgers, snapshots, evidence, Observer verdicts, payloads and reviews, outbound
evidence, quarantined downloads) and the user's own local_env.md live in one user-level folder, never in
a project, never under a .claude folder and never in the plugin's folder. Working projects need no
.gitignore or .git/info/exclude entry for it.

Runtime root (first that applies):
  AGENTCORE_RUNTIME_DIR          an absolute path, if set
  Windows                        %LOCALAPPDATA%\\AgentCore
  macOS, Linux and other POSIX   ${XDG_STATE_HOME:-~/.local/state}/AgentCore

Earlier runtime state: before the plugin was renamed AgentCore (agent-core) it was hitexis-hive-mind,
whose runtime root was %LOCALAPPDATA%\\HITEXIS\\hive-mind on Windows,
${XDG_STATE_HOME:-~/.local/state}/hitexis/hive-mind elsewhere, or an absolute HITEXIS_RUNTIME_DIR.
This module never creates, writes, moves or deletes that folder. `where` lists it under
legacy_runtime_roots and a new session mentions it once on stderr; to keep working with that state in
place, set AGENTCORE_RUNTIME_DIR to it.

Layout:
  <root>/projects/<project-key>/project.json             the canonical project path
  <root>/projects/<project-key>/local_env.md             this user's personal and machine notes (optional)
  <root>/projects/<project-key>/learning/candidates.jsonl  learning candidates for this project (append-only)
  <root>/projects/<project-key>/knowledge/state.jsonl      knowledge lifecycle decisions and relations (append-only)
  <root>/projects/<project-key>/core-proposals/            generalised drafts for the core's maintainers (never sent)
  <root>/projects/<project-key>/worktrees/<worktree-key>/knowledge/  profile.json and index.sqlite (rebuildable)
  <root>/config.json                                      optional: the user's budget defaults per mode
  <root>/projects/<project-key>/worktrees/<worktree-key>/worktree.json
  <root>/projects/<project-key>/worktrees/<worktree-key>/sessions/<session-id>/session.json ...
  <root>/projects/<project-key>/worktrees/<worktree-key>/delivery/<delivery-id>/  product deliveries
                                                          (lib/agentcore_delivery.py)

A project is a git repository, identified by its common git directory (shared by all its worktrees),
or a folder without git. A worktree is the checkout the session runs in. Keys are a readable name plus
a sha256 prefix of the canonical path. Session ids are <date>-<time>-<8 random hex digits>.

  python3 -I -B <plugin>/lib/agentcore_runtime.py where          JSON: root, project, worktree, local_env,
                                                                legacy_runtime_roots
  python3 -I -B <plugin>/lib/agentcore_runtime.py new-session --kind outbound|inbound
                                                                makes a session folder; prints its path
  python3 -I -B <plugin>/lib/agentcore_runtime.py learn add --kind KIND --text TEXT [--source S] [--scope S]
                [--usefulness U] [--tags A,B] [--verified-by EVIDENCE] [--review-after YYYY-MM-DD]
                                                                records a learning candidate for this project
                                                                (deduplicated; a repeat from the same source adds nothing)
  python3 -I -B <plugin>/lib/agentcore_runtime.py learn list [--all]
                                                                open and verified candidates, grouped, with how often
                                                                each was seen
  python3 -I -B <plugin>/lib/agentcore_runtime.py learn mark ID --status verified|adopted|rejected|deferred [--note N]
                                                                verified needs the evidence in --note; adopted, rejected
                                                                and deferred close it after managing-skills decided

Learning candidates are what a session noticed that might improve this project's own skills, rules or CLAUDE.md
(a repeated workflow, a recurring bug, a repeated correction, a missing or outdated instruction, an overlap, a
verified solution, a decision, a repeated configuration problem). Each carries its provenance (source), scope,
verification status and why it would help again. They stay in the runtime directory, per project: never in the
repository, never shared with another project and never sent to the plugin's maintainers. managing-skills reviews them
in batches; lib/agentcore_knowledge.py indexes them with the project's own skills, rules and decision records.
Run from the project (any folder inside it). Standard library only.
"""
import datetime as dt
import hashlib
import json
import os
import re
import secrets
import stat
import subprocess
import sys
import tempfile
import time
from pathlib import Path

PLUGIN_ROOT = Path(__file__).resolve().parents[1]  # <plugin>/lib/agentcore_runtime.py
ENV_ROOT = "AGENTCORE_RUNTIME_DIR"
# The plugin's earlier name (hitexis-hive-mind): its runtime root is only ever reported, never written.
LEGACY_ENV_ROOT = "HITEXIS_RUNTIME_DIR"
SESSION_ID = re.compile(r"^\d{8}-\d{6}-[0-9a-f]{8}$")
KINDS = ("concierge", "outbound", "inbound")


class PlaceError(Exception):
    """A path that runtime state must not use."""


def now():
    return dt.datetime.now().astimezone().isoformat(timespec="seconds")


def plugin_version():
    try:
        return json.loads((PLUGIN_ROOT / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8")).get("version")
    except (OSError, ValueError):
        return None


# ---------- the runtime root ----------

def _state_base():
    if os.name == "nt":
        return Path(os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local"))
    return Path(os.environ.get("XDG_STATE_HOME") or str(Path.home() / ".local" / "state"))


def default_root():
    return _state_base() / "AgentCore"


def legacy_roots(current=None):
    """Existing runtime folders of the plugin's earlier name, other than the current root. Read-only:
    reported so that their state stays in sight; never created, written, moved or deleted."""
    candidates = []
    raw = os.environ.get(LEGACY_ENV_ROOT, "").strip()
    if raw:
        candidates.append(Path(raw).expanduser())
    legacy = ("HITEXIS", "hive-mind") if os.name == "nt" else ("hitexis", "hive-mind")
    candidates.append(_state_base().joinpath(*legacy))
    found = []
    for c in candidates:
        try:
            if not c.is_absolute() or not c.is_dir():
                continue
            c = c.resolve()
        except OSError:
            continue
        if c != current and c not in found:
            found.append(c)
    return found


_LEGACY_NOTED = []


def note_legacy(root):
    """One line on stderr, once per process, when earlier runtime state exists beside the current root."""
    if _LEGACY_NOTED:
        return
    _LEGACY_NOTED.append(True)
    for old in legacy_roots(root):
        print("note: runtime state from the plugin's earlier name (hitexis-hive-mind) is in %s and is left "
              "untouched; to keep using it, set %s to that folder (README: 'Upgrading from "
              "hitexis-hive-mind')" % (old.as_posix(), ENV_ROOT), file=sys.stderr)


def runtime_root():
    raw = os.environ.get(ENV_ROOT, "").strip()
    root = Path(raw).expanduser() if raw else default_root()
    if not root.is_absolute():
        raise PlaceError("REFUSED: %s must be an absolute path (it is %r)" % (ENV_ROOT, raw))
    root = root.resolve()
    if ".claude" in root.parts:
        raise PlaceError("REFUSED: the AgentCore runtime directory %s is under a .claude folder; set %s elsewhere"
                         % (root.as_posix(), ENV_ROOT))
    if root == PLUGIN_ROOT or PLUGIN_ROOT in root.parents:
        raise PlaceError("REFUSED: the AgentCore runtime directory %s is inside the plugin's folder; set %s elsewhere"
                         % (root.as_posix(), ENV_ROOT))
    return root


# ---------- project and worktree identity ----------

def _git(cwd, *args):
    try:
        r = subprocess.run(["git", "-c", "core.fsmonitor=false", "-C", str(cwd)] + list(args),
                           capture_output=True, timeout=30)
    except (OSError, subprocess.SubprocessError):
        return None
    if r.returncode != 0:
        return None
    return r.stdout.decode("utf-8", "replace").strip() or None


def _from_dotgit(start):
    """Without a git command: the nearest folder upwards holding .git (a folder, or a worktree's file)."""
    for d in [start] + list(start.parents):
        dotgit = d / ".git"
        if dotgit.is_dir():
            return d, dotgit
        if dotgit.is_file():
            try:
                line = dotgit.read_text(encoding="utf-8", errors="replace").strip()
            except OSError:
                return d, dotgit
            gitdir = Path(line[len("gitdir:"):].strip()) if line.startswith("gitdir:") else dotgit
            gitdir = gitdir if gitdir.is_absolute() else (d / gitdir)
            common = gitdir
            try:
                c = (gitdir / "commondir").read_text(encoding="utf-8").strip()
                common = Path(c) if Path(c).is_absolute() else gitdir / c
            except OSError:
                pass
            return d, common
    return None, None


def canonical(path):
    """The comparable form of a path: resolved, forward slashes; case-folded on Windows."""
    text = Path(path).resolve().as_posix()
    return text.casefold() if os.name == "nt" else text


def _key(name, path):
    slug = re.sub(r"[^a-z0-9]+", "-", (name or "").lower()).strip("-")[:40] or "root"
    return "%s-%s" % (slug, hashlib.sha256(canonical(path).encode("utf-8")).hexdigest()[:16])


_IDENTITY = {}


def identity(cwd=None):
    """Where this session runs: the project (repository or folder), the worktree, and their keys."""
    here = Path(cwd or os.getcwd()).resolve()
    if here in _IDENTITY:
        return _IDENTITY[here]
    top = _git(here, "rev-parse", "--show-toplevel")
    common = _git(here, "rev-parse", "--git-common-dir") if top else None
    if top and common:
        worktree = Path(top).resolve()
        common = Path(common)
        common = (common if common.is_absolute() else here / common).resolve()
        kind = "git"
    else:
        found, dotgit = _from_dotgit(here)
        if found is not None:
            worktree, common, kind = found.resolve(), Path(dotgit).resolve(), "git"
        else:
            worktree, common, kind = here, None, "folder"
    if kind == "git":
        # The canonical project path: the main checkout (the folder holding .git), or a bare repository itself.
        project = common.parent if common.name == ".git" else common
        name = project.name[:-4] if project.name.endswith(".git") else project.name
    else:
        project, name = worktree, worktree.name
    root = runtime_root()
    pkey = _key(name, project)
    wkey = _key(worktree.name, worktree)
    info = {
        "runtime_root": root,
        "kind": kind,
        "project_path": project,
        "project_key": pkey,
        "project_dir": root / "projects" / pkey,
        "worktree_path": worktree,
        "worktree_key": wkey,
        "worktree_dir": root / "projects" / pkey / "worktrees" / wkey,
    }
    for label in ("project_path", "worktree_path"):
        p = info[label]
        if root == p or p in root.parents:
            raise PlaceError("REFUSED: the AgentCore runtime directory %s is inside the working folder %s; set %s "
                             "to a folder outside every project" % (root.as_posix(), p.as_posix(), ENV_ROOT))
    _IDENTITY[here] = info
    return info


def worktree_dir(cwd=None):
    return identity(cwd)["worktree_dir"]


def sessions_dir(cwd=None):
    return worktree_dir(cwd) / "sessions"


def local_env_path(cwd=None):
    return identity(cwd)["project_dir"] / "local_env.md"


# ---------- places and folders ----------

def check_state_place(folder, cwd=None):
    """Runtime state is written only inside this worktree's runtime folder: never in a working repository,
    never under a .claude folder, never in the plugin's folder."""
    folder = Path(folder).resolve()
    info = identity(cwd)
    wdir = info["worktree_dir"]
    if ".claude" in folder.parts or folder == PLUGIN_ROOT or PLUGIN_ROOT in folder.parents:
        raise PlaceError("REFUSED: runtime state would be written to %s, inside the plugin's folder or under a "
                         ".claude folder" % folder.as_posix())
    if folder != wdir and wdir not in folder.parents:
        raise PlaceError("REFUSED: runtime state would be written to %s, outside this worktree's AgentCore runtime "
                         "folder %s (a working repository, another project or another worktree)"
                         % (folder.as_posix(), wdir.as_posix()))
    return folder


def _mkdir_private(path):
    """Create the folder and its missing parents; on POSIX, new folders are private to the user (0700)."""
    path = Path(path)
    missing = []
    p = path
    while not p.exists():
        missing.append(p)
        if p.parent == p:
            break
        p = p.parent
    for d in reversed(missing):
        try:
            d.mkdir(mode=0o700)
        except FileExistsError:
            pass
    return path


def _unlink_quietly(path):
    try:
        os.unlink(str(path))
    except OSError:
        pass


def _temp_beside(path, prefix, suffix):
    """Write-ready temporary file in the target's folder, so that os.replace stays on one file system."""
    return tempfile.mkstemp(dir=str(Path(path).parent), prefix=prefix, suffix=suffix)


def atomic_write(path, text, prefix=".tmp-", suffix=".tmp", retries=20):
    """Replace a file atomically: readers see the old or the new content, never half of it. The content is flushed
    to disk before the swap, so a crash or power loss leaves the old file or the complete new one. The temporary
    file is removed when anything fails. Windows: a reader holding the file open for a moment is waited out."""
    path = Path(path)
    fd, tmp = _temp_beside(path, prefix, suffix)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(text)
            fh.flush()
            os.fsync(fh.fileno())
        for i in range(retries):
            try:
                os.replace(tmp, str(path))
                return
            except PermissionError:
                time.sleep(0.05 * (i + 1))
        os.replace(tmp, str(path))
    except BaseException:
        _unlink_quietly(tmp)
        raise


def write_json_once(path, data):
    """Write a JSON file atomically unless it exists (identity records never change)."""
    path = Path(path)
    if path.exists():
        return
    fd, tmp = _temp_beside(path, ".tmp-", ".json")
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(json.dumps(data, ensure_ascii=False, indent=2) + "\n")
        os.replace(tmp, path) if not path.exists() else os.unlink(tmp)
    except OSError:
        _unlink_quietly(tmp)


# ---------- walking and hashing project files ----------

_REPARSE_MOUNT_POINT = 0xA0000003  # a Windows directory junction (stat.IO_REPARSE_TAG_MOUNT_POINT)


def is_link(entry):
    """A directory entry (os.DirEntry) or path that leads elsewhere: a symbolic link or a Windows junction."""
    try:
        if isinstance(entry, os.DirEntry):
            if entry.is_symlink():
                return True
            st = entry.stat(follow_symlinks=False)
        else:
            st = os.lstat(str(entry))
            if stat.S_ISLNK(st.st_mode):
                return True
        return os.name == "nt" and getattr(st, "st_reparse_tag", 0) == _REPARSE_MOUNT_POINT
    except OSError:
        return True


def walk_files(folder, skip_dir=None, limit=None):
    """Regular files under a folder as sorted (relative posix path, Path) pairs, without ever following a symbolic
    link or a Windows junction (neither is listed nor entered). skip_dir(relative path, name) prunes a folder.
    Stops after `limit` files when given."""
    folder = Path(folder)
    out, stack = [], [(folder, "")]
    while stack:
        d, rel = stack.pop()
        try:
            entries = sorted(os.scandir(str(d)), key=lambda e: e.name)
        except OSError:
            continue
        for e in entries:
            if is_link(e):
                continue
            erel = (rel + "/" if rel else "") + e.name
            try:
                if e.is_dir(follow_symlinks=False):
                    if not (skip_dir and skip_dir(erel, e.name)):
                        stack.append((Path(e.path), erel))
                elif e.is_file(follow_symlinks=False):
                    out.append((erel, Path(e.path)))
            except OSError:
                continue
            if limit is not None and len(out) > limit:
                return sorted(out)
    return sorted(out)


def through_link(root, rel, cache=None):
    """Whether a project-relative path is, or lies under, a symbolic link or a Windows junction (lstat per folder,
    remembered in `cache` across calls)."""
    cache = {} if cache is None else cache
    parts = [x for x in str(rel).split("/") if x]
    for n in range(1, len(parts) + 1):
        sub = "/".join(parts[:n])
        if sub not in cache:
            cache[sub] = is_link(Path(root) / sub)
        if cache[sub]:
            return True
    return False


def file_sha256(path, chunk=1024 * 1024):
    """sha256 of a file's whole content (a large file is hashed in full, never judged by size and time). A small file
    is read in one call; a large one through one reused buffer, so memory stays bounded."""
    h = hashlib.sha256()
    with open(str(path), "rb", buffering=0) as fh:
        if os.fstat(fh.fileno()).st_size <= chunk:
            data = fh.read()
            while data:
                h.update(data)
                data = fh.read()  # a file that grew since fstat: read the rest
            return h.hexdigest()
        buf = bytearray(chunk)
        view = memoryview(buf)
        n = fh.readinto(buf)
        while n:
            h.update(view[:n])
            n = fh.readinto(buf)
    return h.hexdigest()


NOTE = "agentcore-lock "  # first bytes of a lock file this version holds (0.8.0 wrote only a pid)
LEGACY_STALE = 120.0  # 0.8.0 took a lock file younger than this as held


class LockTimeout(TimeoutError):
    """Another running process holds the lock for longer than this caller waits."""


# Windows locks one byte far beyond the holder note, so that a waiter can still read who holds the lock.
_WIN_LOCK_OFFSET = 1 << 30


class FileLock:
    """An exclusive, ownership-safe lock between processes, held through the operating system (fcntl.flock on POSIX,
    msvcrt.locking on Windows) on a lock file next to the state it protects.

    The lock belongs to the process that holds it for as long as it runs: it is never broken by age, so a slow writer
    cannot lose it while it is still writing, and the operating system releases it when the holder exits or crashes,
    so an abandoned lock never needs a timeout. The lock file is removed on release when nobody else has it open;
    a waiter that locked a file that was meanwhile removed or replaced retries on the current one. A lock file left
    by an earlier AgentCore version (which used create-exclusive files broken after 120 seconds) is simply reused.
    Needs a local file system (advisory locks on network shares are not reliable)."""

    def __init__(self, path, wait=20.0, what="the state"):
        self.path, self.wait, self.what = str(path), wait, what
        self.fd = None

    @staticmethod
    def _try(fd):
        try:
            if os.name == "nt":
                import msvcrt
                os.lseek(fd, _WIN_LOCK_OFFSET, os.SEEK_SET)
                msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            return True
        except OSError:
            return False

    @staticmethod
    def _unlock(fd):
        try:
            if os.name == "nt":
                import msvcrt
                os.lseek(fd, _WIN_LOCK_OFFSET, os.SEEK_SET)
                msvcrt.locking(fd, msvcrt.LK_UNLCK, 1)
            else:
                import fcntl
                fcntl.flock(fd, fcntl.LOCK_UN)
        except OSError:
            pass

    def holder(self):
        try:
            with open(self.path, "rb") as fh:
                line = fh.read(200).decode("utf-8", "replace").split("\n")[0].strip()
        except OSError:
            return ""
        return line[len(NOTE):] if line.startswith(NOTE) else line

    @staticmethod
    def _legacy_holder(fd):
        """Whether the lock file looks held by AgentCore 0.8.0: 0.8.0 created it exclusively, wrote its pid without
        this version's mark, and took any such file younger than LEGACY_STALE seconds as held. Same rule here."""
        try:
            age = time.time() - os.fstat(fd).st_mtime
            os.lseek(fd, 0, os.SEEK_SET)
            head = os.read(fd, len(NOTE))
        except OSError:
            return False
        return age < LEGACY_STALE and head != NOTE.encode()

    def __enter__(self):
        deadline = time.monotonic() + self.wait
        legacy = False
        while True:
            try:  # created here: nobody else's; otherwise open the existing file (never re-create a removed one)
                fd, created = os.open(self.path, os.O_RDWR | os.O_CREAT | os.O_EXCL, 0o600), True
            except FileExistsError:
                try:
                    fd, created = os.open(self.path, os.O_RDWR), False
                except FileNotFoundError:
                    continue
            if self._try(fd):
                try:
                    same = os.path.samestat(os.fstat(fd), os.stat(self.path))
                except OSError:
                    same = False
                legacy = same and not created and self._legacy_holder(fd)
                if same and not legacy:
                    self.fd = fd
                    try:  # this version's mark, and who holds it, for the message a waiter shows
                        note = ("%s%d %s\n" % (NOTE, os.getpid(), now())).encode()
                        os.lseek(fd, 0, os.SEEK_SET)
                        os.write(fd, note)
                        os.truncate(fd, len(note))
                    except OSError:
                        pass
                    return self
                self._unlock(fd)  # a file removed or replaced meanwhile, or one a 0.8.0 process holds: try again
                os.close(fd)
                if not legacy:
                    continue
            else:
                os.close(fd)
            if time.monotonic() > deadline:
                held = self.holder()
                if legacy:
                    raise LockTimeout("%s is locked by an earlier AgentCore version (0.8.0) still running (%s); close "
                                      "every older AgentCore session, then try again; nothing was changed"
                                      % (self.what, self.path))
                raise LockTimeout("%s is locked by another running AgentCore command (%s)%s; nothing was changed, "
                                  "try again when it has finished" % (self.what, self.path,
                                                                      ": pid and start " + held if held else ""))
            time.sleep(0.05)

    def __exit__(self, *exc):
        fd, self.fd = self.fd, None
        if fd is None:
            return
        if os.name == "nt":  # an open file cannot be removed here: release, close, then remove if nobody opened it
            self._unlock(fd)
            os.close(fd)
            _unlink_quietly(self.path)
        else:  # remove while still holding it, so that a waiter on this file sees it is gone and retries
            _unlink_quietly(self.path)
            self._unlock(fd)
            os.close(fd)


def ensure_project_dir(folder, cwd=None):
    """Create a folder inside this project's runtime folder (shared by its worktrees): for per-project records."""
    folder = Path(folder).resolve()
    info = identity(cwd)
    pdir = info["project_dir"]
    if ".claude" in folder.parts or folder == PLUGIN_ROOT or PLUGIN_ROOT in folder.parents \
            or (folder != pdir and pdir not in folder.parents):
        raise PlaceError("REFUSED: %s is not inside this project's AgentCore runtime folder %s"
                         % (folder.as_posix(), pdir.as_posix()))
    ensure_dir(info["worktree_dir"], cwd)  # identity records first
    _mkdir_private(folder)
    return folder


def ensure_dir(folder, cwd=None):
    """Create a folder inside this worktree's runtime folder, writing the identity records on first use."""
    folder = check_state_place(folder, cwd)
    info = identity(cwd)
    _mkdir_private(info["worktree_dir"])
    write_json_once(info["project_dir"] / "project.json", {
        "project_key": info["project_key"], "project_path": info["project_path"].as_posix(),
        "kind": info["kind"], "first_seen": now()})
    write_json_once(info["worktree_dir"] / "worktree.json", {
        "worktree_key": info["worktree_key"], "worktree_path": info["worktree_path"].as_posix(),
        "project_key": info["project_key"], "first_seen": now()})
    _mkdir_private(folder)
    return folder


# ---------- sessions ----------

def new_session_id():
    return dt.datetime.now().strftime("%Y%m%d-%H%M%S") + "-" + secrets.token_hex(4)


def new_session(kind, extra=None, cwd=None):
    """Make a unique session folder for this worktree with its session.json; return the folder."""
    if kind not in KINDS:
        raise ValueError("kind must be one of %s" % (KINDS,))
    info = identity(cwd)
    for _ in range(20):
        sid = new_session_id()
        d = sessions_dir(cwd) / sid
        if not d.exists():
            break
    else:
        raise PlaceError("could not make a unique session id")
    ensure_dir(d, cwd)
    note_legacy(info["runtime_root"])
    meta = {"session": sid, "kind": kind, "created": now(), "plugin_version": plugin_version(),
            "project_path": info["project_path"].as_posix(), "project_key": info["project_key"],
            "worktree_path": info["worktree_path"].as_posix(), "worktree_key": info["worktree_key"]}
    meta.update(extra or {})
    (d / "session.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return d


def session_folder(ref, cwd=None):
    """An existing session of this worktree, from its id, its folder or a file in it; refuses any other."""
    ref = str(ref).strip()
    base = sessions_dir(cwd).resolve()
    p = base / ref if SESSION_ID.match(ref) else Path(ref).expanduser()
    if not p.is_absolute():
        p = Path.cwd() / p
    p = p.resolve()
    if p.is_file():
        p = p.parent
    if p.parent != base or not SESSION_ID.match(p.name):
        raise PlaceError("REFUSED: %s is not a session of this worktree (sessions live in %s); start from the "
                         "project the session belongs to" % (p.as_posix(), base.as_posix()))
    if not (p / "session.json").is_file():
        raise PlaceError("no session at %s" % p.as_posix())
    return p


def session_or_new(ref, kind, cwd=None):
    """The named session of this worktree, or a new one of this kind when none is named."""
    return session_folder(ref, cwd) if ref else new_session(kind, cwd=cwd)


# ---------- learning candidates ----------

LEARN_KINDS = ("workflow", "bug", "correction", "missing-instruction", "outdated-skill", "overlap", "solution",
               "decision", "config",
               # 0.6.0 Quality & Intent: a verified requirement misunderstanding, a verification approach or test
               # pattern that worked, a recurring Judge finding, an orchestration decision that proved wrong
               "misunderstanding", "verification", "review-finding", "orchestration",
               # 0.7.0 Product Delivery: a sourced industry or UX/UI research finding (with a review date), a validated
               # UX/UI pattern, component, journey or accessibility fix, an approved brand-system convention (project
               # only: a client's brand never leaves its project)
               "research", "design", "brand",
               # 0.8.0 Infrastructure Governance: a verified operational fact or fix about this project's infrastructure
               # (metadata only: never a secret, host credential or connection string)
               "infrastructure")
LEARN_STATUS = ("verified", "adopted", "rejected", "deferred")
LEARN_OPEN = ("open", "verified")  # still waiting for a managing-skills decision
_SECRETISH = re.compile(r"(?i)(-----BEGIN [A-Z ]*PRIVATE KEY|\b(?:AKIA|ASIA)[0-9A-Z]{16}\b|\bgh[pousr]_[A-Za-z0-9]{20,}"
                        r"|\b(?:sk|rk)-[A-Za-z0-9_-]{20,}|(?:password|secret|token|api_?key)\s*[:=]\s*\S{4,})")


def learning_file(cwd=None):
    return identity(cwd)["project_dir"] / "learning" / "candidates.jsonl"


def _learn_id(kind, text):
    norm = " ".join(re.sub(r"\d+", "0", text.lower()).split())
    return hashlib.sha256((kind + "|" + norm).encode("utf-8")).hexdigest()[:12]


def _loose(text):
    """The comparison form for deduplication: case, digits, punctuation and spacing ignored."""
    return " ".join(re.sub(r"[^a-z0-9]+", " ", re.sub(r"\d+", "0", (text or "").lower())).split())


def _clean(value, limit, label):
    value = " ".join((value or "").split())
    if len(value) > limit:
        raise ValueError("keep --%s under %d characters" % (label, limit))
    return value


def _append(path, record):
    ensure_project_dir(path.parent)
    line = (json.dumps(record, ensure_ascii=False) + "\n").encode("utf-8")
    fd = os.open(str(path), os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o600)
    try:
        os.write(fd, line)
    finally:
        os.close(fd)


def learn_add(kind, text, source=None, cwd=None, scope=None, usefulness=None, tags=None, verified_by=None,
              review_after=None):
    """Record a candidate; returns (id, recorded). A repeat of a known candidate (same kind, same text with case,
    digits and punctuation ignored) counts as seen again, except from a source that already reported it."""
    if kind not in LEARN_KINDS:
        raise ValueError("kind must be one of %s" % ", ".join(LEARN_KINDS))
    text = " ".join((text or "").split())
    if not text:
        raise ValueError("give --text: one or two sentences, in general terms")
    if len(text) > 500:
        raise ValueError("keep a candidate under 500 characters; it is a pointer, not a document")
    source = _clean(source, 200, "source")
    scope = _clean(scope, 200, "scope")
    usefulness = _clean(usefulness, 300, "usefulness")
    verified_by = _clean(verified_by, 300, "verified-by")
    tags = sorted({t.strip().lower() for t in (tags or "").split(",") if t.strip()})[:8]
    if review_after is not None and not re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(review_after)):
        raise ValueError("--review-after is a date, YYYY-MM-DD")
    if kind == "research" and not source:
        raise ValueError("a research finding names its --source (a URL or publication)")
    if any(_SECRETISH.search(v) for v in (text, source, scope, usefulness, verified_by, " ".join(tags))):
        raise ValueError("REFUSED: the candidate looks like it holds a secret; describe where it is, never its value")
    known = learn_list(include_closed=True, cwd=cwd)
    cid = _learn_id(kind, text)
    if cid not in known:
        loose = _loose(text)
        cid = next((k for k, v in known.items() if v.get("kind") == kind and _loose(v.get("text")) == loose), cid)
    if cid in known and source and source in known[cid]["sources"]:
        return cid, False
    _append(learning_file(cwd), {"id": cid, "event": "seen", "kind": kind, "text": text, "source": source,
                                 "scope": scope, "usefulness": usefulness, "tags": tags,
                                 "at": now(), "plugin_version": plugin_version(),
                                 **({"review_after": str(review_after)} if review_after else {})})
    if verified_by:
        _append(learning_file(cwd), {"id": cid, "event": "verified", "note": verified_by, "at": now()})
    return cid, True


def learn_mark(cid, status, note=None, cwd=None):
    if status not in LEARN_STATUS:
        raise ValueError("status must be one of %s" % ", ".join(LEARN_STATUS))
    if status == "verified" and not (note or "").strip():
        raise ValueError("verified needs --note with the evidence (a Judge-approved task, a passing check, the "
                         "user's confirmation); a conclusion nobody checked stays a candidate")
    if _SECRETISH.search(note or ""):
        raise ValueError("REFUSED: the note looks like it holds a secret")
    if cid not in learn_list(include_closed=True, cwd=cwd):
        raise ValueError("no learning candidate %s in this project" % cid)
    _append(learning_file(cwd), {"id": cid, "event": status, "note": note or "", "at": now()})


def learn_list(include_closed=False, cwd=None):
    path = learning_file(cwd)
    items = {}
    if path.is_file():
        for raw in path.read_text(encoding="utf-8", errors="replace").splitlines():
            try:
                r = json.loads(raw)
            except ValueError:
                continue
            if not isinstance(r, dict) or "id" not in r:
                continue
            it = items.setdefault(r["id"], {"id": r["id"], "count": 0, "status": "open", "sources": [],
                                            "scope": "", "usefulness": "", "tags": [], "verification": "unverified"})
            if r.get("event") == "seen":
                it["count"] += 1
                it.setdefault("kind", r.get("kind"))
                it.setdefault("text", r.get("text"))
                it.setdefault("first", r.get("at"))
                it["last"] = r.get("at")
                if r.get("source") and r["source"] not in it["sources"]:
                    it["sources"].append(r["source"])
                for field in ("scope", "usefulness"):
                    if r.get(field) and not it[field]:
                        it[field] = r[field]
                for tag in r.get("tags") or []:
                    if isinstance(tag, str) and tag not in it["tags"]:
                        it["tags"].append(tag)
                if r.get("review_after"):
                    it["review_after"] = r["review_after"]  # the latest sighting sets when to review it again
                if it["status"] == "deferred":
                    it["status"] = "open"
            elif r.get("event") == "verified":
                it["verification"] = "verified"
                it["evidence"] = r.get("note", "")
                if it["status"] in LEARN_OPEN:
                    it["status"] = "verified"
            elif r.get("event") in LEARN_STATUS:
                it["status"] = r["event"]
                it["note"] = r.get("note", "")
    return {k: v for k, v in items.items() if include_closed or v["status"] in LEARN_OPEN}


# ---------- discovery settings (limits and exclusions; runtime only, never the project) ----------

MAX_EXCLUDES = 50


def project_access(cwd=None):
    """The project's read policy (Read() deny rules of its settings, `K exclude`) as the scripts enforce it: the
    Access object of specialized-workflows' workflows.py, or None when it cannot be loaded (callers then read nothing
    of the project rather than everything)."""
    try:
        import importlib.util
        spec = importlib.util.spec_from_file_location(
            "agentcore_workflows", str(PLUGIN_ROOT / "skills" / "specialized-workflows" / "scripts" / "workflows.py"))
        wf = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(wf)
        root = identity(cwd)["worktree_path"]
        return wf.Access(root, discovery_settings(root)["exclude"])
    except Exception:  # noqa: BLE001 - fail closed
        return None


def visible_candidates(items, cwd=None):
    """The candidates whose scope the project's read policy (Read() deny rules, `K exclude`) does not hide, and how
    many it hides. The candidates stay recorded; a policy change never deletes them."""
    items = list(items)
    acc = project_access(cwd)
    if acc is None:  # without the policy nothing is shown rather than everything
        return [], len(items)
    kept = [c for c in items if not (c.get("scope") and c["scope"] not in (".", "project") and acc.why(c["scope"]))]
    return kept, len(items) - len(kept)


def _config(path):
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def project_config_path(cwd=None):
    return identity(cwd)["project_dir"] / "config.json"


def discovery_settings(cwd=None):
    """Discovery limits, exclusions and the .gitignore switch: the runtime's config.json, then this project's
    config.json in the runtime directory. Exclusions of both are combined; the project's limits win."""
    limits, exclude, gitignore = {}, [], True
    for path in (runtime_root() / "config.json", project_config_path(cwd)):
        cfg = _config(path).get("discovery")
        if not isinstance(cfg, dict):
            continue
        for k, v in cfg.items():
            if k.startswith("max_") and isinstance(v, int) and not isinstance(v, bool):
                limits[k] = v
        for x in cfg["exclude"] if isinstance(cfg.get("exclude"), list) else []:
            x = str(x).strip()
            if x and x not in exclude:
                exclude.append(x)
        if isinstance(cfg.get("gitignore"), bool):
            gitignore = cfg["gitignore"]
    return {"limits": limits, "exclude": exclude[:MAX_EXCLUDES], "gitignore": gitignore}


def clean_exclude(pattern):
    """A project-relative exclusion pattern, or ValueError: never absolute, never outside the project."""
    p = str(pattern or "").strip().replace("\\", "/")
    while p.startswith("./"):
        p = p[2:]
    if not p or "\x00" in p or len(p) > 200:
        raise ValueError("REFUSED: an exclusion is a project-relative path or glob of at most 200 characters")
    if p.startswith(("/", "~")) or re.match(r"^[A-Za-z]:", p) or ".." in p.split("/"):
        raise ValueError("REFUSED: %s is not a path inside the project (use a relative path such as legacy/**)" % p)
    return p.rstrip("/") or p


def set_exclusions(add=(), remove=(), cwd=None):
    """Add or remove this project's exclusions; stored in the runtime, kept for every later refresh."""
    add = [clean_exclude(x) for x in add or ()]
    remove = [clean_exclude(x) for x in remove or ()]
    path = project_config_path(cwd)
    data = _config(path)
    disc = data.get("discovery") if isinstance(data.get("discovery"), dict) else {}
    current = [str(x) for x in disc["exclude"]] if isinstance(disc.get("exclude"), list) else []
    for x in add:
        if x not in current:
            current.append(x)
    current = [x for x in current if x not in remove]
    if len(current) > MAX_EXCLUDES:
        raise ValueError("REFUSED: at most %d exclusions per project" % MAX_EXCLUDES)
    disc["exclude"] = current
    data["discovery"] = disc
    ensure_project_dir(path.parent, cwd)
    fd, tmp = tempfile.mkstemp(dir=str(path.parent), prefix=".tmp-", suffix=".json")
    with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(json.dumps(data, ensure_ascii=False, indent=2) + "\n")
    os.replace(tmp, str(path))
    return current


# ---------- command line ----------

def _jsonable(info):
    return {k: (v.as_posix() if isinstance(v, Path) else v) for k, v in info.items()}


def main(argv=None):
    import argparse
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8")
        except (AttributeError, ValueError):
            pass
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest="cmd", required=True)
    sp.add_parser("where", help="print the runtime locations for this project and worktree (writes nothing)")
    ns = sp.add_parser("new-session", help="make a session folder for outbound or inbound work; print its path")
    ns.add_argument("--kind", choices=("outbound", "inbound"), required=True)
    lp = sp.add_parser("learn", help="learning candidates for this project's skills and instructions")
    lsp = lp.add_subparsers(dest="learn_cmd", required=True)
    la = lsp.add_parser("add")
    la.add_argument("--kind", choices=LEARN_KINDS, required=True)
    la.add_argument("--text", required=True)
    la.add_argument("--source", help="provenance: where it was seen, e.g. a session id or task id; no personal details")
    la.add_argument("--scope", help="where it applies: a component, a folder or file pattern, a workflow")
    la.add_argument("--usefulness", help="why it would save work again (one line)")
    la.add_argument("--tags", help="comma-separated tags, e.g. backend,orders")
    la.add_argument("--verified-by", help="evidence that it was verified (a Judge-approved task, a passing check, "
                                          "the user's confirmation); without it the candidate stays unverified")
    la.add_argument("--review-after", help="YYYY-MM-DD: when a research finding should be checked again")
    ll = lsp.add_parser("list")
    ll.add_argument("--all", action="store_true", help="also adopted, rejected and deferred candidates")
    lm = lsp.add_parser("mark")
    lm.add_argument("id")
    lm.add_argument("--status", choices=LEARN_STATUS, required=True)
    lm.add_argument("--note")
    a = ap.parse_args(argv)
    try:
        if a.cmd == "where":
            info = _jsonable(identity())
            info["sessions_dir"] = sessions_dir().as_posix()
            info["local_env"] = local_env_path().as_posix()
            info["learning"] = learning_file().as_posix()
            info["knowledge_state"] = (identity()["project_dir"] / "knowledge" / "state.jsonl").as_posix()
            info["knowledge_index"] = (worktree_dir() / "knowledge" / "index.sqlite").as_posix()
            info["plugin_version"] = plugin_version()
            info["legacy_runtime_roots"] = [p.as_posix() for p in legacy_roots(identity()["runtime_root"])]
            print(json.dumps(info, ensure_ascii=False, indent=2))
            return 0
        if a.cmd == "learn":
            if a.learn_cmd == "add":
                cid, recorded = learn_add(a.kind, a.text, a.source, scope=a.scope, usefulness=a.usefulness,
                                          tags=a.tags, verified_by=a.verified_by, review_after=a.review_after)
                it = learn_list(include_closed=True)[cid]
                if recorded:
                    print("learning candidate %s recorded (%s, %s, seen %d time(s)) in %s"
                          % (cid, a.kind, it["verification"], it["count"], learning_file().as_posix()))
                else:
                    print("learning candidate %s already recorded from this source; nothing added (seen %d time(s))"
                          % (cid, it["count"]))
            elif a.learn_cmd == "mark":
                learn_mark(a.id, a.status, a.note)
                print("learning candidate %s: %s" % (a.id, a.status))
            else:
                items, hidden = visible_candidates(learn_list(a.all).values())
                print(json.dumps(sorted(items, key=lambda x: (-x["count"], x.get("first") or "")),
                                 ensure_ascii=False, indent=2))
                if hidden:
                    print("%d candidate(s) not shown: their scope is excluded or Read-denied in this project" % hidden,
                          file=sys.stderr)
            return 0
        print(new_session(a.kind).as_posix())
        return 0
    except ValueError as e:
        print(str(e), file=sys.stderr)
        return 1
    except PlaceError as e:
        print(str(e), file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
