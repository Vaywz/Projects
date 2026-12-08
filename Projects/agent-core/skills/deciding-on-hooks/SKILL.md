---
name: deciding-on-hooks
description: In a project using the agent-core plugin, the skill for every proposal to add, change, keep or debug a hook - a Claude Code hook in the project's .claude/settings.json or a skill's frontmatter, a plugin's bundled hook, a git hook, a permission deny rule - and for "should we enforce this", "add a hook that blocks X", "make it impossible to", "add a guard", "automatically stop Claude from". Here instructions do the work. A hook is a last resort, used only when it is proven the only way to the outcome, and then it asks the user to decide instead of blocking the action. Use it instead of the general settings skill's advice that automated behaviour needs a hook. Changes go through managing-skills.
argument-hint: "[what should be enforced, and why]"
---

# Deciding on hooks

Skills named here are this plugin's: with the Skill tool, use `agent-core:[name]`.

The rule here: **we rely on instructions to do the work, not hooks.** Hooks slow adoption, block work
and frustrate users. A hook is used only when it is proven to be the only way to the outcome, and even
then it **triggers a user decision; it does not block the action.**

```
Hook question: [what someone wants enforced]
- [ ] 1. Outcome named: what should happen, what goes wrong now, with evidence
- [ ] 2. Instruction written or strengthened, and tested in fresh sessions
- [ ] 3. Proof checked: is a hook really the only way?
- [ ] 4. If yes: a hook that asks the user, never one that blocks
- [ ] 5. Record written with the proof; change made through managing-skills
```

## 1. Name the outcome

Restate what the person wants to happen and why, and find the evidence: the session where it went
wrong, the step that was skipped. "Block X" is usually a way to get an outcome ("nothing leaky leaves",
"no unvetted skill gets in"); work from the outcome.

## 2. Instruction first

Put the rule where the agent reads it at the right moment:

- a short line in `CLAUDE.md` that names the skill for the situation, for a rule every session needs;
- the trigger words in the right skill's `description` ("Use before any push, email, upload…"), so the
  skill loads on ordinary phrasing;
- a clear step in the skill's checklist, with what done looks like.

Then test it as `managing-skills` step 6 describes: fresh `claude -p` sessions, ordinary phrasing,
near misses. If the agent follows it, you are done: no hook.

## 3. The proof a hook needs

A hook is justified only by one of these, shown with evidence rather than imagined:

- **No instruction can address it.** The thing happens outside anything the agent reads or decides,
  for example an event the agent never sees.
- **Agents are shown not following the instruction.** Fresh-session runs, or real sessions, where the
  instruction was present and clear and the agent still skipped it, and strengthening the wording
  did not fix it. Name the runs.
- **The damage would be irreparable.** Not "bad" or "annoying to undo": something that cannot be taken
  back once it happens. Say what, and why it cannot be undone.

"It could happen" is not proof. One forgotten step is a reason to improve the instruction, not to add
a hook. Without proof, do not offer a hook as one of the options; offer to gather the proof instead
(the fresh-session tests of step 2). A setting on a remote (for example branch protection on GitHub) is not a hook on anyone's
machine and is the better control when the rule must hold for every person and tool.

## 4. If a hook is justified: it asks, it does not block

The hook brings the decision to the user and lets them go on:

- Prefer a permission `ask` rule in `.claude/settings.json` (`"permissions": {"ask": ["Bash(git push:*)"]}`):
  Claude Code asks the user before that tool call runs. No script needed.
- When the decision needs context, a `PreToolUse` hook that returns
  `"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "ask", "permissionDecisionReason": "[why the user is asked]"}`.
  The reason tells the user what to look at.
- Never a blocking hook: no `"permissionDecision": "deny"`, no `"decision": "block"`, no exit code 2,
  no `"continue": false`, and no permission `deny` rule, which blocks just as a hook does.
- A git hook cannot ask inside a Claude session. Use a warning that does not fail the command, or the
  remote-side setting.
- In a non-interactive run (`claude -p`, scheduled jobs) there is nobody to ask, so an `ask` stops the
  action there. Say so in the record.

Keep the hook small: it reads facts and asks. Deciding what something means stays with the agent and
the user.

## 5. Record it

Every hook in the project has its record in the project's `.claude/hook-records/[name].md`:

```
hook: [name]
where: [.claude/settings.json PreToolUse, matcher ... | permissions.ask ... | git hook ...]
outcome: [what it protects, in the requester's words]
proof: [which of the three in step 3, with the evidence: runs, sessions, why the damage is irreparable]
instruction tried: [the instruction and the runs where it was not followed]
asks the user: [what the user sees and decides]
date: YYYY-MM-DD
made-through: managing-skills
```

When the proof stops holding (the instruction now works, the risk went away), remove the hook and its
record together.

## Existing hooks and hooks from outside

- **Debugging a hook** starts with: should it exist? Check its record and the proof. A hook without a
  record, or one that blocks, is changed to ask or removed, with the user.
- **A hook brought in** by a plugin, a skill's frontmatter or someone's settings goes through
  `vetting-inbound-skills` and this skill: a blocking hook is removed or changed to ask.
- **An agent's `tools` list is its job description, not a guard.** Giving the plugin's checking
  agents (the Judge, the Observer) only Read, Glob and Grep describes their role: they read, and the
  Concierge hands them the ledger's evidence. It stops no person and no other session, so it needs no
  proof here. `disallowedTools` and permission `deny` rules are not used for
  agents: a `disallowedTools` entry with a command pattern removes the whole tool, and a deny rule
  blocks like a hook. Limits on what an agent runs in Bash stay instructions.
- **Personal hooks** in a user's own `~/.claude/settings.json` are theirs. Do not edit them; if one gets
  in the way of work here, tell the user.
