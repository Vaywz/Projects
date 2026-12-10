#!/usr/bin/env python3
"""The plugin-controlled part of the initial context, measured from the plugin's own files (no model, no network).

    python3 -B tests/context_size.py [--plugin DIR] [--json]

What Claude Code puts into context from this plugin, by where it appears:

  every session      the nine skill descriptions (the Skill tool's listing) and the five agent descriptions (the
                     Agent tool's listing), in any project where the plugin is enabled
  Concierge session  the concierge prompt and the skills its frontmatter preloads, on top of the above
  each subagent      its prompt and the skills its frontmatter preloads, every time it is invoked

Characters are exact. Tokens are an ESTIMATE (characters / 4, the rule of thumb for English prose); the real count
depends on the tokenizer and is not measured here. Claude Code's own system prompt, tool definitions, other plugins,
CLAUDE.md files and memory are outside this plugin and are not counted. Point --plugin at another copy (an earlier
version) to compare.
"""
import argparse
import json
import re
from pathlib import Path


def split(path):
    text = path.read_text(encoding="utf-8")
    m = re.match(r"^---\n(.*?)\n---\n?(.*)$", text, re.S)
    fm_text, body = (m.group(1), m.group(2)) if m else ("", text)
    fm, key = {}, None
    for line in fm_text.splitlines():
        if re.match(r"^\s+- ", line) and key:
            fm.setdefault(key, []).append(line.strip()[2:].strip().strip('"'))
        elif ":" in line and not line.startswith(" "):
            key, _, v = line.partition(":")
            key = key.strip()
            fm[key] = v.strip() if v.strip() else []
    return fm, body


def measure(plugin):
    plugin = Path(plugin)
    skills = {}
    for d in sorted((plugin / "skills").iterdir()):
        if (d / "SKILL.md").is_file():
            fm, body = split(d / "SKILL.md")
            skills[d.name] = {"description": len(fm.get("description", "")), "body": len(body)}
    agents = {}
    for f in sorted((plugin / "agents").glob("*.md")):
        fm, body = split(f)
        pre = [s.split(":", 1)[-1] for s in (fm.get("skills") or []) if isinstance(fm.get("skills"), list)]
        preload = sum(skills.get(s, {}).get("body", 0) for s in pre)
        agents[f.stem] = {"description": len(fm.get("description", "")), "body": len(body), "preloads": pre,
                          "preloaded_chars": preload, "startup_chars": len(body) + preload}
    listing = sum(s["description"] for s in skills.values()) + sum(a["description"] for a in agents.values())
    out = {"plugin": str(plugin), "skills": skills, "agents": agents,
           "every_session_listing_chars": listing,
           "concierge_session_chars": listing + agents.get("concierge", {}).get("startup_chars", 0)}
    out["subagent_startup_chars"] = {k: v["startup_chars"] for k, v in agents.items() if k != "concierge"}
    return out


def est(n):
    return "%6d chars ~%5d est. tokens" % (n, (n + 3) // 4)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--plugin", default=str(Path(__file__).resolve().parents[1]))
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    m = measure(a.plugin)
    if a.json:
        print(json.dumps(m, indent=2))
        return 0
    print("plugin: %s  (tokens are estimates: characters / 4)" % m["plugin"])
    print("every session (skill + agent descriptions): %s" % est(m["every_session_listing_chars"]))
    print("Concierge session start (listing + prompt + preloads): %s" % est(m["concierge_session_chars"]))
    for name, a_ in m["agents"].items():
        print("  agent %-10s prompt %s; preloads %s = %s" % (name, est(a_["body"]), ",".join(a_["preloads"]) or "-",
                                                         est(a_["startup_chars"])))
    for name, s in m["skills"].items():
        print("  skill %-28s description %5d chars, body %s" % (name, s["description"], est(s["body"])))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
