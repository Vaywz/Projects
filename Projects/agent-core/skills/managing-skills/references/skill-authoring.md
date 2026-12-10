# Writing skills for a project using this plugin

Checked 2026-11-26 against the sources at the end. Where an official page disagrees with this file,
the page wins and this file is corrected.

## Contents
- Limits that bite
- Where skills come from, and which one wins
- Frontmatter worth knowing
- Description
- Body
- Testing
- Agents
- Sources

## Limits that bite

| Item | Limit |
|---|---|
| `name` | lowercase letters, digits, hyphens; up to 64 characters |
| `description` + `when_to_use` in the listing | cut at 1,536 characters per skill |
| Whole skill listing | about 1% of the context window; least-used skills lose their description first |
| `SKILL.md` body | aim for under 500 lines; move detail to referenced files |

A misspelt frontmatter key is ignored without a warning. Broken YAML leaves the skill callable by
`/name` but never chosen by Claude on its own.

## Where skills come from, and which one wins

Managed (organisation) beats personal (`~/.claude/skills/`) beats project (`.claude/skills/`), with no
warning. Skills in `.claude/skills/` of a subfolder load when Claude works in that subfolder. Plugin
skills are namespaced (`plugin:name`) and never collide. New skill folders are picked up live.

## Frontmatter worth knowing

- `description` (what and when), `when_to_use` (extra trigger text, shares the 1,536 limit).
- `disable-model-invocation: true` for actions only a person should start.
- `user-invocable: false` for background knowledge that is not a command.
- `allowed-tools` pre-approves tools while the skill runs; it restricts nothing. Avoid it in shared
  skills unless the job needs it, and never `Bash(*)`.
- `context: fork` runs the skill in a subagent. `hooks` adds hooks while the skill is active.
- A `` !`command` `` line in a skill runs in the shell before Claude reads the skill. Do not use it in
  shared skills.

## Description

Third person. What it does, then when to use it, in the words people actually say. Name the
neighbouring skill's job when two are close ("Outbound only; checking content coming in is
vetting-inbound-skills"). Specific beats complete: the description is a trigger, not a summary.

## Body

- Write only what Claude would not do well by default; it is already capable.
- Put the most important instructions first. Give one default, not a menu.
- A checklist for multi-step processes, with a clear "done" for each step.
- A **Gotchas** section: real failure points, added when they happen.
- Scripts gather evidence, check records and perform exact operations. A script that decides what
  something means (is this safe, is this outbound, is this the same skill) is a defect: give the agent
  the evidence and a sentence instead.
- Paths with forward slashes, relative to the project root; a plugin's own scripts through
  `${CLAUDE_SKILL_DIR}` (in a SKILL.md) or `${CLAUDE_PLUGIN_ROOT}` (in an agent). No personal paths or names.

## Testing

Evaluate before polishing: run the task without the skill, note what goes wrong, write three
scenarios, then compare with and without the skill. Develop with two sessions: one edits, a fresh
one uses the skill. Trigger tests: three should-trigger requests, two near misses, one unrelated.

## Agents

Checked 2026-12-08 against the subagents page.

- **Which one wins.** Managed, then the `--agents` flag, then project `.claude/agents/`, then personal
  `~/.claude/agents/`, then plugins. The reverse of skills for project and personal.
- **What a subagent gets.** The CLAUDE.md files the main session loads, the MCP servers, and the
  main session's permission mode. In auto, `acceptEdits` or `bypassPermissions` mode its own
  `permissionMode` is ignored. It can use any skill through the Skill tool; `skills:` only preloads.
  It cannot talk to the user: whatever needs the user goes back to the main session.
- **`tools`** is an allowlist; omitted, the agent gets every tool. `disallowedTools` is applied first.
  A command pattern there (`Bash(git push *)`) removes the whole tool. Command-level limits need
  permission deny rules, which this plugin does not use (`deciding-on-hooks`), so they stay
  instructions. `Agent(type, ...)` in `tools` limits which agents it may start, but only for an agent
  run as the main session with `claude --agent`. Plugin agents are named `[plugin]:[name]`; the
  Concierge lists `Agent(agent-core:executor, ...)`, a form to confirm on first launch.
- **`claude --agent [name]`** makes the agent the main session: its body replaces the default system
  prompt, CLAUDE.md still loads. Never set `agent` in the shared `.claude/settings.json`: that changes
  every teammate's sessions.
- **No field keeps an agent manual-only.** Claude delegates by `description`; say in it who
  dispatches the agent and that it is not for general use, and test with near misses.
- **Plugins** ignore an agent's `hooks`, `mcpServers` and `permissionMode`; this plugin's agents use
  none of them. A plugin cannot ship a CLAUDE.md: its standing rules live in the `operating-rules`
  skill, which the agents that act preload through `skills`; a read-only agent carries the part its role
  needs in its own prompt, so it does not load rules it cannot break.

## Sources

- Claude Code skills: https://code.claude.com/docs/en/skills
- Skill authoring best practices: https://platform.claude.com/docs/en/agents-and-tools/agent-skills/best-practices
- Anthropic `skill-creator` (evals with and without the skill, near-miss trigger tests):
  https://github.com/anthropics/skills/tree/main/skills/skill-creator
- Claude Code hooks (read with `deciding-on-hooks` first): https://code.claude.com/docs/en/hooks
- Claude Code subagents: https://code.claude.com/docs/en/sub-agents
- Claude Code permission modes (print-mode denials): https://code.claude.com/docs/en/permission-modes
