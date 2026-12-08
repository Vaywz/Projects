#!/usr/bin/env python3
"""Gather the exact outbound payload and point at places to read closely. Evidence only; no verdict.

  python3 -I -B <skill dir>/scripts/evidence.py git [REPO_DIR] [--remote-ref REF] [--session S]
  python3 -I -B <skill dir>/scripts/evidence.py files FILE [FILE ...]
  python3 -I -B <skill dir>/scripts/evidence.py text FILE|-

Run from the project. `git` writes the full diff to <session>/outbound/evidence/push.diff in the user's
AgentCore runtime directory (lib/agentcore_runtime.py), never in the working repository, and prints the
session folder: the one given with --session (a folder or id of this worktree; the Concierge's session
folder in the pipeline), or else a new outbound session. `files` and `text` write nothing.

Pointers mask anything that looks like a secret, so the transcript does not carry it.
"""
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

POINTERS = {
    "home path": r"/Users/[^/\s]+|/home/[^/\s]+|[A-Za-z]:\\Users\\[^\\\s]+",
    "e-mail address": r"[\w.+-]+@[\w-]+\.[\w.-]+",
    "private IP": r"\b(?:10|127)\.\d+\.\d+\.\d+\b|\b192\.168\.\d+\.\d+\b|\b172\.(?:1[6-9]|2\d|3[01])\.\d+\.\d+\b|\b100\.(?:6[4-9]|[7-9]\d|1[01]\d|12[0-7])\.\d+\.\d+\b",
    "localhost or internal host": r"localhost|\.local\b|\.internal\b|\.corp\b|\.lan\b",
    "placeholder or leftover": r"\bTODO\b|\bFIXME\b|\bTBD\b|lorem ipsum|\[insert|\{\{|\bDRAFT\b",
    "secret-shaped": r"(?i)(api[_-]?key|secret|token|password|passwd|bearer)\s*[:=]\s*\S+|-----BEGIN [A-Z ]*PRIVATE KEY|gh[pousr]_[A-Za-z0-9]{20,}|sk-[A-Za-z0-9]{20,}|AKIA[0-9A-Z]{16}",
}
SECRETISH = re.compile(POINTERS["secret-shaped"])
PLUGIN_ROOT = Path(__file__).resolve().parents[3]  # <plugin>/skills/reviewing-outbound-content/scripts/
sys.path.insert(0, str(PLUGIN_ROOT / "lib"))
import agentcore_runtime as rt  # noqa: E402  (the plugin's own module, by absolute path; -I keeps the cwd out)


def mask(line):
    return SECRETISH.sub(lambda m: m.group(0)[:6] + "…[masked]", line)


def run(cmd, cwd=None):
    r = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)
    return r.stdout + (("\n[stderr] " + r.stderr.strip()) if r.returncode and r.stderr.strip() else "")


def pointers(text, label):
    hits = []
    for n, line in enumerate(text.splitlines(), 1):
        for name, pat in POINTERS.items():
            if re.search(pat, line):
                hits.append("  %s:%d [%s] %s" % (label, n, name, mask(line.strip())[:160]))
    return hits


def gitleaks(args, cwd=None):
    if not shutil.which("gitleaks"):
        return "gitleaks not installed: secret scan not run (say so under 'Not checked')."
    out = run(["gitleaks"] + args + ["--no-banner", "--redact", "--report-format", "json", "--report-path", "/dev/stdout"], cwd)
    try:
        found = json.loads(out.split("\n[stderr]")[0] or "[]")
    except ValueError:
        return "gitleaks output:\n" + out[-2000:]
    if not found:
        return "gitleaks: no findings (it covers secret patterns only)."
    return "gitleaks: %d findings\n" % len(found) + "\n".join(
        "  %s:%s %s (commit %s)" % (f.get("File"), f.get("StartLine"), f.get("RuleID"), (f.get("Commit") or "")[:10]) for f in found)


def cmd_git(repo, remote_ref, session_ref=None):
    git = ["git", "-c", "core.fsmonitor=false", "-C", repo]
    branch = run(git + ["rev-parse", "--abbrev-ref", "HEAD"]).strip()
    upstream = remote_ref or run(git + ["rev-parse", "--abbrev-ref", "@{u}"]).strip()
    rng = ("%s..HEAD" % upstream) if upstream and "fatal" not in upstream and "[stderr]" not in upstream else "HEAD"
    print("Repository: %s  branch: %s  compared with: %s" % (repo, branch, rng))
    print("Remotes:\n" + run(git + ["remote", "-v"]))
    log = run(git + ["log", "--format=%h %an <%ae> | %cn <%ce> | %s", rng])
    print("Commits that would be sent (%s):\n%s" % (rng, log or "  none"))
    diff = run(git + ["log", "-p", "--stat", "--format=--- commit %h: %s", rng])
    try:
        session = rt.session_or_new(session_ref, "outbound")
        out = rt.ensure_dir(session / "outbound" / "evidence")
    except rt.PlaceError as e:
        sys.exit(str(e))
    (out / "push.diff").write_text(diff, encoding="utf-8")
    print("Session folder: %s" % session.as_posix())
    print("Full diff written to %s (read it)." % (out / "push.diff").as_posix())
    hits = pointers(diff, "diff")
    print("Pointers (%d):\n%s" % (len(hits), "\n".join(hits[:300])))
    print(gitleaks(["git", "--log-opts=" + rng, repo]) if ".." in rng else gitleaks(["git", repo]))


def cmd_files(files):
    for f in files:
        p = Path(f)
        print("== %s (%d bytes)" % (f, p.stat().st_size if p.exists() else -1))
        if shutil.which("exiftool"):
            print(run(["exiftool", "-a", "-G1", "-s", f])[:4000])
        else:
            print("exiftool not installed: metadata not read.")
        try:
            text = p.read_text(encoding="utf-8")
            print("\n".join(pointers(text, f)[:200]))
        except (UnicodeDecodeError, OSError):
            print("Binary: open or export it to read the content and its hidden parts.")
    print(gitleaks(["dir"] + files))


def cmd_text(src):
    text = sys.stdin.read() if src == "-" else Path(src).read_text(encoding="utf-8")
    hits = pointers(text, "text")
    print("Pointers (%d):\n%s" % (len(hits), "\n".join(hits)))


def main():
    if len(sys.argv) < 2 or sys.argv[1] not in ("git", "files", "text"):
        sys.exit(__doc__)
    if sys.argv[1] == "git":
        args = sys.argv[2:]
        opts = {"--remote-ref": None, "--session": None}
        for flag in opts:
            if flag in args:
                i = args.index(flag)
                if i + 1 >= len(args):
                    sys.exit("%s needs a value" % flag)
                opts[flag] = args[i + 1]
                del args[i:i + 2]
        cmd_git(args[0] if args else ".", opts["--remote-ref"], opts["--session"])
    elif sys.argv[1] == "files":
        cmd_files(sys.argv[2:])
    else:
        cmd_text(sys.argv[2] if len(sys.argv) > 2 else "-")


if __name__ == "__main__":
    main()
