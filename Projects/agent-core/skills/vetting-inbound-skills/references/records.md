# Inbound records

One file per thing that entered the setup: the project's `.claude/inbound-records/[name].md`. A record is a plain
log, not a key: nothing checks it automatically. It tells a colleague reviewing the pull request where
a skill, agent, command, plugin or server came from and that someone read it before it went in. It is
written by the agent that did the work and contains no personal paths, machine names or private
project names.

`managing-skills`' `inventory.py` lists any entry under `.claude/skills/`, `.claude/agents/` or
`.claude/commands/` that has no record. That is a fact to look into (a teammate's skill arriving by
`git pull`, a skill copied in by hand), not a verdict.

## Format

A header of `key: value` lines, then a blank line, then free text (the report summary).

### `own`: written here through managing-skills

```
kind: own
target: .claude/skills/[name]          (or .claude/agents/[name].md, .claude/commands/[name].md)
made-through: managing-skills
date: YYYY-MM-DD
why: [what it does and the request it came from]
```

Says the content was written here, not brought in. Outside content copied or pasted into it is not
`own`: that goes through `vetting-inbound-skills` and gets a `vetted` record.

### `vetted`: came from outside, through vetting-inbound-skills

```
kind: vetted
target: .claude/skills/[name] | plugin:[name]@[marketplace] | marketplace:[name] | mcp:[server]
source: [URL, package@version or description of the origin]
pinned: [commit sha, version or "tree hash only"]
verdict: accept | accept with changes
user-decisions: [each open decision and the answer]
date: YYYY-MM-DD
source_tree_sha256: [quarantine.py hash of the sanitized folder]   (folder installs)

[Report summary: what it can do, endpoints, what was removed or changed, and why it is acceptable.]
```

Retiring something: delete its entry and its record together and say why in the commit message.
