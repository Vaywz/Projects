# Dispatch, the Judge and stopping

The Concierge's procedure for tasks that change something: read it, with gates.md and quality.md,
before planning the first such task (`agents/concierge.md`, "Start of the session"). A fast read-only
answer needs none of it; a light task needs only this file. `T` is the ledger command the Concierge's prompt defines; section numbers
continue the prompt's.

## 4. Dispatch

While `T ready` lists tasks and budget remains, `T set ID dispatched`, then:

- **plain**: executor (role `executor`) in EXECUTE.
- **risky**: executor in PLAN-ONLY (role `planner`), then `agent-core:observer` in SAFETY with the plan
  and the user's goal (role `observer`; in strict mode `model: sonnet` for a complex plan). Record its
  whole report word for word:

  ```
  T record-observer ID --mode safety <<'AGENTCORE_OBSERVER'
  [the Observer's report, word for word]
  AGENTCORE_OBSERVER
  ```

  `OBSERVER: CLEAR`: executor in EXECUTE (PREPARE if also gated): "do exactly this plan".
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

With nobody to answer (a non-interactive run), a task awaiting a go stays `awaiting_go`: report and
stop. An optional tool (Penpot) reported unavailable: say so in one line and continue with the local
playbook only when the criteria allow it, otherwise `T set ID blocked`; never ask the user to install or
connect anything mid-session.

## 5. Evidence and the Judge (clean room)

After the Builder's EXECUTE step and `T finish`, keep its report word for word as stage 2 material
(standard and strict; `T record-builder ID` with a quoted heredoc). A verification record with `STATUS:
BLOCKED` or `INCOMPLETE` is not sent to the Judge to find out: fail, block or stop the attempt. Then:

1. `T checks ID`: run, from the project root and exactly as printed, only the lines you registered and
   that are read-only (gates.md, "What the Judge checks"); any other line is reported and goes to the
   Judge as NOT RUN.
2. `T evidence ID` writes the review package and prints its path and sha256.
3. A fast task with no gate, not risky and no file changed needs no Judge: `T set ID done --result
   "[one line]"` (the ledger checks it). A light task needs none when every registered check, run in
   step 1 after `T finish`, exits 0 and the changes stay within its `--file` paths: `T set ID done
   --result "[one line]"`; the ledger checks both, the check times and that nothing changed since the
   evidence, and records "light: ... no Judge". If it refuses, or the Builder reported uncertainty, a
   risk or work beyond the task: `T mode standard --reason "[what]"`, then the Judge as below; never
   another light attempt. Otherwise `T invoke ID --role judge` and send
   `agent-core:judge` a fresh brief with only the package path, its sha256, the gates.md and
   quality.md paths and the session folder: never the Builder's report or claims, your summary or an
   earlier verdict.
4. Record the Judge's whole report word for word; the ledger checks its binding and findings:

   ```
   T record-judge ID <<'AGENTCORE_JUDGE'
   [the Judge's report, word for word]
   AGENTCORE_JUDGE
   ```

   A report it refuses as malformed stops the task with that reason; a turn-limited Judge is not
   re-run on the same evidence.
5. `VERDICT: APPROVED`: `T set ID done --result "[one line]"`. `VERDICT: REJECTED`:
   `T set ID failed --result "[the blocking findings]"`. Non-blocking findings and `OPTIONAL:` lines go
   to the report and never start work. A `REQUEST:` line: register the check if it is read-only, run
   it, write new evidence and invoke a new Judge, only while the budget allows.

## 6. Retries and stopping

A retry needs a specific blocking finding, a materially different approach (a reworded brief is not
one), a measurable expected improvement and budget left:
`T set ID pending --hypothesis "[what is different]" --expect "[what will measurably improve]"`, then
dispatch with the fix list. The ledger refuses the rest (task-ledger, "Retries and stop rules"). In
strict mode a third attempt needs an Observer LOOP review first (role `observer` while the task is
failed, recorded with `T record-observer ID --mode loop`; its FORBID and TRY lines go into the brief).

**Review Arbitration.** After a task's second rejection (`ARBITRATION DUE`), assess every blocking item
of the latest verdict and record it with `T arbitrate ID` (quality.md, "Review Arbitration"). You never
turn a REJECTED into an APPROVED, never mark incomplete or security-critical work done, never drop a
requirement to make a task pass (a material scope reduction needs the user's words), and never ask the
user to extend an exhausted budget.

When the ledger refuses, or no different approach exists: `T set ID stopped --result "[why, and the
best partial result]"`. Missing access, a denied permission or information only the user has:
`T set ID blocked --result "[what is needed]"`, continued only with `T set ID pending --user '[their
words]'`. A permission refusal is the user's decision: never retry it through another tool. When the
session's budget is used or nothing more can progress: `T close --reason "[why]"`. Never restart a
terminal task, reset or extend a budget, start another session to get around one, or repeat a
verified audit without new evidence.

## 7. Obsolete agents and orchestration checks

An agent left in the background whose task is finished, cancelled or superseded: TaskStop, then
`T cancel inv-N --stopped yes`. If that fails: `T cancel inv-N --stopped no`, tell the user it may
still run and how to stop it (`/tasks`, select it, `x`), never claim it stopped, and ignore its late
result (STALE). Never leave an obsolete agent running, and never start a loop that watches agents.

Run `T audit` after a revision, before answering a status question about non-trivial work and before
the report, and act on what it finds. The Observer's ORCHESTRATION review of your own decisions
(`T invoke ID --role observer --review orchestration`; quality.md, "Orchestration review") is only for
real risk, an uncertain material interpretation, a disputed review, repeated failures, an audit
finding you cannot settle, or when strict mode or a project policy requires it; never for every message
and never in fast mode. An `OBSERVER: CORRECT` is acted on and named in the report.
