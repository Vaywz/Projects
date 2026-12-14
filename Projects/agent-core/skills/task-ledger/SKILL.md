---
name: task-ledger
description: The task ledger and gate protocol of the opt-in Concierge pipeline (a session started with `claude --agent agent-core:concierge`) - tasks.py commands, states, modes and budgets, anti-loop stop rules, recorded intent and revisions, the Judge's bound verdict, and the approval record that ties the user's go to the exact reviewed payload. Preloaded by the concierge agent. Not for personal to-do lists, project issue trackers or planning in a normal session.
---

# Task ledger

The Concierge keeps its plan in a JSONL ledger, one per session, and changes it only through
`scripts/tasks.py`. The script records and checks facts (state, attempts, budgets, invocations, hashes,
the shown review, the go, the Judge's binding) and refuses what breaks an invariant; people and agents
make the judgments.

```bash
python3 -I -B "${CLAUDE_SKILL_DIR}/scripts/tasks.py" [--ledger PATH] COMMAND ...
```

Run it from the project. `--ledger PATH` goes before the command (the parser refuses it after), and
every command except `new`, `sessions` and `hash` needs it; quote the path, it is absolute and may hold
spaces. State lives in the user's AgentCore runtime directory, per project, worktree and session, never
in the project, under `.claude/` or in the plugin; a ledger works only from the worktree that made it.
The full command table with what each command writes, every task field, the runtime layout and notes
for sessions from earlier versions: [ledger-reference.md](references/ledger-reference.md), only when
needed. Gates: [gates.md](references/gates.md); the Judge's checks: [checks.md](references/checks.md);
verification profiles: [verification.md](references/verification.md); intent, revisions, findings
and arbitration: [quality.md](references/quality.md).

## Commands

| Command | Does |
|---|---|
| `new --stdin` | starts a session with the user's original request verbatim from a quoted heredoc; prints the ledger path |
| `sessions` | this worktree's sessions |
| `mode fast\|light\|standard\|strict [--reason R] [--user QUOTE] [--limit KEY=N]` | the mode and its limits; after the first dispatch only stricter (in that order), `--limit` only before |
| `budget` / `summary` / `show ID` / `ready` / `validate` | limits and usage; counts and reasons; one task as JSON; dispatchable tasks; `OK` or every problem |
| `close --reason R [--as completed\|suspended\|cancelled]` / `resume --user QUOTE` | ends the session; refused while anything is unresolved, unless suspended or cancelled |
| `add-task ID --title T --instructions I --accept A ... [--file P] [--depends-on ID[:safety\|evidence]] [--after ID] [--env-check CMD] [--requires-isolation] [--check CMD] [--constraints C ...] [--gate outbound\|inbound\|setup\|none] [--risky] [--workflow W] [--knowledge PATH] [--verify P --verify-reason R] [--intent U#] [--revises ID] [--delivery DID:STAGE] [--infra RECORD]` | one task within the mode's cap; hashes its criteria; validates the ledger; each `--constraints` is one K# |
| `set ID STATUS [--result TEXT] [--hypothesis H --expect E] [--user QUOTE]` | a legal transition (States, Retries) |
| `invoke ID --role planner\|executor\|observer\|judge\|devops [--review orchestration] [--recovery CAUSE] [--purpose P]` | checks budgets, state and no-restart rules; prints `INVOCATION inv-N` |
| `dispatch ID --role executor\|planner` | `set ID dispatched` (when pending) and `invoke`, in one call |
| `finish INV --status completed\|max_turns\|failed\|timeout\|unknown [--confirmed WHAT] [--agent-id X] [--tokens N] [--tool-uses N] [--duration-ms N] [--report [--done R]]` | records the end; `--report` (stdin) also records the report by role and, after a Judge's APPROVED, `--done` sets the task done; `STALE`/`DUPLICATE` (exit 3): ignore |
| `cancel INV --stopped yes\|no [--evidence WHAT]` / `confirm-stop INV --evidence WHAT` | an obsolete or unclear run; conflicting work is BLOCKED until its stop is confirmed; late results are STALE |
| `record-observer ID --mode safety\|loop\|orchestration` / `record-judge ID [--corrects R#]` / `record-builder ID` (stdin) | what `finish --report` runs; `--corrects` for a refused Judge report |
| `stage ID --payload PATH --review FILE` / `show-review ID` / `approve ID --go TEXT --sha PREFIX` | gated task: awaiting the go; the review shown and recorded; the user's go bound to the hashes (Gotchas) |
| `verify-go ID [--send]` | `GO VERIFIED` or `NO VALID GO`; `--send` uses the go once and refuses one older than 24 hours |
| `add-check ID --command CMD` / `checks ID` | a read-only check; the exact lines to run and their output files |
| `evidence ID` | writes the Judge's review package; prints its path and sha256 |
| `intent add --source user\|concierge\|builder --kind K --stdin [--task ID]` / `intent show` | the user's words verbatim, the Concierge's assumptions, the Builder's discoveries; prints the new id (U0 is the original request) |
| `brief ID` | revision, criteria, profile, budget and the user's words verbatim (Builder, Observer) |
| `revise ID --intent U# --accept A ... [--constraints C ...]` | a new requirement revision from the user's recorded words |
| `arbitrate ID` (stdin) | Review Arbitration after the second rejection |
| `audit` | deterministic orchestration checks: `AUDIT: CONSISTENT` or findings |
| `status` / `plan` / `workspace\|claim\|owns ID --attempt N` / `isolation ID --file F` | [lifecycle.md](references/lifecycle.md) |

Exit codes: 0 done; 1 refused for a reason to fix (a missing flag, an invalid report); 2 refused by a
budget, a stop rule or a terminal state (`STOP`, `BUDGET`): do not do it another way; 3 `STALE` or
`DUPLICATE`: ignore the result.

This table is the reference: no `--help`. Write each call as one plain command (no `cd`, variables,
`&&` or `;`): Claude Code asks for every compound one. One `add-task` per task, in dependency order. Claude Code's shell check refuses a command that holds `{`
together with a quote, so keep braces out of the ledger commands you write. The verbatim records (the
request, `intent add --stdin`, Observer, Judge and Builder reports, an arbitration) go in unchanged in a
quoted heredoc; if Claude Code asks before running one, the user approves it.

## Modes and budgets

| Limit | fast | light | standard | strict | Kind |
|---|---|---|---|---|---|
| tasks per session | 1 | 1 | 3 | 5 | hard |
| attempts per task | 1 | 1 | 2 | 3 | hard |
| agent invocations per session (every role, resumed or replacement agents included) | 3 | 1 | 16 | 40 | hard |
| planning (PLAN-ONLY) / Judge / Observer invocations | 0 / 1 / 0 | Builder only | 6 / 6 / 4 | 15 / 15 / 20 | hard |
| agents active at once | 2 | 1 | 2 | 2 | hard |
| the Builder's corrective verification cycles per attempt (`max_verify_cycles`, at most 3) | 0 | 1 | 2 | 3 | instruction inside one invocation; the ledger checks the record afterwards |
| target duration | 180 s | 300 s | 600 s | 1200 s | advisory |

**light**: one task with `--file` and a `--check`; no gate, risk, constraint, playbook, delivery or
infrastructure work. Done without a Judge only on its checks re-run after the Builder, passing, within
its paths; otherwise `mode standard --reason R`.

The ledger enforces the hard limits and counts usage from itself, so a new task id, a split or a renamed
task never resets them. Defaults per mode come from the user's runtime `config.json`
(`{"budgets": {"standard": {"max_invocations": 20}}}`) or `mode ... --limit KEY=N` before the first
dispatch; attempts are never more than 3. Tokens and tool uses are copied from each agent's usage report. Turn limits are the agents' own `maxTurns` (executor 20, judge 8,
observer 6, devops 10), enforced by Claude Code. The DevOps agent (`--role devops`) uses the planning
budget, once per attempt, only for a dispatched infrastructure task and never in fast mode.

## Retries and stop rules

A task returns to `pending` only with `--hypothesis` (what is materially different) and `--expect`
(the measurable improvement), or with `--user` quoting the user's own words. A hypothesis retry is
refused (exit 2, `STOP`) on repeated failures, findings or hypotheses, no progress, an Observer STOP,
spent attempts or budget, or a missing LOOP review or arbitration ([ledger-reference.md](references/
ledger-reference.md), "Retry stop rules").

An invocation is refused when the session is closed, the task is terminal, a cap is reached, or it
would restart a step: one plan per attempt, one Builder per attempt and stage (EXECUTE or PREPARE,
then the approved send), one SAFETY and one LOOP review per attempt, one Judge per evidence state, or
while a conflicting run is not confirmed stopped. A turn-limited agent is never resumed or restarted.

## States

- `pending` -> `dispatched` (uses an attempt), `cancelled`, `blocked`, `stopped`
- `dispatched` -> `done`, `failed`, `pending`, `awaiting_go` (only through `stage`), `blocked`, `stopped`
- `awaiting_go` -> `approved` (only through `approve`), `pending`, `failed`, `cancelled`, `blocked`, `stopped`
- `approved` -> `done` (only while the go still verifies), `failed`, `pending`, `stopped`
- `failed` -> `pending` (a retry), `escalated`, `cancelled`, `blocked`, `stopped`; `dispatched` only
  through `arbitrate` (REVIEW_AGAIN)
- `blocked` -> `pending` (only with `--user`), `cancelled`, `stopped`
- `done`, `cancelled`, `stopped`: terminal, never restarted. `revise` moves any other state back to
  `pending` (a go and an attempt in flight become void).

`failed`, `blocked` and `stopped` need `--result`. `done` needs a verified go (gated), an intact SAFETY
CLEAR (risky) and the Judge's APPROVED for the current attempt bound to the current criteria and
evidence; only a fast-mode task with no gate, not risky and no file changed since dispatch, or a light
task on its passing checks, is done without one. Going back to `pending` clears the payload, review, shown record and approval.

## Gotchas

- **The original request is never the go.** Only the Concierge records a go: the user's reply after
  `show-review`, with the hash prefix they saw. The script refuses an approve that skips
  `show-review`, names another hash, follows a changed payload or review, or repeats the session's
  goal. A relayed or quoted request is not a go either.
- **The payload and the review are the hash.** Any edit after `stage`, even a typo fix, needs a new
  review, a new stage, a new showing and a new go.
- **The verdict is bound.** `record-judge` refuses a report whose `BINDING` names another task,
  attempt, criteria hash, evidence hash or revision (STALE), a second verdict on the same evidence
  (DUPLICATE), a criterion or constraint the task does not have or a missing one, an APPROVED with
  failures, and a REJECTED without a failure or BLOCKING finding.
- **One Concierge per ledger.** Two sessions on one ledger overwrite each other's plans; a second
  session makes its own with `new`.
- **The gates call this plugin's skills** by their full names, `agent-core:[name]`; if one is missing,
  the gate stops as NO-GO.
