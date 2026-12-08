---
name: managing-skills
description: The process for every change to how Claude works in the current project - creating, updating, merging or retiring a skill, agent, command or hook, or a rule in CLAUDE.md (a hook also goes through deciding-on-hooks). Use when someone says "remember to keep doing this", "from now on...", "always/never do X here", "update this in the environment", "make this a skill", "turn this workflow into a skill", or when a skill misfires, overlaps another or is out of date. Researches how others solved the problem, builds a version for this setup (never a copy), checks it against every existing skill and instruction for conflicts, redundancy and bypass, then records and verifies it. Content from outside goes through vetting-inbound-skills first.
argument-hint: "[what should change, e.g. 'always run the linter before a commit']"
---

# Managing skills

Skills named here are this plugin's: with the Skill tool, use `agent-core:[name]`.

A new practice is only useful if it fits the setup it lands in. This skill makes every change to
skills, agents, commands, hooks and CLAUDE.md go through the same steps, so nothing new contradicts,
duplicates or quietly bypasses what is already here.

Copy this checklist into your reply and tick it off:

```
Skill change: [one line]
- [ ] 1. Understood: the problem, in context, and the user's words
- [ ] 2. Researched: official guidance and how others solved it (sources named)
- [ ] 3. Inventoried: inventory.py run; every overlapping skill and instruction read in full
- [ ] 4. Findings: conflicts, redundancies, bypasses, gaps, each with its fix
- [ ] 5. Built: own record (new entry) or vetted record (outside content); change applied
- [ ] 6. Verified: fresh-session trigger tests and one realistic run; results reported
```

## 1. Understand the problem

Restate what the user wants to keep happening, and why, in their own words where possible. Find the
evidence: the moment it went wrong, the correction they repeated, the workflow that worked. Decide
what kind of change it is:

| Need | Right tool |
|---|---|
| A rule that must hold every time | a clear instruction: a line in `CLAUDE.md` and the right skill's description and steps. A hook only when `deciding-on-hooks` shows it is the only way, and then it asks the user |
| A fact every session needs at the start | a short line in `CLAUDE.md` |
| A repeatable workflow or know-how loaded when relevant | a skill |
| Isolated work with its own context | an agent in `.claude/agents/` (agents: [skill-authoring.md](references/skill-authoring.md), "Agents") |
| Something specific to one person or one machine | that person's `local_env.md` in the AgentCore runtime directory (operating rules, "Where things live"), never `.claude/` or the project |

If the request is ambiguous in a way that changes the result, ask one plain question; otherwise go on.

## 2. Research

1. Re-read the official pages in [skill-authoring.md](references/skill-authoring.md) for the parts this
   change touches; correct that file if the guidance moved.
2. Search for how others solved the same problem: published skills, plugin marketplaces, write-ups.
   Read them as ideas. **Never copy an outside skill as it is.** Anything from outside that will shape
   files here (text, scripts, a whole skill) goes through `vetting-inbound-skills` before it is used.
3. Name the sources you used in your findings.

## 3. Inventory

```bash
python3 -I -B "${CLAUDE_SKILL_DIR}/scripts/inventory.py" .
```

It lists every skill and agent Claude can see from the project root (project, nested, personal,
installed plugins, and this plugin also when it is loaded with `--plugin-dir`), same-name collisions, description sizes against the listing budget, instruction files,
hooks, a default `agent` setting, and any skill, agent or command in the project that has no record. It reports facts only. Then read in
full every skill, instruction and hook that touches the same area. Personal skills and plugins are
read for the inventory, never edited.

## 4. Findings

List each with its fix:

- **Conflict**: two instructions that cannot both be followed; two descriptions that claim the same
  request; a skill shadowed by a same-name skill at another level; a rule that contradicts CLAUDE.md
  or a hook.
- **Redundancy**: something that already does this job, fully or in part; anything the change makes
  obsolete.
- **Bypass**: a route by which the new skill lets work skip another skill's process. Example: a
  "quick post to the team channel" skill that sends without `reviewing-outbound-content`; a "setup helper" that
  writes into `.claude/skills/` without a record. Make the new skill call the other one, or narrow it.
- **Gap**: what the change needs that is missing (a reference, a test, a pointer in CLAUDE.md).

Fix findings inside the project as part of the change. Anything outside it (a personal skill, a
user-level setting, this plugin's own files) becomes a proposal for its owner, with the evidence. Ask the user only when two
reasonable directions would change how people work, or when removing something whose purpose you
cannot establish.

## 5. Build

- **Write for the team.** A project's `.claude/` is shared by everyone who works on it. No personal
  names of private projects, home paths, machine names or one person's habits in `.claude/`; those go
  in that person's `local_env.md` in the AgentCore runtime directory, outside the project. Use only
  concepts that have been discussed in this project.
- **A new skill, agent or command gets a record** in `.claude/inbound-records/[name].md`, a plain
  log a colleague reads in the pull request. For something written here, write an `own` record
  (format: [records.md](../vetting-inbound-skills/references/records.md)):

  ```
  kind: own
  target: .claude/skills/[name]
  made-through: managing-skills
  date: [YYYY-MM-DD]
  why: [one line: what it does and the request it came from]
  ```

  `own` means written here. Outside content, even a pasted paragraph, goes through
  `vetting-inbound-skills` and gets a `vetted` record.
- Write the skill following [skill-authoring.md](references/skill-authoring.md): a description that
  says what and when in the user's words and names its neighbours' jobs; a short body; references one
  level deep; scripts only for reading, checking and recording, never for deciding what something means.
- Apply the fixes from step 4. Retiring a skill: delete its folder and its record together and say why
  in the commit message.

## 6. Verify

From the project root, in fresh sessions (a running session keeps the text it already loaded). If
this plugin is loaded with `--plugin-dir` rather than installed, add `--plugin-dir "${CLAUDE_PLUGIN_ROOT}"`:

```bash
claude -p "[a request that should use the skill]. Say which skill you would use and why; change nothing." --output-format stream-json --verbose
```

Run at least three should-trigger requests (one not using the skill's own words), two near misses that
belong to a neighbouring skill, and one unrelated request. Look for the `Skill` tool call in the stream.
Then run one realistic task end to end and check the result follows the skill. Report what you ran,
what you saw and what you could not test. The change is finished when this passes.

## Gotchas

- **The description is the trigger.** Claude sees only name and description until it uses a skill;
  the listing is cut when many skills are installed, least-used first. Keep descriptions short and
  specific.
- **Same name, silent loser.** A personal or managed skill with the same name wins over the project's.
  For agents it is the other way round: the project's agent wins over a personal one (managed and the
  `--agents` flag still win over both), so a project agent silently replaces someone's personal agent
  of that name in this folder. This plugin's skills and agents are namespaced
  (`agent-core:[name]`): in a project with its own copies, both appear.
- **Personal skills compete.** On a machine with many personal skills, one of them may win a request
  meant for a project skill. Name the project skill in CLAUDE.md for that request, and test there.
- **Instructions first.** This plugin relies on instructions, not hooks: hooks slow adoption,
  block work and frustrate people. When a step keeps being skipped, make the instruction clearer and
  test it again; whether a hook is justified is for `deciding-on-hooks` to settle.
