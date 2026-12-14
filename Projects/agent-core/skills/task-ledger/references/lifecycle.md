# Agent lifecycle, resources, closing and work plans

The reference for what happens around an invocation: how a run ends, how its stop is known, what it
owns, how a refused review recovers, how a session ends and how large work continues. Read it when an
agent ends unclearly, a report is refused, a session must end with work open, or work spans sessions.
The Concierge's prompt keeps the invariants; this file has the procedure.

## What Claude Code provides (checked against its documentation)

- Subagents started from the main conversation run in the background by default; the result arrives
  as a completion notification with the agent's id. The Concierge waits for that notification and
  never polls or loops to watch an agent.
- `TaskStop` requests the stop of a running background task or named agent. What it returns, and
  whether a stop is confirmed, is not documented: record what it showed, word for word.
- `/tasks` lists running and finished tasks; the user can select one and stop it.
- An agent that reaches its `maxTurns` returns output marked as partial. Agents are not told how many
  turns remain.
- Claude Code's sandbox (macOS, Linux, WSL2 only; off by default) restricts commands and their child
  processes; native Windows runs commands unsandboxed. AgentCore cannot isolate a Builder's shell
  activity by itself.

## Invocation states

`T invoke` records an invocation as active (requested and dispatched; the ledger cannot see when it
starts running). Its end is one of:

| Recorded | Meaning | Settled? |
|---|---|---|
| `completed`, `failed` | the agent returned | yes |
| `max_turns`, `timeout`, `unknown` | it ended unclearly: the turn limit, no result in time, no notification | only with `--confirmed` evidence or `confirm-stop` |
| cancelled, `--stopped yes --evidence` | TaskStop showed the stop | yes |
| cancelled, `--stopped no` | the stop was requested, not confirmed | no, until `confirm-stop` |
| late result | a report after a cancellation or unclear end | recorded, never accepted (STALE) |

`T status` names each state: dispatched (recorded as running), stop requested not confirmed, turn
limit with cancellation unconfirmed, ORPHANED (its attempt or revision is gone), stale result ignored,
late report.

**A stop is known only from Claude Code:** the completion notification, TaskStop's result or what
`/tasks` shows. Never from elapsed time, silence or an agent's own words. Record it:

```
T finish inv-N --status max_turns --confirmed "[TaskStop or /tasks: not running (status: completed)]"
T cancel inv-N --stopped yes --evidence "[TaskStop's result]"
T confirm-stop inv-N --evidence "[what /tasks or the notification showed]"
```

Since rc.4 the ledger classifies the quoted text and records the kind (`stop_kind`). Text proves no
process ended; the classification only keeps a weak quote from counting as a stop:

| Kind | Recorded when | Settles the run |
|---|---|---|
| `native-completion` | `finish completed\|failed`; or the quote shows a terminal status of its own: "status: completed" from TaskStop or `/tasks` | yes |
| `confirmed-cancellation` | the quote shows it was stopped, killed or cancelled ("TaskStop: stopped", `/tasks` showing it stopped) | yes |
| `stop-requested` | `cancel --stopped no` | no, until `confirm-stop` |
| `ambiguous` | `cancel --stopped yes` or `finish --confirmed` quoting only a bare "not running", a turn limit or the completion notification, even for a `max_turns` end | no, until `confirm-stop` |
| `unconfirmed` | an unclear end recorded without `--confirmed` | no, until `confirm-stop` |

A quote that says the run is still going, or shows no end at all (time, silence, a guess), is refused
with nothing recorded. `confirm-stop` takes only a cancellation or a completion. A late report after
a native completion contradicts nothing; after a confirmed cancellation it shows the confirmation was
wrong, and `T audit` says so.

While an invocation is not settled, the ledger refuses (exit 2, BLOCKED) a new attempt of that task,
its evidence, and another task's Builder or Judge that shares its files or dependencies. Independent
work continues. If the agent cannot be confirmed stopped, tell the user it may still run and how to
stop it (`/tasks`, select it, `x`), and do not start conflicting work. A report that arrives later is
recorded as a late result and ignored; if its stop had been confirmed, the ledger says that
confirmation was wrong and `T audit` reports it.

Records written before rc.3 keep their meaning: a `max_turns` without the new `stop` field counts as
ended, and a `cancel --stopped no` stays unsettled until `confirm-stop`.

## Resources

Each attempt has its own writable folder: `T workspace ID --attempt N` creates
`artifacts/ID/aN/{tmp,logs,data,config}` with an owner record. Evidence lists only the current
attempt's files; `tmp/` and `data/` by size only.

A Builder records what it starts or uses (`T claim ID --attempt N --kind port|process|server|browser|
database|directory|credential|config|log|other --value V [--pid P]`): a credential by its name, never
its value. A live claim of another task blocks the same value (exit 2). Before stopping, cleaning or
reusing anything, `T owns ID --attempt N --kind K --value V` must print OWNED: a stale attempt owns
nothing, and a process is owned only while its PID has the recorded start time and command (the
command line is hashed, never stored). A PID alone is never enough to stop a process.

Enforced: the folders, the ownership records, the identity check and the stale-attempt refusal.
Instruction only: that the Builder writes in its own folder, claims what it starts and calls `owns`
before acting. The ledger cannot see a shell command that ignores this.

## Judge reports the ledger refuses

`record-judge` keeps every refused report word for word (`judge/ID-aN-judge-refused-R#.md`, its
sha256 in the ledger) and says why. Recovery, at most once per report:

- **Format only** (a misplaced separator, a missing `STAGE2:` dash): `T record-judge ID --corrects R#`
  with the same report, the line fixed. The ledger compares every line's words with the original and
  refuses any change of a verdict, finding, criterion, severity or note. At most two corrections an
  attempt. The record names the original file and its sha256.
- **Substantive** (conflicting verdicts, a malformed finding, APPROVED from a Judge that did not
  complete): one fresh review on the same evidence (`T invoke ID --role judge`), with the same clean
  brief. If that one fails too, the task fails or stops with the reason.

`STAGE2: none` (also `none read`, `not read`, `n/a`) or no `STAGE2` line means no stage-two material
was read. A `STAGE2:` line that names a file still needs ` - [the concern]`.

The Concierge never edits a Judge's conclusion, never turns REJECTED into APPROVED and never closes
the session as completed with a refused report unresolved.

## Observer recovery

A positive verdict (CLEAR, CONSISTENT) is accepted only from an Observer run that completed; a stalled
or partial review never becomes a clearance. When a review produced no valid verdict, one bounded
recovery is allowed per kind and attempt, only if:

1. the stalled run is settled (`confirm-stop`), and nothing was recorded (a recorded BLOCK, FORBID or
   CORRECT is binding: never asked again);
2. the cause is understood and the new brief addresses it (`--recovery "[cause]"`): fewer files, one
   question, under 350 words, the plan path rather than its text;
3. the budget, including the final-review reserve, allows it.

`T invoke ID --role observer --recovery "[cause]"`. No second recovery, no budget reset, never a way
around a denial.

A conditional clearance is recorded only when the ledger can check its condition:
`OBSERVER: CLEAR IF isolation-verified` holds only while a Judge-approved, unchanged, VERIFIED
isolation record exists (references in the QA playbook).

## Closing a session

One state-changing ledger command per call, its exit code read before the next: never chain
`record-judge` and `close`. `T close --reason R` refuses while anything is unresolved: an unsettled
invocation, a dispatched or awaiting task, or a review that ran without a recorded verdict. Then:

- resolve it (record the review, set the task failed, blocked or stopped, confirm the stop), or
- end it on purpose: `T close --as suspended --reason R` keeps the exact state (no dispatch, no
  invoke) until `T resume --user "[their words]"`; `T close --as cancelled --reason R` ends it. A
  closed session is never reopened, so a cancelled close sets each task still dispatched, awaiting
  its go or approved to stopped with that reason (not reviewed or done; its files, reports and
  evidence stay as they are). Invocations keep their recorded state: one not confirmed stopped stays
  unsettled and is named in the close record.

`T close --as completed` is refused unless every task is done. `T summary` shows the outcome:
completed, partial, blocked, unresolved or incomplete, and what is unresolved. Recovering an rc.2
session left open: `T status`, then per item `T confirm-stop` or `T cancel`, record or fail the
pending review, then close.

## Work plans (large work across sessions)

A session stays bounded by its mode. When the work is larger, close the session with its exact state,
and continue only when the user asks:

```
L new --continues "[previous ledger]" --user "[the user's words asking to continue]"
```

The new session copies the original request verbatim, records the user's words, and belongs to the
same plan (at most 6 sessions). The previous session must be closed with no agent that may still run.
In it, `T add-task` refuses a task already done in the plan (REUSE: report its verified result) and a
task the plan denied (STOP: a binding Observer BLOCK, FORBID or CORRECT). `T plan` shows each session,
the totals across sessions, what is reused, denied and remaining. Never start a continuation to get
around a refusal, a denial, an active agent or an exhausted budget; there is no scheduler.

## Dependencies

`--depends-on ID` is a technical dependency (it needs that result); `ID:safety` waits for a safety
prerequisite (verified isolation, a backup); `ID:evidence` needs that task's evidence. `--after ID` is
a preferred order only: it never blocks. When a dependency fails, stops or is blocked, only its
dependents wait: `T summary` lists them under `dependency_blocked` with the reason, `T audit` reports
them, and independent tasks continue.

## Budget reserve

`T invoke` keeps one invocation for each Judge still owed (a task with evidence, or an Executor whose
work needs review): a new Builder or planner that would leave no Judge for finished work is refused
(BUDGET). `T budget` shows the use by purpose (planning, safety, implementation, test, retry, review,
recovery, reporting; `--purpose` on `invoke`), the reserve and what is not confirmed stopped. Limits
are never raised silently.

## What is enforced, and what is instruction only

Enforced by the ledger: the states and their settlement, the conflict, evidence and dispatch blocks,
the late-result rule, per-attempt folders, claims and the PID identity check, kept refused reports
and word-preserving corrections, the recovery limits, the close refusal, suspension, work-plan reuse
and denial, dependency kinds, the reserve, isolation records and `CLEAR IF isolation-verified`.

Instruction only (the Concierge or the Builder must do it): waiting for notifications, calling
TaskStop, recording what Claude Code showed truthfully, one command per call, Builders working in their
folder and claiming what they start. TaskStop on an agent that already completed returns "not running"
(seen in the rc.3 live validation): that agent is recorded with `finish`, and the message is no
evidence of a stop. Depends on Claude Code or the operating system: whether TaskStop stops an agent,
whether a turn-limited agent ends, and any sandbox or network isolation.
