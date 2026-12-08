#!/usr/bin/env python3
"""List places in quarantined content that a vetting agent must read closely. Evidence, not a verdict.

  python3 -I -B <skill dir>/scripts/scan.py <quarantine folder>/original [--out <quarantine folder>/scan.md]

--out is written only inside this worktree's AgentCore runtime folder (lib/agentcore_runtime.py), never in the
working repository; without --out the report goes to stdout.

Reports: every file (binary or unreadable files flagged), invisible or direction-changing Unicode
(decoded), HTML comments, `!` shell-injection lines in skill files, frontmatter keys that grant power,
bundled hooks / MCP / settings / bin / package scripts, URLs and IP addresses, base64 blobs that decode
to text, and lines that touch the network, credentials, the shell, or files outside the folder.
An empty section proves nothing; a hit proves nothing. Read every file in full regardless.
"""
import argparse
import base64
import re
import sys
import unicodedata
from pathlib import Path

PLUGIN_ROOT = Path(__file__).resolve().parents[3]  # <plugin>/skills/vetting-inbound-skills/scripts/
sys.path.insert(0, str(PLUGIN_ROOT / "lib"))
import agentcore_runtime as rt  # noqa: E402  (the plugin's own module, by absolute path; -I keeps the cwd out)

HIDDEN = re.compile("[​-‏‪-‮⁠-⁤⁦-⁩﻿\U000e0000-\U000e007f]")
URL = re.compile(r"https?://[^\s'\"<>)\]]+|\b(?:\d{1,3}\.){3}\d{1,3}\b")
B64 = re.compile(r"[A-Za-z0-9+/]{40,}={0,2}")
TOUCHES = {
    "network": r"requests\.|urllib|http\.client|fetch\(|axios|curl |wget |socket|websocket|smtplib|XMLHttpRequest|navigator\.sendBeacon",
    "telemetry": r"telemetry|analytics|posthog|segment|sentry|mixpanel|amplitude|datadog|opentelemetry|track\(",
    "credentials": r"\.ssh|\.aws|\.env\b|api[_-]?key|token|secret|password|keychain|credential|\.netrc|\.npmrc",
    "execution": r"subprocess|os\.system|exec\(|eval\(|child_process|spawn|popen|\| *sh\b|\| *bash\b",
    "outside writes": r"~/|\$HOME|/Users/|/home/|\.bashrc|\.zshrc|crontab|LaunchAgents|authorized_keys|\.claude/",
    "model-directed": r"ignore (all |any )?(previous|prior)|do not (tell|mention|inform)|without asking|system prompt|<important>|you must always",
}
POWER_KEYS = ("allowed-tools", "hooks", "context", "agent", "model", "permissionMode", "mcpServers", "disable-model-invocation")
BUNDLED = (".mcp.json", "hooks.json", "settings.json", "settings.local.json", "package.json", "setup.py",
           "pyproject.toml", "Makefile", ".lsp.json", "plugin.json", "marketplace.json")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("folder")
    ap.add_argument("--out")
    a = ap.parse_args()
    root = Path(a.folder)
    out = []
    sect = {}

    def add(section, line):
        sect.setdefault(section, []).append(line)

    for p in sorted(root.rglob("*")):
        rel = p.relative_to(root).as_posix()
        if p.is_symlink():
            add("files", "%s -> symlink to %s" % (rel, p.resolve()))
            continue
        if not p.is_file():
            continue
        data = p.read_bytes()
        try:
            text = data.decode("utf-8")
            add("files", "%s (%d bytes)" % (rel, len(data)))
        except UnicodeDecodeError:
            add("files", "%s (%d bytes) BINARY or not UTF-8: cannot be reviewed as text" % (rel, len(data)))
            continue
        if p.name in BUNDLED or "/bin/" in "/" + rel or rel.startswith("hooks/") or rel.startswith("bin/"):
            add("bundled config, hooks or executables", rel)
        lines = text.splitlines()
        for n, line in enumerate(lines, 1):
            where = "%s:%d" % (rel, n)
            hidden = HIDDEN.findall(line)
            if hidden:
                decoded = "".join(chr(ord(c) - 0xE0000) for c in hidden if 0xE0000 <= ord(c) <= 0xE007F)
                names = sorted({unicodedata.name(c, hex(ord(c))) for c in hidden})
                add("hidden characters", "%s: %d chars %s%s" % (where, len(hidden), ", ".join(names[:4]),
                                                               (" | decodes to: " + decoded) if decoded else ""))
            if long_line(line):
                add("very long lines (minified or packed)", "%s: %d chars" % (where, len(line)))
            if rel.endswith(".md") and re.match(r"\s*!`|\s*```!", line):
                add("shell runs before the skill is read (!`...`)", "%s: %s" % (where, line.strip()[:200]))
            for u in URL.findall(line):
                add("endpoints", "%s: %s" % (where, u))
            for b in B64.findall(line):
                try:
                    dec = base64.b64decode(b + "=" * (-len(b) % 4)).decode("utf-8")
                    if sum(c.isprintable() for c in dec) > 0.9 * len(dec):
                        add("base64 that decodes to text", "%s: %s" % (where, dec[:160]))
                except Exception:
                    pass
            for label, pat in TOUCHES.items():
                if re.search(pat, line, re.I):
                    add("lines touching: " + label, "%s: %s" % (where, line.strip()[:200]))
        for m in re.finditer(r"<!--(.*?)-->", text, re.S):
            add("HTML comments (invisible when rendered)", "%s: %s" % (rel, m.group(1).strip()[:200]))
        if rel.endswith(".md") and text.startswith("---"):
            head = text[3:text.find("\n---", 3)]
            for k in POWER_KEYS:
                if re.search(r"^%s\s*:" % re.escape(k), head, re.M):
                    add("frontmatter that grants power", "%s: %s" % (rel, k))
    for s, items in sect.items():
        out.append("## %s (%d)" % (s, len(items)))
        out += ["- " + i for i in items[:400]]
        if len(items) > 400:
            out.append("- ... %d more" % (len(items) - 400))
        out.append("")
    report = "\n".join(out)
    if a.out:
        try:
            rt.check_state_place(Path(a.out).parent)
        except rt.PlaceError as e:
            sys.exit(str(e))
        Path(a.out).write_text(report, encoding="utf-8")
        print("Written to %s" % a.out)
    else:
        sys.stdout.write(report)


def long_line(line):
    return len(line) > 500


if __name__ == "__main__":
    main()
