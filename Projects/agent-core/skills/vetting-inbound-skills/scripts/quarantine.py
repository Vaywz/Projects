#!/usr/bin/env python3
"""Fetch outside content into quarantine without running any of it, pinned and hashed.

Run from the project, isolated so nothing in the current folder is imported:
  python3 -I -B <skill dir>/scripts/quarantine.py fetch SOURCE [--ref REF] [--subpath PATH] [--name SLUG] [--session S]
  python3 -I -B <skill dir>/scripts/quarantine.py hash FOLDER

SOURCE: a git URL, a GitHub tree/blob URL, or a local folder (a local git repository is cloned
with --no-local, so git never runs inside it and its own config cannot execute anything).
Result: <session>/quarantine/<date>-<slug>/original/ plus provenance.json (source, commit, every
file's sha256, one tree hash), in the user's AgentCore runtime directory (lib/agentcore_runtime.py), never
in the working repository. <session> is the session folder or id given with --session (the Concierge's
session folder in the pipeline); without it, a new inbound session of this project's worktree. Files
Claude Code would auto-load (CLAUDE.md, CLAUDE.local.md, .claude/) are renamed with a .quarantined
suffix after hashing, in a temporary copy, before anything reaches the runtime folder. The script
prints the quarantine folder and its session. This script judges nothing.
"""
import argparse
import datetime as dt
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

PLUGIN_ROOT = Path(__file__).resolve().parents[3]  # <plugin>/skills/vetting-inbound-skills/scripts/
sys.path.insert(0, str(PLUGIN_ROOT / "lib"))
import agentcore_runtime as rt  # noqa: E402  (the plugin's own module, by absolute path; -I keeps the cwd out)

SAFE_GIT = ["-c", "core.hooksPath=/dev/null", "-c", "core.fsmonitor=false", "-c", "core.untrackedCache=false",
            "-c", "submodule.recurse=false", "-c", "protocol.ext.allow=never"]



def tree_hash(folder):
    """sha256 over sorted 'sha256  relative/path' lines; symlinks hashed by their target text."""
    folder = Path(folder)
    lines, files = [], []
    for p in sorted(folder.rglob("*")):
        rel = p.relative_to(folder).as_posix()
        if p.is_symlink():
            lines.append("symlink:%s  %s" % (os.readlink(p), rel))
            files.append({"path": rel, "symlink": os.readlink(p)})
        elif p.is_file():
            h = hashlib.sha256(p.read_bytes()).hexdigest()
            lines.append("%s  %s" % (h, rel))
            files.append({"path": rel, "sha256": h, "size": p.stat().st_size, "executable": os.access(p, os.X_OK)})
    return hashlib.sha256("\n".join(lines).encode()).hexdigest(), files


def git(args, cwd=None, allow_file=False):
    env = dict(os.environ, GIT_LFS_SKIP_SMUDGE="1", GIT_TERMINAL_PROMPT="0", GIT_CONFIG_NOSYSTEM="1",
               GIT_CONFIG_GLOBAL="/dev/null")
    proto = ["-c", "protocol.file.allow=" + ("always" if allow_file else "never")]
    return subprocess.run(["git"] + SAFE_GIT + proto + args, cwd=cwd, env=env, check=True,
                          capture_output=True, text=True).stdout.strip()


def looks_like_git_repo(path):
    return (path / ".git").exists() or ((path / "HEAD").is_file() and (path / "objects").is_dir())


def fetch(a):
    src, ref, sub = a.source, a.ref, a.subpath
    m = re.match(r"https://github\.com/([^/]+)/([^/]+?)(?:\.git)?/(tree|blob)/([^/]+)/?(.*)$", src)
    if m:
        owner, repo, kind, url_ref, path = m.groups()
        src, ref = "https://github.com/%s/%s.git" % (owner, repo), ref or url_ref
        sub = sub or (str(Path(path).parent) if kind == "blob" and "/" in path else ("" if kind == "blob" else path))
    base = (sub or src).rstrip("/").split("/")[-1]
    slug = re.sub(r"[^a-z0-9]+", "-", (a.name or base).lower().replace(".git", "")).strip("-") or "item"
    try:
        session = rt.session_or_new(a.session, "inbound")
        target = rt.check_state_place(session / "quarantine" / ("%s-%s" % (dt.date.today().isoformat(), slug)))
    except rt.PlaceError as e:
        sys.exit(str(e))
    if target.exists():
        sys.exit("ERROR: %s exists; pass --name" % target.as_posix())
    rec = {"requested": a.source, "fetched_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
           "subpath": sub or ""}
    local = Path(src).expanduser()
    with tempfile.TemporaryDirectory() as tmp:
        clone = Path(tmp) / "clone"
        if local.is_dir() and looks_like_git_repo(local.resolve()):
            rec["kind"] = "local git repository, cloned with --no-local (committed content only)"
            git(["clone", "--quiet", "--no-local", "--no-hardlinks", "--no-checkout", str(local.resolve()), str(clone)],
                allow_file=True)
            git(["checkout", "--quiet", ref or "HEAD"], cwd=clone)
            rec["commit"] = git(["rev-parse", "HEAD"], cwd=clone)
            root = clone
        elif local.is_dir():
            rec["kind"] = "local folder (no commit; the tree hash is the pin)"
            rec["commit"] = None
            root = local.resolve()
        else:
            rec["kind"] = "remote git"
            try:
                git(["clone", "--quiet", "--depth", "1"] + (["--branch", ref] if ref else []) + [src, str(clone)])
            except subprocess.CalledProcessError:
                shutil.rmtree(clone, ignore_errors=True)
                git(["clone", "--quiet", "--no-checkout", src, str(clone)])
                git(["checkout", "--quiet", ref], cwd=clone)
            rec["commit"] = git(["rev-parse", "HEAD"], cwd=clone)
            root = clone
        rec["repo"] = src
        wanted = (root / sub) if sub else root
        if not wanted.is_dir():
            sys.exit("ERROR: %s not found in the source" % (sub or "/"))
        staged = Path(tmp) / "original"
        shutil.copytree(wanted, staged, symlinks=True, ignore=shutil.ignore_patterns(".git"))
        rec["tree_sha256"], rec["files"] = tree_hash(staged)
        renames = []
        for p in sorted(staged.rglob("*"), key=lambda x: -len(x.parts)):
            if not p.is_symlink() and p.name in ("CLAUDE.md", "CLAUDE.local.md", ".claude"):
                new = p.with_name(p.name + ".quarantined")
                p.rename(new)
                renames.append(new.relative_to(staged).as_posix())
        rec["renamed_so_they_do_not_autoload"] = renames
        rt.ensure_dir(target)
        original = target / "original"
        shutil.move(str(staged), str(original))
    (target / "provenance.json").write_text(json.dumps(rec, indent=2), encoding="utf-8")
    print("Quarantined %d files from %s (%s)\n  commit: %s\n  tree sha256: %s\n  folder: %s\n  session: %s"
          % (len(rec["files"]), a.source, rec["kind"], rec["commit"], rec["tree_sha256"], target.as_posix(),
             session.as_posix()))


def main():
    ap = argparse.ArgumentParser()
    sp = ap.add_subparsers(dest="cmd", required=True)
    f = sp.add_parser("fetch")
    f.add_argument("source")
    f.add_argument("--ref")
    f.add_argument("--subpath")
    f.add_argument("--name")
    f.add_argument("--session", help="a session folder or id of this worktree (the Concierge's session folder)")
    h = sp.add_parser("hash")
    h.add_argument("folder")
    a = ap.parse_args()
    if a.cmd == "fetch":
        fetch(a)
    else:
        print(tree_hash(a.folder)[0])


if __name__ == "__main__":
    main()
