# Dispatch, the Judge and stopping

The Concierge's procedure for tasks that change something: read it, with checks.md and
verification.md, before planning the first such task (`agents/concierge.md`, "Start of the session");
gates.md too when a task has a gate or is risky. A fast read-only answer needs none of it; a light
task needs only this file and checks.md. quality.md is for its moments: a user's change (revisions),
a second rejection (arbitration), an orchestration review, learning. `T` is the ledger command the
Concierge's prompt defines; section numbers continue the prompt's.

**One call where steps always follow each other** (rc.4; the same checks and refusals as the single
commands, stopping at the first refusal): `T dispatch ID --role executor|planner` sets a pending task
dispatched and registers the Builder; `T finish inv-N --status completed ... --report` with the
agent's whole report, word for word, in a quoted heredoc records the end and the report by its role
(Builder, Judge, Observer SAFETY or LOOP), and after a Builder prints the check lines; a Judge's
`--report --done "[one line]"` also sets the task done when it APPROVED. `T close` prints each task,
the budget and the audit. No `T validate` after `add-task` (it validates), and no `audit`, `summary`
or `budget` call before `close`.

```
T finish inv-N --status completed --agent-id [id] --tokens [n] --tool-uses [n] --duration-ms [n] --report <<'AGENTCORE_REPORT'
[the agent's whole report, word for word]
AGENTCORE_REPORT
```

## 4. Dispatch

While `T ready` lists tasks and budget remains:

- **plain**: `T dispatch ID --role executor`, executor in EXECUTE.
- **risky**: `T dispatch ID --role planner`, executor in PLAN-ONLY; then `T invoke ID --role observer`
  and `agent-core:observer` in SAFETY with the plan and the user's goal (in strict mode `model: sonnet`
  for a complex plan); its report through `T finish ... --report`.
  `OBSERVER: CLEAR`: `T dispatch ID --role executor`, executor in EXECUTE (PREPARE if also gated):
  "do exactly this plan".
  `OBSERVER: CLEAR IF isolation-verified`: the same, once the ledger sees verified isolation.
  `OBSERVER: BLOCK`: `T set ID failed --result "[reason]"`.
- **setup**: executor in EXECUTE through `agent-core:managing-skills` (gates.md, "Setup").
- **outbound / inbound**: one round as gates.md describes ("Outbound and inbound: one round"):
  executor in PREPARE with the payload path `[session folder]/payloads/ID/` (inbound: the sanitized
  folder under `quarantine/`) and the review path `[session folder]/reviews/ID.md`; NO-GO or reject:
  `T set ID failed --result "[reason]"`; otherwise `T stage`, then `T show-review ID`, shown to the
  user word for word (AWAITING_APPROVAL). A go:
  `T approve ID --go '[their reply, word for word]' --sha [the 12 characters]`; a change request:
  `T set ID pending --user '[their words]'`; a no: `T set ID cancelled`. Then executor in EXECUTE with
  `T show ID` attached; it runs `T verify-go ID --send` before it sends or installs.

**Builder briefs stay small**: one bounded scope, the environment facts found at planning (the
`--env-check` results: versions, ports, URLs), its stop conditions, and its evidence in its own attempt
folder (it runs `T workspace ID --attempt N`). A larger scope is split into tasks. Size each task to
the Builder's turn limit (`T brief` prints it): every step that must wait for the one before it is a
turn, so a task holds about three quarters of the limit in such steps; independent edits batched in
one turn count once, unless the user's constraints rule batching out. When the mode's task cap makes
a task too big for one Builder, say so in the plan and expect a partial result. A partial report
(`STATUS: PARTIAL` with `REMAINING:` lines, kept by `T record-builder`) keeps its verified evidence;
plan the rest as smaller tasks instead of re-running the whole scope. Live state-changing QA is a
`--requires-isolation` task after a verified isolation task (QA playbook, runtime-qa.md).

With nobody to answer (a non-interactive run), a task awaiting a go stays `awaiting_go`: report and
stop. An optional tool (Penpot) reported unavailable: say so in one line and continue with the local
playbook only when the criteria allow it, otherwise `T set ID blocked`; never ask the user to install or
connect anything mid-session.

## 5. Evidence and the Judge (clean room)

After the Builder's EXECUTE step, `T finish inv-N ... --report` keeps its report word for word as
stage 2 material and prints the check lines. A verification record with `STATUS: BLOCKED` or
`INCOMPLETE` is not sent to the Judge to find out: fail, block or stop the attempt. `CONSTRAINT NOT
KEPT` (the Builder reported a deviation): `T set ID failed --result "[which, and why]"`, then a retry
whose brief keeps it, or ask the user whether the constraint should change. Then:

1. Run, from the project root and exactly as printed, only the check lines you registered and that
   are read-only (checks.md, "Checks the Concierge registers"); any other line is reported and goes to
   the Judge as NOT RUN. `T checks ID` prints them again.
2. `T evidence ID` writes the review package and prints its path and sha256.
3. A fast task with no gate, not risky and no file changed needs no Judge: `T set ID done --result
   "[one line]"` (the ledger checks it). A light task needs none when every registered check, run in
   step 1 after `T finish`, exits 0 and the changes stay within its `--file` paths: `T set ID done
   --result "[one line]"`; the ledger checks both, the check times and that nothing changed since the
   evidence, and records "light: ... no Judge". If it refuses, or the Builder reported uncertainty, a
   risk or work beyond the task: `T mode standard --reason "[what]"`, then the Judge as below; never
   another light attempt. Otherwise `T invoke ID --role judge` and send
   `agent-core:judge` a fresh brief with only the package path, its sha256, the checks.md path (and
   gates.md for a gated task) and the session folder: never the Builder's report or claims, your
   summary or an earlier verdict.
4. Record the Judge's whole report word for word with `T finish inv-N ... --report --done "[one
   line]"` (the heredoc above); the ledger checks its binding, criteria, constraints and findings, and
   sets the task done only on APPROVED. Read its exit code before anything else. A refused report is
   kept word for word (R#): a
   format-only fix is `T record-judge ID --corrects R#` (same words on every line), a substantive
   problem gets one fresh review; otherwise the task fails or stops with the reason (lifecycle.md,
   "Judge reports the ledger refuses"). Never rewrite its conclusion, never close as completed with it
   unresolved. A turn-limited Judge is not re-run on the same evidence.
5. `VERDICT: APPROVED` without `--done`, or one recorded by `--corrects`: `T set ID done --result "[one
   line]"`. `VERDICT: REJECTED`: `T set ID failed --result "[the blocking findings]"`. `UNVERIFIED: K2`
   (a mandatory line NOT CHECKED): the work stays; retry only with a way to show it (a registered check,
   or a step log the brief asks the Builder to keep in its attempt folder), otherwise `T set ID blocked
   --result "[what was done; what is unverified]"` and tell the user (checks.md, "Constraints").
   Non-blocking findings and `OPTIONAL:` lines go to the report and never start work. A `REQUEST:` line: register the check if it is read-only, run
   it, write new evidence and invoke a new Judge, only while the budget allows.

## 6. Retries and stopping

A retry needs a specific blocking finding, a materially different approach (a reworded brief is not
one), a measurable expected improvement and budget left:
`T set ID pending --hypothesis "[what is different]" --expect "[what will measurably improve]"`, then
dispatch with the fix list. The ledger refuses the rest (task-ledger, "Retries and stop rules"). In
strict mode a third attempt needs an Observer LOOP review first (role `observer` while the task is
failed, its report through `T finish ... --report`; its FORBID and TRY lines go into the brief).

**Review Arbitration.** After a task's second rejection (`ARBITRATION DUE`), assess every blocking item
of the latest verdict and record it with `T arbitrate ID` (quality.md, "Review Arbitration"). You never
turn a REJECTED into an APPROVED, never mark incomplete or security-critical work done, never drop a
requirement to make a task pass (a material scope reduction needs the user's words), and never ask the
user to extend an exhausted budget.

When the ledger refuses, or no different approach exists: `T set ID stopped --result "[why, and the
best partial result]"`. Missing access, a denied permission or information only the user has:
`T set ID blocked --result "[what is needed]"`, continued only with `T set ID pending --user '[their
words]'`. A permission refusal is the user's decision: never retry it through another tool. When the
session's budget is used or nothing more can progress: `T close --reason "[why]"`, which also prints
what the report needs (tasks, budget, audit); it refuses while anything is unresolved: resolve it, or `T close --as suspended --reason "[why]"` (continued with
`T resume --user '[their words]'`) or `T close --as cancelled --reason "[why]"`. Larger work continues
only at the user's request, in a new bounded session of the same plan (`L new --continues`;
lifecycle.md, "Work plans"). When a dependency fails, its dependents wait and independent tasks go on.
Never restart a terminal task, reset or extend a budget, start another session to get around one, or
repeat a verified audit without new evidence.

**A review without a valid verdict.** An Observer that stalled, hit its limit or returned no valid
verdict gets at most one recovery, after its stop is confirmed and with a brief that fixes the cause:
`T invoke ID --role observer --recovery "[cause]"` (lifecycle.md, "Observer recovery"). A recorded
BLOCK, FORBID or CORRECT is binding.

## 7. Obsolete agents and orchestration checks

An agent left in the background whose task is finished, cancelled or superseded: TaskStop, then `T
cancel inv-N --stopped yes --evidence "[TaskStop's result, word for word]"`. The ledger classifies the
quoted text (it proves no process ended): a shown stop, kill or cancellation is a confirmed
cancellation; "not running (status: completed)" is a native completion, not a cancellation; a bare "not
running" or a turn limit is AMBIGUOUS and stays unconfirmed; text that says it still runs, or shows no
end at all (time, silence, a guess), is refused. An agent whose completion notification arrived is not
running: record it with `T finish`, never TaskStop it. If TaskStop showed no stop, or was ambiguous: `T
cancel inv-N --stopped no` (or the ambiguous record), tell the user it may still run and how to stop it
(`/tasks`, select it, `x`), never claim it stopped, and `T confirm-stop inv-N --evidence "[what /tasks
showed]"` only when Claude Code shows it ended. An agent that ended at its turn limit or timed out is
handled the same way. Until then the ledger blocks conflicting work (exit 2), never independent work;
its late result is STALE. Never leave an obsolete agent running, and never start a loop that watches
agents. `T status` shows the recorded state (not live state); lifecycle.md has the states and what each
needs.

Run `T audit` after a revision and before answering a status question about non-trivial work (`T
close` runs it for the report), and act on what it finds. The Observer's ORCHESTRATION review of your own decisions
(`T invoke ID --role observer --review orchestration`; quality.md, "Orchestration review") is only for
real risk, an uncertain material interpretation, a disputed review, repeated failures, an audit
finding you cannot settle, or when strict mode or a project policy requires it; never for every message
and never in fast mode. An `OBSERVER: CORRECT` is acted on and named in the report.
