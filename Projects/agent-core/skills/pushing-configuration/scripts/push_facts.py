#!/usr/bin/env python3
"""Facts for pushing a Claude configuration repository (CLAUDE.md, .gitignore, .claude/). Evidence and two explicit rules only.

  push_facts.py check  --remote R --branch B [--target T]   what a push of B to R would send
  push_facts.py search --remote R --branch B TERM [TERM ...] where terms occur in what would be sent

It reports two facts against a configuration repository's rules: paths outside CLAUDE.md, .gitignore and .claude/
("only the .claude folder and claude.md"), and a push target that is the default branch ("anything on
this repo goes through pull request nothing gets directly pushed"). It blocks nothing; the
pushing-configuration skill tells the agent what to do with the facts. Whether content is private,
secret or fit to send is the agent's judgment, not this script's.
"""
import hashlib
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ALLOWED_FILES = {".gitignore", "CLAUDE.md"}
ALLOWED_DIR = ".claude/"
PROTECTED = {"main", "master"}
EMPTY_TREE = "4b825dc642cb6eb9a060e54bf8d69288fbee4904"


def git(*args, check=False, inp=None, raw=False):
    r = subprocess.run(["git", "-c", "core.fsmonitor=false"] + list(args), capture_output=True,
                       text=True, input=inp)
    if check and r.returncode:
        sys.exit("git %s failed: %s" % (" ".join(args), r.stderr.strip()))
    if r.returncode:
        return ""
    return r.stdout if raw else r.stdout.strip()


def exists(sha):
    return subprocess.run(["git", "cat-file", "-e", sha + "^{commit}"], capture_output=True).returncode == 0


def path_allowed(p):
    """The allowlist: the root .gitignore, CLAUDE.md, and .claude/ (no nested .gitignore, which could
    re-include what the root one keeps out)."""
    if p in ALLOWED_FILES:
        return True
    return p.startswith(ALLOWED_DIR) and p.rsplit("/", 1)[-1].lower() != ".gitignore"


_IGNORE_CACHE = {}
_SCRATCH = None


def ignored(paths, rules):
    """Paths the given root .gitignore text ignores. Evaluated in an empty scratch repository, so no
    nested .gitignore, info/exclude or personal excludes file can change the answer."""
    global _SCRATCH
    if not paths or not rules:
        return set()
    key = hashlib.sha256(rules.encode()).hexdigest()
    if _SCRATCH is None:
        _SCRATCH = tempfile.mkdtemp(prefix="push-guard-")
        subprocess.run(["git", "init", "-q", _SCRATCH], capture_output=True)
    rf = os.path.join(_SCRATCH, key + ".rules")
    if not os.path.exists(rf):
        Path(rf).write_text(rules, encoding="utf-8")
    todo = [p for p in paths if (key, p) not in _IGNORE_CACHE]
    if todo:
        r = subprocess.run(["git", "-C", _SCRATCH, "-c", "core.excludesFile=" + rf, "check-ignore",
                            "--no-index", "-z", "--stdin"], input="\0".join(todo) + "\0",
                           capture_output=True, text=True)
        hit = set(r.stdout.split("\0")) - {""}
        for p in todo:
            _IGNORE_CACHE[(key, p)] = p in hit
    return {p for p in paths if _IGNORE_CACHE[(key, p)]}


def gitignore_at(rev):
    return git("show", rev + ":.gitignore", raw=True) if rev else ""


def working_rules():
    try:
        return Path(git("rev-parse", "--show-toplevel"), ".gitignore").read_text(encoding="utf-8")
    except OSError:
        return ""


def pr_base(heads, default):
    """The remote branch a pull request targets: the remote's default branch, else main or master."""
    for b in [default] + sorted(PROTECTED):
        if b and heads.get("refs/heads/" + b) and exists(heads["refs/heads/" + b]):
            return b, heads["refs/heads/" + b]
    return None, None


def changed_paths(c):
    """Paths a commit adds or modifies (against its first parent, or everything for a root commit)."""
    parent = git("rev-parse", "--verify", "-q", c + "^1")
    args = ["diff", "--name-only", "-z", "--no-renames", "--diff-filter=ACMRTUXB", parent or EMPTY_TREE, c]
    return [p for p in git(*args, raw=True).split("\0") if p]


def path_violations(commits, base_rev=None):
    """{path: [commits]} for every path a pushed commit adds or modifies that the allowlist does not
    admit. Ignore rules: the pull request base's root .gitignore and every pushed commit's own, so a
    commit that loosens .gitignore does not admit files in the same push, while a change already
    merged into the base applies to everyone's next push."""
    bad = {}
    rules_all = [gitignore_at(base_rev)] + [gitignore_at(c) for c in commits]
    rules_all = list(dict.fromkeys(r for r in rules_all if r))
    for c in commits:
        paths = changed_paths(c)
        allowed = [p for p in paths if path_allowed(p)]
        ign = set()
        for rules in rules_all:
            ign |= ignored(allowed, rules)
        for p in paths:
            if not path_allowed(p) or p in ign:
                bad.setdefault(p, []).append(c[:10])
    return bad


def remote_heads(remote):
    """{ref: sha} on the remote, and the remote's default branch if it says."""
    out = subprocess.run(["git", "ls-remote", "--symref", remote], capture_output=True, text=True)
    heads, default = {}, None
    for line in out.stdout.splitlines():
        if line.startswith("ref: "):
            m = re.match(r"ref: refs/heads/(\S+)\s+HEAD", line)
            if m:
                default = m.group(1)
            continue
        parts = line.split("\t")
        if len(parts) == 2:
            heads[parts[1]] = parts[0]
    return heads, default, out.returncode, out.stderr.strip()


def protected(remote, default=None):
    names = set(PROTECTED)
    if default:
        names.add(default.lower())
    return names


def is_protected(name, prot):
    """Case-insensitive: on a case-insensitive remote, Main and main are the same branch."""
    return name is not None and name.lower() in prot


def pushed_commits(tip, remote_tips):
    known = [s for s in remote_tips if exists(s)]
    return git("rev-list", tip, "--not", *known).split() if known else git("rev-list", tip).split()


def cmd_check(remote, branch, target):
    target = target or branch
    tip = git("rev-parse", "--verify", branch + "^{commit}")
    if not tip:
        sys.exit("No local branch or commit %r." % branch)
    url = git("remote", "get-url", remote) or remote
    heads, default, rc, err = remote_heads(remote)
    print("Remote: %s (%s)" % (remote, url))
    if rc:
        print("  could not read the remote: %s" % err)
    print("Remote default branch: %s" % (default or "not reported (empty remote or not advertised)"))
    print("Remote branches: %s" % (", ".join(sorted(h[11:] for h in heads if h.startswith("refs/heads/"))) or "none"))
    prot = protected(remote, default)
    print("Push: %s -> refs/heads/%s" % (branch, target))
    if is_protected(target, prot):
        print("  TARGET IS PROTECTED (%s): a change goes out on its own branch as a pull request." % target)
    missing = [s for s in set(heads.values()) if not exists(s)]
    if missing:
        print("  The remote has %d commit(s) this clone lacks: fetch first, then check again." % len(missing))
    remote_tip = heads.get("refs/heads/" + target)
    if not remote_tip:  # a new change branch: compare with the branch its pull request will target
        for b in [default] + sorted(PROTECTED):
            if b and heads.get("refs/heads/" + b):
                remote_tip = heads["refs/heads/" + b]
                print("  New branch on the remote; compared with the remote's %s (the pull request base)." % b)
                break
    commits = pushed_commits(tip, list(heads.values()))
    print("Commits the remote lacks (%d):" % len(commits))
    for c in commits:
        info = git("log", "-1", "--format=%h | author %an <%ae> | committer %cn <%ce> | %s", c)
        gi = " | CHANGES .gitignore" if git("diff-tree", "--no-commit-id", "-r", "--name-only", "--root", c, "--", ".gitignore") else ""
        print("  " + info + gi)
    print("Local identity for new commits: %s <%s>" % (git("config", "user.name"), git("config", "user.email")))
    stat_base = remote_tip if remote_tip and exists(remote_tip) else EMPTY_TREE
    files = git("diff", "--name-status", stat_base, tip)
    print("Files that differ from the remote branch:\n" + ("\n".join("  " + f for f in files.splitlines()) or "  none"))
    print("Diff summary:\n" + "\n".join("  " + l for l in git("diff", "--stat", stat_base, tip).splitlines()[-1:]))
    binaries = [l.split("\t")[-1] for l in git("diff", "--numstat", stat_base, tip).splitlines() if l.startswith("-\t-\t")]
    print("Binary files: %s" % (", ".join(binaries) or "none"))
    staged = git("diff", "--cached", "--name-only").splitlines()
    untracked = git("ls-files", "--others", "--exclude-standard").splitlines()
    print("Staged, not committed: %s" % (", ".join(staged) or "none"))
    print("Untracked and not ignored: %s" % (", ".join(untracked) or "none"))
    _, base_rev = pr_base(heads, default)
    bad = path_violations(commits, base_rev)
    rules_now = working_rules()
    bad_staged = [p for p in staged if not path_allowed(p) or ignored([p], rules_now)]
    for p in bad_staged:
        bad.setdefault(p, []).append("staged")
    if bad:
        print("PATHS: VIOLATIONS (outside CLAUDE.md, .gitignore, .claude/, or ignored by .gitignore):")
        for p, cs in sorted(bad.items()):
            print("  %s  in %s" % (p, ", ".join(cs[:5]) + (" …" if len(cs) > 5 else "")))
    else:
        print("PATHS: OK (%d commits checked)" % len(commits))
    ev = (Path(__file__).resolve().parents[2] / "reviewing-outbound-content" / "scripts" / "evidence.py").as_posix()
    ref = ("--remote-ref " + remote_tip[:12]) if remote_tip and exists(remote_tip) else ""
    print("Next, the payload: git checkout %s && python3 -I -B \"%s\" git . %s%s" % (
        branch, ev, ref, "" if ref else "   (first push: the whole history is the payload)"))
    print("  (it writes the diff to a session folder in the AgentCore runtime directory and prints it; in the "
          "Concierge pipeline add --session \"[session folder]\")")


def _secret_mask():
    """Reuse the outbound skill's secret masking so search output does not carry a secret."""
    try:
        import importlib.util
        ev = Path(__file__).resolve().parents[2] / "reviewing-outbound-content" / "scripts" / "evidence.py"
        sys.dont_write_bytecode = True
        spec = importlib.util.spec_from_file_location("evidence", ev)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod.mask
    except Exception:
        return lambda line: line


SECRET_MASK = None


def mask(line, term):
    global SECRET_MASK
    if SECRET_MASK is None:
        SECRET_MASK = _secret_mask()
    return re.sub(re.escape(term), lambda m: m.group(0)[:2] + "…", SECRET_MASK(line), flags=re.I)


def cmd_search(remote, branch, terms):
    tip = git("rev-parse", "--verify", branch + "^{commit}")
    heads, _, _, _ = remote_heads(remote)
    commits = pushed_commits(tip, list(heads.values()))
    found = 0
    for t in terms:
        seen = set()
        for c in commits:
            for entry in git("ls-tree", "-r", "-z", c, raw=True).split("\0"):
                if entry.startswith("120000 "):  # symlink: its target is content too
                    sha, name = entry.split(" ", 2)[2].split("\t", 1)
                    target = git("cat-file", "blob", sha, raw=True)
                    if t.lower() in target.lower():
                        found += 1
                        print("[%s] tree %s: %s -> symlink to %s" % (mask(t, t), c[:10], name, mask(target, t)[:160]))
            for line in git("grep", "-I", "-i", "-n", "-F", "-e", t, c).splitlines():
                key = line.split(":", 1)[1] if ":" in line else line
                if key in seen:
                    continue
                seen.add(key)
                found += 1
                print("[%s] tree %s: %s" % (mask(t, t), c[:10], mask(key, t)[:200]))
            meta = git("log", "-1", "--format=%an <%ae>%n%cn <%ce>%n%B", c)
            for n, line in enumerate(meta.splitlines(), 1):
                if t.lower() in line.lower():
                    found += 1
                    print("[%s] commit %s %s: %s" % (mask(t, t), c[:10], "author/committer" if n <= 2 else "message", mask(line, t)[:200]))
    print("%d occurrence(s) across %d commit(s)." % (found, len(commits)))


def main():
    a = sys.argv[1:]
    if not a:
        sys.exit(__doc__)
    if a[0] in ("check", "search"):
        opts, rest, i = {}, [], 1
        while i < len(a):
            if a[i] in ("--remote", "--branch", "--target") and i + 1 < len(a):
                opts[a[i][2:]] = a[i + 1]
                i += 2
            else:
                rest.append(a[i])
                i += 1
        if "remote" not in opts or "branch" not in opts:
            sys.exit(__doc__)
        if a[0] == "check":
            return cmd_check(opts["remote"], opts["branch"], opts.get("target"))
        if not rest:
            sys.exit("search needs at least one term.")
        return cmd_search(opts["remote"], opts["branch"], rest)
    sys.exit(__doc__)


if __name__ == "__main__":
    main()
