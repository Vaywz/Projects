#!/usr/bin/env python3
"""List what Claude Code can see from this project: skills, agents, rules, instruction files, hooks, records.

Facts only. It never decides whether two skills conflict; the agent reads the skills and judges.
Usage: python3 -I -B <skill dir>/scripts/inventory.py [project_dir]
"""
import json
import os
import sys
from pathlib import Path

LISTING_CUT = 1536
SKIP_DIRS = {".git", "node_modules", ".quarantine", ".local-state", "__pycache__", ".venv", "venv"}


def frontmatter(path):
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return {}
    if not text.startswith("---"):
        return {}
    end = text.find("\n---", 3)
    if end < 0:
        return {"_broken": "no closing ---"}
    fields, key = {}, None
    for line in text[3:end].splitlines():
        if not line.strip():
            continue
        if line[0] not in " \t" and ":" in line:
            key, _, value = line.partition(":")
            key = key.strip()
            fields[key] = value.strip().strip('"').strip("'")
        elif key:
            fields[key] = (fields[key] + " " + line.strip()).strip()
    return fields


def skills_in(root):
    out = []
    if not root.is_dir():
        return out
    for child in sorted(root.iterdir()):
        md = child / "SKILL.md"
        if child.is_dir() and md.is_file():
            fm = frontmatter(md)
            desc = fm.get("description", "") + " " + fm.get("when_to_use", "")
            out.append({
                "name": fm.get("name") or child.name,
                "folder": str(child),
                "listing_chars": len(desc.strip()),
                "model_invocable": fm.get("disable-model-invocation", "false") != "true",
                "power": {k: fm[k] for k in ("allowed-tools", "hooks", "context", "model") if k in fm},
                "broken": fm.get("_broken"),
            })
    return out


def nested_claude_dirs(project):
    found = []
    for dirpath, dirnames, _ in os.walk(project):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
        if os.path.basename(dirpath) == ".claude" and Path(dirpath) != project / ".claude":
            found.append(Path(dirpath))
    return found


def agents_in(root):
    """Agent definitions (*.md with a name or description in frontmatter) under an agents folder."""
    out = []
    if not root.is_dir():
        return out
    for md in sorted(root.rglob("*.md")):
        fm = frontmatter(md)
        if not fm.get("name") and not fm.get("description"):
            continue
        out.append({
            "name": fm.get("name") or md.stem,
            "tools": fm.get("tools") or "all tools (tools omitted)",
            "power": {k: fm[k] for k in ("disallowedTools", "permissionMode", "hooks", "mcpServers", "skills",
                                          "isolation", "model", "effort", "maxTurns", "memory") if k in fm},
            "broken": fm.get("_broken"),
        })
    return out


def plugin_roots(home):
    """(plugin id, install path) of every installed plugin."""
    roots = []
    reg = home / ".claude" / "plugins" / "installed_plugins.json"
    try:
        data = json.loads(reg.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return roots
    plugins = data.get("plugins", data)
    if isinstance(plugins, dict):
        for pid, entries in plugins.items():
            for e in entries if isinstance(entries, list) else [entries]:
                p = e.get("installPath") if isinstance(e, dict) else None
                if p:
                    roots.append((pid, Path(p)))
    return roots


def records(project):
    rec_dir = project / ".claude" / "inbound-records"
    out = {}
    if rec_dir.is_dir():
        for f in sorted(rec_dir.glob("*.md")):
            fields = {}
            for line in f.read_text(encoding="utf-8", errors="replace").splitlines():
                if not line.strip():
                    break
                k, sep, v = line.partition(":")
                if sep:
                    fields[k.strip()] = v.strip()
            out[f.name] = fields
    return out


def main():
    project = Path(sys.argv[1] if len(sys.argv) > 1 else ".").resolve()
    home = Path.home()
    levels = [("project", project / ".claude" / "skills"), ("personal", home / ".claude" / "skills")]
    for d in nested_claude_dirs(project):
        levels.append(("nested " + str(d.parent.relative_to(project)), d / "skills"))
    plugins = plugin_roots(home)
    own = Path(__file__).resolve().parents[3]  # this plugin, also when loaded with --plugin-dir
    if (own / ".claude-plugin" / "plugin.json").is_file() and all(r.resolve() != own for _, r in plugins):
        plugins.append(("agent-core (this plugin)", own))
    for pid, root in plugins:
        levels.append(("plugin " + pid, root / "skills"))

    all_skills = []
    print("== Skills (level: name, listing characters)")
    for level, root in levels:
        found = skills_in(root)
        if not found:
            continue
        total = sum(s["listing_chars"] for s in found if s["model_invocable"])
        print("-- %s (%s): %d skills, %d listing characters" % (level, root, len(found), total))
        for s in found:
            s["level"] = level
            all_skills.append(s)
            flags = []
            if s["listing_chars"] > LISTING_CUT:
                flags.append("description cut at %d" % LISTING_CUT)
            if not s["model_invocable"]:
                flags.append("user-only")
            if s["power"]:
                flags.append("power: " + ", ".join(sorted(s["power"])))
            if s["broken"]:
                flags.append("frontmatter: " + s["broken"])
            print("   %s (%d)%s" % (s["name"], s["listing_chars"], ("  [" + "; ".join(flags) + "]") if flags else ""))

    print("\n== Same name at more than one level (managed > personal > project; plugins are namespaced)")
    by_name = {}
    for s in all_skills:
        if not s["level"].startswith("plugin"):
            by_name.setdefault(s["name"], []).append(s["level"])
    dupes = {n: l for n, l in by_name.items() if len(l) > 1}
    print("\n".join("   %s: %s" % (n, ", ".join(l)) for n, l in sorted(dupes.items())) or "   none")
    model_total = sum(s["listing_chars"] for s in all_skills if s["model_invocable"])
    print("\n== Listing size: %d characters across %d model-invocable skills" %
          (model_total, sum(1 for s in all_skills if s["model_invocable"])))

    print("\n== Agents (level: name, tools; project > personal > plugin, managed and --agents above all)")
    agent_levels = [("project", project / ".claude" / "agents")]
    for d in nested_claude_dirs(project):
        agent_levels.append(("nested " + d.parent.relative_to(project).as_posix(), d / "agents"))
    agent_levels.append(("personal", home / ".claude" / "agents"))
    for pid, root in plugins:
        agent_levels.append(("plugin " + pid, root / "agents"))
    all_agents = []
    for level, root in agent_levels:
        found = agents_in(root)
        if not found:
            continue
        print("-- %s (%s): %d agents" % (level, root, len(found)))
        for a in found:
            a["level"] = level
            all_agents.append(a)
            flags = []
            if a["power"]:
                flags.append("power: " + ", ".join("%s=%s" % kv for kv in sorted(a["power"].items())))
            if a["broken"]:
                flags.append("frontmatter: " + a["broken"])
            print("   %s: %s%s" % (a["name"], a["tools"], ("  [" + "; ".join(flags) + "]") if flags else ""))
    agents_by_name = {}
    for a in all_agents:
        if not a["level"].startswith("plugin"):
            agents_by_name.setdefault(a["name"], []).append(a["level"])
    adupes = {n: l for n, l in agents_by_name.items() if len(l) > 1}
    print("   same name at more than one level (the first listed wins): " +
          ("; ".join("%s: %s" % (n, ", ".join(l)) for n, l in sorted(adupes.items())) or "none"))

    print("\n== Instruction files")
    cands = [home / ".claude" / "CLAUDE.md"]
    p = project
    while True:
        cands += [p / "CLAUDE.md", p / "CLAUDE.local.md", p / "AGENTS.md", p / ".claude" / "CLAUDE.md"]
        if p.parent == p or p == home:
            break
        p = p.parent
    for dirpath, dirnames, files in os.walk(project):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
        if Path(dirpath) != project:
            cands += [Path(dirpath) / f for f in files if f in ("CLAUDE.md", "AGENTS.md")]
    seen = set()
    for c in cands:
        if c.is_file() and c not in seen:
            seen.add(c)
            print("   " + str(c))

    print("\n== Rules (.claude/rules/; paths = loaded only for matching files)")
    rules_dir = project / ".claude" / "rules"
    rule_files = sorted(rules_dir.rglob("*.md")) if rules_dir.is_dir() else []
    for r in rule_files:
        fm = frontmatter(r)
        print("   %s%s" % (r.relative_to(project).as_posix(), ("  [paths: %s]" % fm["paths"]) if fm.get("paths") else ""))
    if not rule_files:
        print("   none")
    codex = project / ".agents" / "skills"
    if codex.is_dir():
        names = [s["name"] for s in skills_in(codex)]
        print("   Codex skills (.agents/skills/, not read by Claude Code): " + (", ".join(names) or "none"))
        dup = sorted(set(names) & {s["name"] for s in all_skills if s["level"] == "project"})
        if dup:
            print("   same skill in .claude/skills/ and .agents/skills/: " + ", ".join(dup))

    print("\n== Hooks and settings")
    for sp in (home / ".claude" / "settings.json", project / ".claude" / "settings.json",
               project / ".claude" / "settings.local.json"):
        try:
            data = json.loads(sp.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        hooks = data.get("hooks", {})
        events = ", ".join("%s(%d)" % (e, len(v)) for e, v in hooks.items()) or "no hooks"
        extra = [k for k in ("disableAllHooks", "enabledPlugins", "skillOverrides", "permissions") if k in data]
        if "agent" in data:
            extra.append("agent=%s (default main-session agent)" % data["agent"])
        print("   %s: %s%s" % (sp, events, ("; also " + ", ".join(extra)) if extra else ""))
    hook_recs = sorted(f.name for f in (project / ".claude" / "hook-records").glob("*.md"))
    print("   hook records (.claude/hook-records/): " + (", ".join(hook_recs) or "none"))
    git_hooks = project / ".git" / "hooks"
    live = sorted(f.name for f in git_hooks.iterdir() if not f.name.endswith(".sample")) if git_hooks.is_dir() else []
    print("   git hooks in this clone: " + (", ".join(live) or "none"))

    print("\n== Records (.claude/inbound-records/) and entries without one")
    recs = records(project)
    targets = {r.get("target") for r in recs.values()}
    for name, r in recs.items():
        print("   %s: kind=%s target=%s" % (name, r.get("kind"), r.get("target")))
    missing = []
    for claude_dir in [project / ".claude"] + nested_claude_dirs(project):
        for sub in ("skills", "agents", "commands"):
            d = claude_dir / sub
            if d.is_dir():
                for entry in sorted(d.iterdir()):
                    if entry.name.startswith("."):
                        continue
                    rel = entry.relative_to(project).as_posix()
                    if rel not in targets:
                        missing.append(rel)
    print("   without a record: " + (", ".join(missing) if missing else "none"))


if __name__ == "__main__":
    main()
