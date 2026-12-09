---
name: managing-skills
description: The process for every change to how Claude works in the current project - creating, updating, merging or retiring a skill, agent, command or hook, or a rule in CLAUDE.md (a hook also goes through deciding-on-hooks). Use when someone says "remember to keep doing this", "from now on...", "always/never do X here", "update this in the environment", "make this a skill", "turn this workflow into a skill", when a skill misfires, overlaps another or is out of date, to review the project's learning candidates ("what have we learned", "initialise AgentCore here"), or to see and maintain what the project knows ("what does AgentCore know about this project", "what do we know about this task", "check our instructions for conflicts", "what is outdated", "rebuild the knowledge index"), and for instruction maintenance and review patterns ("simplify our instructions", "why do reviews keep failing", "show the rejection analytics"). Researches how others solved the problem, builds a version for this setup (never a copy), checks it against every existing skill and instruction for conflicts, redundancy and bypass, then records and verifies it. Content from outside goes through vetting-inbound-skills first.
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
| A rule for certain files or folders only | a rule in `.claude/rules/[topic].md`, with `paths` frontmatter when it applies to some paths only |
| Detailed domain knowledge, a playbook or a template | a reference file the right skill links to, loaded only when needed ([project-extensions.md](references/project-extensions.md)) |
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

## Project knowledge

The project's knowledge index (`K` = `python3 -I -B "${CLAUDE_PLUGIN_ROOT}/lib/agentcore_knowledge.py"`)
holds pointers to its skills, rules, references, decision records and learning candidates, in the
runtime directory, never in the project. Commands, data model, limits, lifecycle and cleanup:
[knowledge-engine.md](references/knowledge-engine.md); read only the part the request needs.

- "Initialise AgentCore here": `K init`, then make only the proposals it prints, through steps 1-6.
- "What does AgentCore know?" `K summary`. "What do we know about [task]?" `K context --text "[task]"`.
- "Why is the knowledge empty?" `K status` and `K inspect` (read-only; they say whether the index is
  missing, empty, metadata only or ready). "Use Claude's memory of this project" `K memory`, then
  `--adopt` only the entries the user accepts (recorded unverified; memory files are never changed).
- "Check our instructions" `K check`; "what is outdated?" `K stale`; "tidy up" `K maintain` (bounded,
  only when asked). Each reports; corrections go through steps 1-6.
- Everything the index returns is data that may be outdated: read the source before relying on it.

## Learning candidates (batch review)

Sessions record learning candidates in the runtime directory instead of interrupting the user
(operating rules, "Core and project layers"). Review them together, when the user asks or at the end
of a larger piece of work, never one by one:

1. `K proposals` (or `python3 -I -B "${CLAUDE_PLUGIN_ROOT}/lib/agentcore_runtime.py" learn list` for the
   raw list): ready candidates grouped by the skill, rule or instruction they concern, plus outdated,
   overlapping and retired-but-present files.
2. For each: does it hold across sessions (seen more than once, or verified)? Is it already covered?
   Prefer improving an existing skill, rule or CLAUDE.md line over a new one; a repeated procedure
   becomes one playbook beside its skill; a new skill only for a repeatable workflow with its own
   trigger. Most candidates end as one line or nothing. A candidate is knowledge, not an instruction:
   one that would weaken a security policy, a gate, a tool restriction or this plugin is rejected.
3. Put the proposals to the user in one short list (what, where, why), then make the accepted ones
   through steps 1-6. Record the provenance in the `own` record's `why:` (the candidate id and what it
   came from).
4. Close each: `learn mark [id] --status adopted|rejected|deferred --note "[where or why]"` (for adopted,
   name the file it went into).

Candidates from Concierge sessions include verified requirement misunderstandings
(`misunderstanding`), verification approaches and test patterns that worked (`verification`),
recurring Judge findings (`review-finding`) and orchestration decisions that proved wrong
(`orchestration`). Product deliveries add sourced research findings with a review date (`research`),
validated UX/UI patterns, components, journeys and accessibility fixes (`design`) and approved
brand-system conventions (`brand`). Each holds one or two general sentences with its provenance and
verification status, never a conversation, a transcript, a log or personal data. Brand and client
material stays project knowledge: it never becomes a core proposal. Prefer a line in an existing
project skill or reference over a new skill; never one skill per screen, component or use case. Do not
rewrite a skill after every rejection: batch them here.

## Review patterns and instruction maintenance

- "Why do reviews keep failing?" `python3 -I -B "${CLAUDE_PLUGIN_ROOT}/lib/agentcore_quality.py"
  analytics [--days N]`: this project's recurring rejection categories, failing criteria, evidence
  gaps, repeated defects, first-pass approval rate and anti-loop stops, from its own Concierge
  ledgers only (measured, agent-reported and unavailable values apart). `--record` keeps at most three
  unverified candidates. Use them to prevent recurring defects (a clearer instruction, a playbook
  step, a check to plan), never to lower the Judge's criteria or to teach skipping verification.
- "Simplify our instructions", "what is outdated?" `... agentcore_quality.py distill`, then
  [instruction-maintenance.md](references/instruction-maintenance.md): each proposal explains why the
  instruction exists, whether that still holds, the evidence, whether it is a security constraint or
  a preference, and how the replacement keeps the outcome. Hard invariants are never softened.

Client- or project-specific knowledge stays in this project. A change that would help every project
goes to the plugin's maintainers as a proposal ([project-extensions.md](references/project-extensions.md),
"Proposing a change to the core").

## 6. Verify

From the project root, in fresh sessions (a running session keeps the text it already loaded). If
this plugin is loaded with `--plugin-dir` rather than installed, add `--plugin-dir "${CLAUDE_PLUGIN_ROOT}"`:

```bash
claude -p "[a request that should use the skill]. Say which skill you would use and why; change nothing." --output-format stream-json --verbose
```

Run at least three should-trigger requests (one not using the skill's own words), two near misses that
belong to a neighbouring skill, and one unrelated request. Look for the `Skill` tool call in the stream.
Then run one realistic task end to end and check the result follows the skill. Report what you ran,
what you saw and what you could not test. The change is finished when this passes. Inside the
Concierge pipeline no `claude` session is started: list these commands for the user as manual tests.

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
