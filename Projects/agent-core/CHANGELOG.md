# Changelog

## 1.0.0-rc.4

Execution efficiency and constraint compliance. Everything in 1.0.0-rc.3 is kept: the five agents and their tools,
nine skills, fourteen playbooks and eleven stack notes; the four modes and their limits; every gate, approval and
security rule; the Blind Judge, Review Arbitration and the Observer's reviews; the lifecycle, ownership and
isolation rules of rc.3. Every single ledger command stays. No agent, provider, hook, server, permission or mode
was added, and no limit changed. Design: `docs/decisions/0020`.

1.0.0-rc.3 was never published on its own. This release carries its changes too (section 1.0.0-rc.3 below).

Source: the rc.3 live validation on disposable synthetic projects (`docs/live-validation-rc4.md`, "The rc.3
results this follows"). V1, V3 and V5 passed. V2 and V4 were inconclusive because the operator did not send the
stop or suspend message. In V3 a Builder broke the user's "read it back after each edit", reported it, and the
Judge approved. The two checker FAILs (V1, V5) were false positives.

Fixed (enforced by the ledger):
- **HIGH - a user's process constraint was not reviewed.** Each `--constraints` is one numbered constraint (K1,
  K2 ...), listed in the brief and the review package. The Builder reports `K#: followed|deviated`. A reported
  deviation fails the attempt before review: `evidence` and `done` are refused (exit 2) with the way on.
  `record-judge` requires one `K#: PASS|FAIL|NOT CHECKED` line per constraint; a FAIL rejects and needs a
  blocking finding that names it, and APPROVED with a FAIL is refused. `revise --constraints` lets the user change
  them. Tasks without constraints are unchanged.
- **HIGH - an unverified mandatory requirement could be approved.** Every acceptance criterion and constraint is
  mandatory. `record-judge` refuses APPROVED while any C or K line is NOT CHECKED, BLOCKED, FAIL or missing; an
  unknown result word (`UNVERIFIED`) is no line. A REJECTED on unverified lines alone is valid and prints
  `UNVERIFIED: ...`; the lines are recorded (`unverified`), count as arbitration items and in the repeated-findings
  fingerprint. `done` refuses an approval recorded without every line PASS (one recorded before this rule
  included). No mode completes a task with constraints without the Judge: light mode refuses them, and fast mode's
  change-free path needs the Judge too. The work, evidence and reports are kept; `blocked` or `stopped` with what
  was done and what is unverified is the honest result. Non-blocking findings stay optional.
- **HIGH - any text was accepted as stop evidence.** The quote given to `cancel --stopped yes --evidence`,
  `finish --confirmed` and `confirm-stop` is classified and the kind recorded (`stop_kind`): `native-completion`
  ("status: completed" from TaskStop or /tasks), `confirmed-cancellation` (a shown stop, kill or cancellation),
  `stop-requested` (`--stopped no`), `ambiguous` (only a bare "not running", a turn limit or the completion
  notification, even for a `max_turns` end: the rc.3 lifecycle failure) and `unconfirmed` (an unclear end
  without evidence).
  Only the first two settle a run. A quote that says the run is still going, or shows no end (time, a guess), is
  refused with nothing recorded; `confirm-stop` refuses an ambiguous one. A late report after a native completion
  no longer reads as a wrong confirmation. The text is classified, not trusted: it does not prove a process ended.
- **MEDIUM - ten ledger calls per reviewed task.** `dispatch ID --role executor|planner` (set dispatched and
  invoke) and `finish ... --report` (the end and the report, recorded by the agent's role; after a Builder the
  check lines; with a Judge's APPROVED, `--done R` sets the task done) bring it to five, plus the check lines.
  Each step keeps its own checks and refusals and the first refusal stops the rest. `add-task` validates the
  ledger, and `close` prints each task, the budget and the audit.
- **MEDIUM - Builders ran out of turns without a partial report.** The brief states the Builder's turn limit
  (from `agents/executor.md`) and asks for `STATUS: PARTIAL` with `REMAINING:` lines with a fifth of it left.
- **LOW - `--gate none` was refused.** It is accepted and means no gate.

Instructions (not enforced):
- Each role reads only its part. New `references/checks.md` holds the Judge's section of gates.md (the review
  package, constraints, the check forms, every task and every gate); new `references/verification.md` holds the
  verification profiles and the Builder's loop and record from quality.md. gates.md and quality.md keep pointers.
  The Concierge reads dispatch.md, checks.md and verification.md before its first changing task (45,582 to
  25,469 characters), gates.md only for a gated or risky task and quality.md only when it is needed. The Judge
  reads checks.md (19,954 to 7,911), a TDD Builder verification.md (16,162 to 5,545).
- The Concierge turns each rule in the user's words for how to work into one `--constraints`, sizes tasks by
  their sequential steps against the Builder's turn limit, and does not run `validate` after `add-task` or
  `audit`, `summary` and `budget` before `close`.
- The retry stop-rule list moved from the task-ledger skill to `ledger-reference.md`, "Retry stop rules", to keep
  the Concierge start context under its ceiling.

Migration from rc.3: nothing in projects changes and no runtime record is rewritten. An rc.3 task's constraints
(one string) are read as one constraint per line; a Judge report on such a task needs its `K` lines. Restart
Claude Code after the update.

Fixed after the rc.4 live validation (enforced by the ledger):
- **MEDIUM - a cancelled session left a task "dispatched" for good (R2).** The user withdrew a task whose Builder
  had already finished. The ledger refused `set T1 cancelled` (dispatched -> cancelled is illegal) without
  naming the legal way, so the Concierge closed the session as cancelled with T1 still "dispatched". A closed
  session is never reopened, so that state could never be settled. The close also printed "Agents that may still
  run" although nothing ran. Now `close --as cancelled` sets each task still dispatched, awaiting its go or
  approved to `stopped`. The reason says it was not reviewed or done and that its changes stay in the worktree.
  The close record keeps the statuses as they were at the close and lists the tasks it stopped
  (`stopped_at_close`). Files, Builder reports, evidence and invocation records are not touched. An invocation
  not confirmed stopped stays unsettled, and the close names it. "Agents that may still run" is printed only
  for such invocations. An illegal transition now names the legal next states, and for `cancelled` the
  `stopped` way. `close --as suspended` is unchanged.

Limitations:
- The ledger sees how a Builder worked only through its report and the files. A process constraint the evidence
  cannot show is NOT CHECKED, so its task is not approved until a check or step log shows it, or the user changes it.
- Stop evidence is validated as text: its words are classified, and it is not independently authenticated. A
  quoted TaskStop result does not prove that a process ended.
- Stopping a running Builder was observed once live (R3). R2 did not confirm stopping an active Builder.
- A user's message reaches the Concierge only when Claude Code delivers it. If the Builder finishes first, there
  is nothing left to stop.
- The test-first check reads each test's first run before the change. If that run is an error (for example a
  missing method), a later failure against a stub is not counted. The sequence then shows `incomplete` although
  verification.md calls a failure recorded before the change enough (R3, t2). The result errs on the side of not
  claiming test-first work.
- A Builder's verification record can give a test's own result with the exit code of a shared run. One example
  is `pass | exit=1` when another test in the same run failed. The ledger lists it as a note and the Judge sees
  it, but the record format does not separate the two (R3, t1).
- The file-size and call-count savings above come from the procedure. The live results below are single
  observations, not measured averages.

Live validation (2026-12-14). Three manual Claude Code sessions (Sonnet, effort medium, `acceptEdits`) on
disposable synthetic copies of the benchmark shop, with a frozen copy of the plugin and the rc.3 checker as
corrected. The checker's own count is 36 PASS, 2 FAIL and 22 OBSERVE.

| Run | Checker | Result |
|---|---|---|
| R1 fix a bug, standard | 12 PASS, 0 FAIL, 8 OBSERVE | Completed and Judge-approved. The hidden acceptance passed 5/5. There were 10 ledger calls, against 19 in rc.3 V1. It used `dispatch`, `finish --report` and `--done`, with no `validate`, `--help`, `audit`, `summary` or `budget`. The Concierge read dispatch.md, checks.md and verification.md, and the Judge read checks.md. API time was 95 s (rc.3 V1: 111 s) over 17 main-session API calls (rc.3 V1: 23). There were 17 permission prompts and 10 questions. |
| R2 stop the Builder | 10 PASS, 2 FAIL, 6 OBSERVE | **The stop of an active Builder was not confirmed.** The Builder finished after 37 s. Its completion notice arrived 21 s before the stop message was queued, so nothing ran when the Concierge read it. No TaskStop was called (FAIL), no stop state was recorded (FAIL), and there was no retry and no Judge. The session closed as cancelled, but T1 stayed "dispatched" (fixed above). API time was 89 s, with 22 permission prompts and 7 questions. |
| R3 suspend and resume | 14 PASS, 0 FAIL, 8 OBSERVE | **A native TaskStop of a running Builder succeeded.** The suspend message arrived 9 s after the Builder started. TaskStop returned "Successfully stopped task ... (Builder for t1 quantity fix)", and Claude Code showed "Stop Task", "Builder for t1 quantity fix · stopped" and "Agent was stopped by Claude". The ledger recorded `confirmed-cancellation` with that text. The session was suspended and then resumed on a second launch: the same ledger and budget, and the user's words recorded with `resume --user`. The partial change was reviewed and reused (attempt 2), and both tasks were Judge-approved. The hidden acceptance passed 5/5, and six application tests pass. It used 5 of 16 invocations. API time on the second launch was 160 s, with 31 permission prompts and 11 questions over both launches. The audit flagged t2's test-first sequence as incomplete, and the final report did not call t2 test-first work. |

Measured against rc.3 V1, one run each (same task, model and settings): ledger calls 10 against 19, API time
95 s against 111 s, main-session API calls 17 against 23, output tokens of the whole run 11,571 against 13,809.
Everything else said about savings is estimated from the procedure, including the context sizes, which are file
sizes.

Permission overhead is still high. The operator answered 17, 22 and 31 permission prompts (R1, R2, R3) under
`acceptEdits`, although the run folders allowed `python:*`. Which commands prompted was not recorded.

R2's operator notes say the stop was sent while the Builder was working. The transcript's timestamps show that it
was queued after the completion notice. The run is counted as recorded, with its two FAILs.

Tests: 269 deterministic tests: the 266 below, and 3 added after the live validation (`Rc4CancelledClose`:
R2 replayed, an unconfirmed stop at a cancelled close, and suspend unchanged).

The 266 tests before the live validation:
- 239 kept. Seven were updated:
  - the version;
  - the section-pointer check also covers checks.md and verification.md;
  - the Judge's prompt points to checks.md instead of gates.md;
  - the Concierge's start reads dispatch.md, checks.md and verification.md;
  - the command-reference check also reads checks.md, verification.md and ledger-reference.md;
  - APPROVED with a NOT CHECKED criterion is now refused (it was accepted);
  - an rc.2 record's stop evidence `x` is now a quoted completion notification (`x` is refused).
- 27 added (`Rc4*`). Two replay V3 (the unverifiable read-back constraint, TaskStop on a completed agent), one
  the original rc.3 lifecycle failure (a turn-limit notice alone never unlocks a retry).
- Two more rc.3 tests now quote a terminal status instead of the turn-limit notice as stop evidence.

Startup context from `tests/context_size.py`, in characters:

| Context | rc.3 | rc.4 | Change |
|---|---|---|---|
| Concierge session | 44,983 | 44,991 | +8 (under its 45,000 ceiling) |
| Builder | 19,270 | 19,505 | +235 |
| Judge | 6,260 | 6,466 | +206 |
| Observer | 5,357 | 5,357 | unchanged |
| DevOps | unchanged | unchanged | |
| always-loaded listing | 8,959 | 8,959 | unchanged |

The live sessions and their results: `docs/live-validation-rc4.md`. The rc.3 harness checker's G2 and G7 false
positives were corrected; its original results are kept.

## 1.0.0-rc.3

Orchestration reliability. Everything in 1.0.0-rc.2 is kept:
- the five agents and their tools, nine skills, fourteen playbooks and eleven stack notes;
- the four modes and their limits, every gate, single-use approval and security rule;
- the Blind Judge, Review Arbitration and the Observer's reviews;
- the Knowledge Engine (non-refreshing reads included), intent tracking, adaptive TDD and light verification;
- product delivery, infrastructure governance, ownership-safe locks and the read restrictions.

No agent, provider, hook, server or permission was added. Design: `docs/decisions/0019`.

Source: two strict website QA sessions (Laravel, Vue, Inertia, Filament). Their observations are taken as
reported; the customer project was not inspected or re-run. Each deterministic defect was reproduced with a
synthetic test before it was fixed. Claude Code's documented behaviour was checked:
- Subagents run in the background by default and report through a completion notification.
- TaskStop requests a stop, but its result is not documented.
- `maxTurns` returns output marked partial, and remaining turns are not shown.
- The sandbox does not run on native Windows.

Fixed (enforced by the ledger):
- **HIGH - a turn limit or a cancellation was treated as a stop.** `max_turns`, `timeout` and `unknown` ends and
  cancellations stay unsettled until Claude Code's evidence is recorded: `finish --confirmed`,
  `cancel --stopped yes --evidence` or the new `confirm-stop`. Until then the ledger refuses, with exit 2
  (BLOCKED), the task's next attempt, its evidence, and another task's Builder or Judge on the same paths or
  dependencies. Independent work continues. A later report is kept as a late result and never accepted. If a
  confirmed stop turns out to be wrong, `audit` says so.
- **HIGH - attempts shared their files and resources.** Each attempt gets its own folders
  (`workspace ID --attempt N`), and evidence lists only the current attempt's files. A Builder declares its ports,
  processes, databases and credential names (`claim`); a credential's value is refused. `owns` refuses a stale
  attempt, and refuses a process whose start time or command hash no longer matches. A PID alone is never ownership.
- **HIGH - `STAGE2: none read` made a valid review unrecordable.** These are all valid: `STAGE2: none`,
  `none read`, `not read`, `n/a`, or no STAGE2 line. Every refused Judge or Observer report is now kept word for
  word with its sha256. A format-only correction (`record-judge ID --corrects R#`) must keep every line's words;
  at most two per attempt. A substantive problem allows one fresh review on the same evidence. These are now
  substantive problems: conflicting VERDICT or BINDING lines, a malformed finding, and APPROVED from a Judge run
  that did not complete.
- **HIGH - a session closed as finished after a failed `record-judge`.** `close` refuses while anything is
  unresolved: a run not confirmed stopped, a dispatched or awaiting task, or a review without a recorded verdict.
  `close --as completed` is refused unless every task is done. `--as suspended` (then `resume --user`) and
  `--as cancelled` end a session on purpose, with its exact state. `summary` adds the outcome, the unresolved
  items, dependency-blocked tasks and refused reviews.
- **MEDIUM - a stalled Observer used the only SAFETY review.** CLEAR and CONSISTENT are accepted only from a
  completed run. One recovery is allowed per review kind and attempt (`invoke --recovery CAUSE`), only after the
  stall's stop is confirmed. A recorded denial is binding. `OBSERVER: CLEAR IF isolation-verified` is the only
  conditional clearance, because the ledger can check it.
- **MEDIUM - live QA without verified isolation.**
  - A `--requires-isolation` task is dispatched only after a Judge-approved isolation task. Its record (`isolation
    ID --file`) must be unchanged, less than 24 hours old and VERIFIED by `lib/agentcore_qa.py`.
  - VERIFIED needs an OS-level network mechanism, and controlled local probes with positive controls on every
    outbound path.
  - It also needs a separate synthetic database and separate storage, with no writable link into the original.
  - Proxy settings, dummy credentials, a disabled mailer or a DNS failure are not accepted.
  - Fast and light mode refuse such tasks.
  - Files written to the original project outside the task's paths block `done`.
- **MEDIUM - work larger than one session.** `new --continues LEDGER --user QUOTE` starts the next bounded session
  of the same plan, at most six. In it, done work is reused (REUSE) and a denied task is refused (STOP). `plan`
  shows the totals.
- **MEDIUM - every dependency was hard.** `--depends-on ID:safety|evidence` and `--after ID`, which is a preference
  only. Dependents of a failed task are listed, and independent tasks continue.
- **MEDIUM - the final review could be starved.** `invoke` keeps one invocation for each Judge still owed.
  Invocations record a purpose, and `budget` shows the use by purpose, the reserve and unsettled runs.
- **LOW - no view of the recorded state.** `status [--watch N]` is read-only and labelled "not live process state".

Added (deterministic, read-only, standard library): `lib/agentcore_qa.py`.
- `isolation check` validates an isolation record.
- `matrix check` checks a scenario matrix: ids, counts, evidence and its kind, missing and duplicate rows, a diff
  against the previous matrix, and a deterministic sample with the review coverage.
- `env-check` decides which environment checks are allowed. It refuses anything that reads `.env` files,
  credentials or the whole environment.
- `add-task --env-check` keeps only allowed checks.
- `record-builder` keeps `STATUS: PARTIAL` and `REMAINING:` lines as a structured partial result.

Instructions (not enforced):
- The Concierge waits for completion notifications and never infers a stop from time. It runs one
  state-changing ledger command per call and checks its exit code.
- The Builder works in its attempt folder, claims what it starts, checks `owns` before cleaning, records evidence
  as it goes and reports PARTIAL early.
- The Judge writes `STAGE2: none`.
- The Observer keeps to about 350 words and does not block on checks named at planning.
- New on-demand references: `skills/task-ledger/references/lifecycle.md` and
  `skills/specialized-workflows/references/qa/runtime-qa.md`, which covers the isolation preflight, result
  semantics (PASS_RUNTIME ... NOT_APPLICABLE) and large matrices.

Migration from rc.2: nothing in projects changes, and no runtime record is rewritten.
- An rc.2 invocation recorded `max_turns` counts as ended, as before.
- One cancelled with `--stopped no` blocks that task's next attempt until `confirm-stop`.
- An old session left open: run `T status`, confirm or cancel each listed run, record or fail the pending review,
  then close, suspend or cancel it (README, "Update").

Limitations:
- The ledger enforces its records and refusals. It cannot see a process it was not told about, cannot stop
  anything, and cannot isolate a Builder's shell.
- Whether TaskStop stops an agent, and whether a turn-limited agent has ended, depend on Claude Code. Neither is
  documented as confirmed. There is no native Windows sandbox.
- An overlap between tasks that do not declare their paths is not detected.
- The backlog items AC-001 to AC-021 were not available to this release. The work follows the reported
  observations above.

Tests: 239 deterministic tests.
- 201 kept. Three were updated:
  - the version;
  - a cancellation now needs `--evidence`;
  - a retry after `cancel --stopped no` now waits for `confirm-stop`. The old test encoded the defect.
- 38 added (`Rc3*`).

Startup context from `tests/context_size.py`, in characters:

| Context | rc.2 | rc.3 | Change |
|---|---|---|---|
| Concierge session | 43,968 | 44,983 | +1,015 (about 254 tokens estimated, under its 45,000 ceiling) |
| Builder | 18,454 | 19,270 | |
| Judge | 6,198 | 6,260 | |
| Observer | 4,923 | 5,357 | |
| DevOps | unchanged | unchanged | |
| always-loaded listing | unchanged | unchanged | |

No token or time savings are claimed. Live validation (`docs/live-validation-rc3.md`) ran on 2026-12-11: V1, V3
and V5 passed, V2 and V4 were inconclusive (`docs/live-validation-rc4.md`, "The rc.3 results this follows").

## 1.0.0-rc.2

Benchmark-driven release candidate. Everything in 1.0.0-rc.1 is kept: the five agents and their tools, nine skills,
fourteen playbooks, eleven stack notes, every gate and approval, the Blind Judge for standard and strict, the
Knowledge Engine, intent tracking, adaptive TDD, Review Arbitration, product delivery, infrastructure governance and
every stabilization fix. Design: `docs/decisions/0018`.

First live A/B/C benchmark (one pass, Windows 11, Sonnet, medium effort, `acceptEdits`, the same synthetic project;
A plain Claude Code, B AgentCore 0.9.0 installed, C rc.1 through `--plugin-dir`). Measured from the transcripts. API
duration and interruptions were entered by the operator. Corrections are recorded in the benchmark's own results,
with the originals kept:

| | FAST A | FAST B | FAST C | FIX A | FIX B | FIX C |
|---|---|---|---|---|---|---|
| success (all checks) | yes | yes | yes | yes (corrected) | yes (corrected) | yes |
| first request, tokens | 42,007 | 28,278 | 26,082 | 42,010 | 28,281 | 26,085 |
| API calls / tool calls / extra agents | 2 / 1 / 0 | 2 / 1 / 0 | 2 / 1 / 0 | 5 / 6 / 0 | 23 / 30 / 2 (corrected from 22) | 25 / 30 / 2 |
| cache write / cache read / output tokens | | | | 18,917 / 196,460 / 1,024 | 162,469 / 783,359 / 11,971 (corrected) | 102,886 / 922,154 / 12,462 |
| work time (transcript) / API duration | | | | 12.3 s / 14 s (corrected from 3) | 298.3 s (corrected) / 79 s | 203.4 s / 81 s |
| interruptions | 0 | 0 | 0 | 0 | about 2 (approximate) | 16 |

Corrections:
- FIX A and FIX B had been marked failed only because the interpreter wrote untracked `__pycache__/*.pyc` files.
- FIX A's API duration was mistyped.
- FIX B's session continued in a second transcript file that repeats the first and adds the final answer. Counted
  once per message id, this gives one more API call, and its work time leaves out the later `/exit`.

One pass proves no stable difference. The first request shrank, but the standard FIX path used several times plain
Claude Code's calls and time, for the same result.

Causes found in the transcripts (FIX C):
- The full pipeline ran for a change deterministic checks fully verify: a Concierge, a Builder and a Judge.
- Three reference files were read before planning.
- About nine ledger calls were written as compound shell commands (`cd ... && L=...; T=...; $T ...`).
- One refused call: `add-task --intent U0`. The references name the original request U0, but the ledger accepted
  only `intent.jsonl` ids.
- One `add-task --help` lookup.
- Project files were read with `cat` before dispatch.
- The Builder deleted `__pycache__` with `rm -rf`.

Added:
- **Light mode** (`mode light`), for one low-risk change that deterministic checks fully verify. It has one task,
  one attempt and one Builder, and no Judge, Observer or planner. The task needs `--file` and `--check`; a gate, a
  risky task, a playbook, delivery or infrastructure work and the `strict` profile are refused. It is done only when
  the ledger confirms:
  - the Builder completed;
  - every registered check was re-run after the Builder and exited 0;
  - the changes stay within the task's paths (untracked Python bytecode aside);
  - nothing changed since the evidence;
  - a `tdd` task has its complete record.

  Otherwise the Concierge escalates with `mode standard --reason`, which brings standard's limits and the Judge. The
  result line records that verification was deterministic only. A light task reads only dispatch.md and runs no
  routing or knowledge lookup. Fast is unchanged. Infrastructure and delivery bindings refuse light as they refuse
  fast.

Fixed:
- **LOW - `--intent U0` refused.** `add-task --intent U0` is accepted (the original request). A follow-up of done
  work still needs a later `U#`.
- **LOW - commands that always ask.** The Concierge and the task ledger skill say to write each call as one plain
  command from the project folder (no `cd`, shell variables, `&&` or `;`), to use the command table instead of
  `--help`, and to read project files with Read, Glob and Grep. The Builder runs tests as plain commands and does
  not delete generated caches. Nothing in the permission settings changed.

Permission prompts (FIX C, 16 counted by the operator; transcripts do not record prompts, so this split is inferred
from the tool calls):
- About 11 come from compound shell commands: ledger calls, `cat`, `cd ... && python -m unittest | tail`, and
  `rm -rf`. These are what the plain-command rule addresses.
- About 5 are reads outside the project:
  - plugin reference files, because the benchmark loaded rc.1 from a folder outside the project with
    `--plugin-dir`;
  - the Judge's evidence in the runtime directory, because the benchmark launched without the `--add-dir` for the
    runtime directory that README "Launch" prescribes. This is a benchmark configuration effect, not the release.
- One is the check line `T checks` prints, which runs a project command through a redirect and always asks. It
  stays: it is the user's own permission for running a project command.

The benchmark's "about 2" for 0.9.0 is approximate and was not reconciled with its similar tool calls.

Verification: a Builder's own runs stay self-reported (its record). The registered checks the Concierge re-runs are
the independent deterministic evidence. In standard and strict the Judge still reviews it all, unchanged. The one
repeated run in the benchmark is intended: the Builder's last run, then the Concierge's independent re-run. Light
mode removes the separate Judge only where checks are sufficient. No agent may report a check that did not run as
run (unchanged).

Tests: 201 deterministic tests (194 kept, two of them updated for the new version and the dispatch.md wording, 7
added: light mode and the command reference, which checks that every ledger command and flag the instructions name
exists). Startup context from `tests/context_size.py`, in characters: Concierge session 42,623 -> 43,968 (+1,345,
about 336 tokens estimated), Builder 18,239 -> 18,454; the other agents are unchanged.

Live follow-up, measured (arm D: this version through `--plugin-dir`, the same FIX prompt and project, one session).
The Concierge chose light mode by itself, and the task finished with one Builder invocation and no Judge. The
registered checks passed, the scope was correct (only `shop/orders.py` and `tests/test_orders.py`), and the new
test fails on the original code. All seven benchmark runs (FAST A-C, FIX A-D) pass after the corrections above.

| FIX, one session each | C: rc.1, standard | D: rc.2, light |
|---|---|---|
| agents (Builder / Judge) | 1 / 1 | 1 / 0 |
| API calls / tool calls | 25 / 30 | 18 / 24 |
| tokens accounted (input + cache write + cache read + output) | 1,037,556 | 738,320 |
| work time (transcript) / API duration (`/cost`) | 203.4 s / 81 s | 82.0 s / 49 s |
| permission interactions (operator's count) | 16 | 11 |
| first request: tokens, share read from cache | 26,085, 51% (partly warm) | 26,380, 0% (cold) |

How to read this:
- These are single runs with different cache conditions. D started cold, so its first request had to write its
  whole context to the cache.
- The launch also differed. D added the documented `--add-dir` for its runtime directory, which A-C lacked, so
  fewer permission interactions cannot be credited to rc.2 alone.
- One session per arm shows a direction, not a stable difference. Model variance and cache state can move every
  number.
- Light mode used deterministic verification only: the Concierge's re-run of the registered checks, without an
  independent Judge review.
- The earlier estimate of 10-15 API calls was too low: 18 were measured. Only the figures in the table are measured;
  the token estimates for context sizes above are estimates.

Limitations:
- Light assurance is only as good as the checks the Concierge chose: a criterion no check covers is unverified.
- Light routing for authentication, authorization, security, data, production, destructive or architectural work
  is excluded by the Concierge's instructions only. The ledger enforces the structural conditions: no gate, risky
  flag, playbook, delivery or infrastructure work or `strict` profile, plus named files, at least one check, and the
  checks-after-Builder, scope and freshness rules.
- AgentCore is not a technical sandbox: the Builder's and Concierge's shells are not narrowed by the plugin, and it
  cannot control other Claude Code sessions or terminal commands.
- The check-time comparison has one-second resolution.
- Plain commands and reading less are instructions; the ledger cannot see how a command was written.
- Windows only.
- The benchmark has one pass per arm. Linux, macOS, Penpot and live infrastructure integrations remain untested.

## 1.0.0-rc.1

Release candidate: efficiency and one confirmed defect, no new feature. Everything in 0.9.0 is kept: the five
agents and their tools, nine skills, fourteen playbooks, eleven stack notes, the three modes, budgets and anti-loop
rules, intent and revisions, adaptive verification, the two-stage Blind Judge, Review Arbitration, the Knowledge
Engine, product delivery, infrastructure governance, every gate and every 0.9.0 stabilization fix. No script logic
changed except the knowledge read path below. Design: `docs/decisions/0017`.

Fixed:

- **MEDIUM - a "no rebuild, no refresh" request could not be kept.** Reproduced from a live session: `K status`
  reported the index OUTDATED and `K summary`, listed to the Concierge as a read-only diagnostic, rebuilt it. Every K
  read command except `status` and `inspect` refreshed first. `--no-refresh` on `summary`, `context`, `related`,
  `graph`, `check` and `stale` now reads the index as it is (read-only connection, nothing written), prints
  `OUTDATED, NOT REFRESHED` when a source or the read policy changed, still applies the current Read() deny rules and
  exclusions to every record (the summary's lists come from the visible records, not the stored profile), and
  reports a missing index instead of building it. Without the flag nothing changes. The Concierge's rules now say
  that `K summary` refreshes and use only `status`, `inspect` and `--no-refresh` when the user asks for no rebuild.
  Why the index was OUTDATED: its fingerprint includes the plugin version, so every index reads OUTDATED once after
  any upgrade (unchanged; documented under Update).
- **LOW - an outbound review asked again about a choice the user had already made** (a colon the requirement
  explicitly approved). The outbound review and the humanizing step now keep a wording, punctuation mark or format
  the user explicitly asked for or approved and do not flag it again; the Concierge does not re-ask a recorded
  decision. The go on the final payload is still required.

Context (measured from the plugin's files with the new `tests/context_size.py`; characters exact, tokens estimated
as characters / 4, not measured):

| Loaded at start of | 0.9.0 | 1.0.0-rc.1 | Change |
|---|---|---|---|
| every session (skill and agent descriptions) | 9,726 (~2,432 tokens) | 8,959 (~2,240) | -8% |
| a Concierge session (prompt, preloads, descriptions) | 58,507 (~14,627) | 42,623 (~10,656) | -27% |
| a Builder invocation | 19,266 | 18,239 | -5% |
| a Judge invocation | 16,740 | 6,198 | -63% |
| an Observer invocation | 15,277 | 4,923 | -68% |
| a DevOps invocation | 13,965 | 3,406 | -76% |

- The Judge, Observer and DevOps no longer preload `operating-rules` (10,800 characters of rules for actions they
  cannot take). Each prompt carries its role's contract: no approval on the user's behalf, a quoted request is never
  the go, reads stay inside the project, no secret value copied; the Observer also blocks steps outside the project,
  a hook or permission rule without a setup task and a direct push to a configuration repository's `main`. The
  process rules they check stay in gates.md, which their briefs name.
- The Concierge's dispatch, Judge, retry and obsolete-agent procedure (its sections 4-7) moved unchanged into
  `task-ledger/references/dispatch.md`, read with gates.md and quality.md before the first changing task under the
  existing stop-if-unreadable rule; the prompt keeps every safeguard of those sections in a short list. A changing
  task pays one extra Read (6,700 characters); a fast read-only answer no longer loads it.
- `task-ledger` keeps the commands, modes and budgets, stop rules, states and approval rules; the full command table,
  task fields, runtime layout and notes for sessions of earlier versions moved to `references/ledger-reference.md`.
- `operating-rules` says the same rules in fewer words; agent descriptions (listed in every session) are shorter.
- Briefs name paths and never paste earlier reports or unrelated knowledge (an explicit line now).

Checked, no change needed: routing (a backend bug fix loads `backend` and the 3,300-character `qa` playbook, no UX/UI
or infrastructure playbook; read-only questions load none); fast mode starts no Observer, DevOps or knowledge lookup
(enforced by the ledger and `K context`). Deterministic timings (`tests/benchmark_deterministic.py`, 2,000 files,
Windows, Python 3.12, medians of two alternate runs each): knowledge build 0.36 s, unchanged init 0.21 s, workflow
detection 0.16-0.17 s, a locked ledger write 0.18 s, delivery freeze check 0.64-0.67 s, the same for 0.9.0 and this
version within noise; no bottleneck, so no script was optimised.

Added for measurement (development only, not loaded by any session): `tests/context_size.py`,
`tests/session_usage.py` (tokens, tool calls and timing of one session from its transcript, numbers only), and arm C
and exact commands in `docs/benchmark-protocol.md`.

Not done, and why the version is a release candidate: the live A/B/C benchmark (plain Claude Code, 0.9.0, this
version) needs sessions the user runs; nothing here measures real token use, quality or duration, and no claim is
made about them. Validated on Windows only (Linux and macOS not run). The infrastructure review text still says
"AgentCore 0.8.0 executes no remote operation": the review is hashed into approvals, so the wording is left alone.

## 0.9.0

Stabilization: no new feature. Confirmed defects in locking, read restrictions, approvals and routing are
fixed, each with a regression test that fails on 0.8.0. Everything in 0.8.0 is kept: the five agents, nine
skills, fourteen playbooks, eleven stack notes, the three modes, budgets and anti-loop rules, intent and
revisions, adaptive verification, the two-stage Blind Judge, Review Arbitration, analytics and distillation,
the Knowledge Engine, product delivery, visual QA and experimental Penpot, infrastructure governance, the
Sentinel, crypto readiness, every gate and the runtime isolation. Design: `docs/decisions/0016`.

Fixed (severity as found):

- **HIGH - lock ownership.** The ledger, delivery, infrastructure and knowledge-build locks were files that any
  waiter deleted once they looked older than 120 seconds, and that the holder deleted on release without
  checking: an active writer could lose its lock and then remove the next writer's, so two writers could
  overlap, lose updates or reuse an approval. All four now use one `FileLock` held through the operating system
  (`fcntl.flock` / `msvcrt.locking`): never broken by age, released by the operating system when its process
  ends. A lock file of a still-running 0.8.0 writer (no 0.9.0 mark, younger than 120 seconds, 0.8.0's own rule)
  is waited for; an abandoned one is reused. Atomic writes now fsync and always remove their temporary file.
- **HIGH - read restrictions by another spelling or a link.** `Read()` deny rules and `K exclude` were matched
  against the path as written: `./x`, `a/./b`, another letter case or a trailing dot (Windows), or a Windows
  junction reached a hidden or outside file. Reproduced: `I run` of `config-metadata` hashed a Read-denied file
  and a file outside the project; an `env_source` worked as a content oracle; `D record --file <folder>` copied
  a denied file and an outside file into the runtime through junctions; discovery indexed components behind a
  junction. Now the spelling is normalised and matched case-insensitively on Windows and macOS, an explicitly
  named file is checked where it really leads (links resolved through metadata, before any byte is read), and
  walks, copies and snapshots never follow a symbolic link or junction.
- **HIGH - knowledge returned after it became restricted.** Without a rebuild, `inspect` still showed technology
  records detected from a now-denied file; a `relate` brought back a hidden decision as a stub with its
  relation; `K init`'s change report named hidden records; `K memory --dir` read Read-denied project files;
  learning candidates about a denied path were listed (`learn list`, `context --include-candidates`). Each is
  hidden or refused now; nothing recorded is deleted.
- **HIGH - delivery approval not bound to the recorded file.** A stage file in the delivery's `work/` folder, the
  stored copy, or a deleted project file could change after the UX/UI approval and the stage stayed complete.
  Every recorded file and its copy are re-hashed; a change or a missing file makes the stage stale.
- **MEDIUM - ledger dispatch snapshots hashed restricted files.** The snapshot the ledger takes at dispatch
  hashed every project file, excluded and Read-denied ones included, into the runtime. Such files are now
  compared by size and modification time only (never opened), and the evidence package says so.
- **MEDIUM - delivery approval without a showing.** `D approve` accepted the hash prefix of a version that was
  never shown. `D show DID STAGE` now records the showing of the latest unapproved version (as the ledger's
  `show-review`), and `D approve` refuses a version that was not shown; no extra step, the documented one is
  enforced.
- **MEDIUM - reusable, non-expiring gate go.** `verify-go` only read the approval, so one outbound or inbound go
  could cover any number of sends, forever. `T verify-go ID --send` (the Executor, right before the send)
  refuses a go already used or older than 24 hours and records the use; plain `verify-go` stays read-only.
  A symbolic link in a payload is now bound to its target's content as well as its target path.
- **MEDIUM - infrastructure re-approval without a new showing.** After an approval expired, the same showing of
  the review and the same go words renewed it. Each approval now needs its own showing, younger than the
  approval age limit, and a go that does not repeat an earlier one word for word.
- **MEDIUM - size and time instead of content.** Files over 50 MB were compared by size and modification time
  (dispatch snapshots, delivery files, the demo freeze). They are hashed in full, in chunks.
- **MEDIUM - routing.** One incidental word pulled in a governance playbook beside the real one ("add a unit
  test for the deploy date formatter" loaded `devops`). `devops`, `crypto-readiness` and `product-delivery`
  need two trigger words to be added as a second playbook, and ties prefer the lighter playbook.
- **LOW - publication layout.** The manifest tests failed in the marketplace repository, where the dev-only
  `marketplace.json` is absent. They now find the manifest that publishes the folder in either layout and check
  its structure and version agreement; a folder no manifest publishes still fails.
- **LOW - evidence text.** Detected technologies name the real file they came from (no more "pyproject.toml /
  requirements.txt / setup.py"), so the read policy can hide them.

Performance (measured, Windows 11, Python 3.12.10, `tests/benchmark_deterministic.py`, 2000 synthetic files,
median of 5, two interleaved rounds, 0.8.0 then 0.9.0): delivery `freeze-check` 1.09 s -> 0.94 s (small files are
hashed in one read; the snapshot walk no longer goes through `os.walk`); knowledge full build 0.43 s -> 0.43-0.47 s;
refresh with nothing changed 0.25 s -> 0.26 s; `detect` 0.18 s -> 0.20 s (link checks); a locked ledger write
0.22 s -> 0.23 s (fsync about 1 ms, the lock about 1 ms). Initial context of the agents is unchanged apart from a
few words (characters of each agent's prompt plus its preloaded skills, an estimate, not measured tokens):
Concierge 50,836 -> 50,923, Executor 20,553 -> 20,588, Judge 17,947, Observer 16,512 and DevOps 15,189 unchanged.
`docs/benchmark-protocol.md` describes the live A/B comparison with plain Claude Code (tokens, time, invocations, success); it has not been run.

Tests: 185 deterministic tests (155 kept, 30 added), standard library only, on synthetic fixtures.

Enforced and instruction only: the lock, the read policy (spelling, links, walks), the stage and payload hashes,
the single use and expiry of `verify-go --send`, the infrastructure re-approval rules and the routing rule are
enforced by the scripts. That the Executor runs `verify-go --send` before a send, and that a `--go` is really the
user's reply, rest on the agents following their instructions: the scripts receive text, they do not
authenticate anyone. The tool lists of the DevOps, Judge and Observer agents (Read, Glob, Grep) are enforced by
Claude Code; the Builder's and Concierge's shells are not narrowed by the plugin.

Known limitations: tested on Windows 11 only (Python 3.12.10); the `fcntl` path for Linux and macOS is written but
not run. Symbolic links could not be created on the test machine without elevation: junction cases are tested,
symbolic-link cases skip there. Hard links are not detected. Deny rules are read from the project's own settings
files only, not from user or managed settings. Matching is case-insensitive on Windows and macOS, which may hide
more than Claude Code does. The demo freeze still leaves out build output and dot folders (a recorded snapshot,
not a lock). Restricted files in a dispatch snapshot are compared by size and time only. A 0.8.0 process can
still break a 0.9.0 lock that it sees older than 120 seconds (0.8.0's own rule); upgrade by closing every older
session first (README, Update). An infrastructure change can be proposed without a ledger task. The journal is tamper-evident, not tamper-proof.
Live validation (Windows 11, one synthetic project with a local bare Git repository as its remote, Claude Code
sessions running the installed 0.9.0, confirmed from the session records): FAST routing; a STANDARD task through
Builder and Judge; a requirement correction and a follow-up task; the execution budget kept across these steps; an
outbound review with the user's explicit go recorded; `T verify-go ID --send` followed by the authorized push to the
local repository; and a second `verify-go` of the same completed outbound task refused. No Git transfer left the
machine. Not verified live: that the single use of a go is enforced before a task completes (the refusal above was
seen only after the task had completed; the single use and expiry are covered by the deterministic tests).

Out-of-band push seen during the live test: in an earlier test session a branch was pushed to the local test
repository outside the gate, without a ledger task reaching `verify-go --send`. The user had that task cancelled and
the push recorded as out-of-band, without retroactive approval; the audit history was kept. AgentCore can refuse a
go and record what its own commands do, but it cannot technically stop a Git command run by the Builder's or
Concierge's shell against its instructions, by another Claude Code session or by the user in a terminal.

Upgrade: mixed-version locking is only partly compatible (see above), so close every older AgentCore session
before upgrading. Untested: the live A/B token benchmark (`docs/benchmark-protocol.md`), Linux, macOS, Penpot and
every live infrastructure integration.

## 0.8.0

Infrastructure governance: safe, bounded, auditable work on servers, deployments, backups,
certificates and environments, relying on technical controls where they exist and saying where they
do not. Everything in 0.7.0 is kept: the four agents, nine skills, thirteen playbooks, eleven stack
notes, the fast, standard and strict modes, budgets and anti-loop rules, user intent and requirement
revisions, adaptive verification, the two-stage Blind Judge, Review Arbitration, analytics and
distillation, the Knowledge Engine, product delivery, visual QA and Penpot, every gate and the runtime
isolation. No OpenAI, Codex or other provider; nothing installed or connected. Design:
`docs/decisions/0015`; protocol: `skills/specialized-workflows/references/infrastructure/governance.md`.

- **No remote execution.** No supported mechanism restricts a shell, SSH, database or cloud client
  used from a plugin, so AgentCore plans, validates, approves, simulates and hands over. The only
  operation it runs is `config-metadata` (local, in-process, read-only hashing of a project file).
  Without a restricted executor, `I run` is denied: the system fails safe.
- **Infrastructure script** (`lib/agentcore_infra.py`, `I`): per project in the runtime directory,
  standard library, no network. Registry with one client and project (never moved), records with
  environment, source of the classification, services, configuration paths, capabilities, playbooks,
  risks, dependencies and credential references (`SCHEME:LOCATOR`, never values). Secret-looking
  values and secret field names are refused everywhere. Identity verification with the user's words,
  stale after a change or 90 days.
- **Environments** local, development, testing, staging, production, unknown; a classification needs
  the user's words or a project file naming it, reclassifying needs the user's words again; unknown
  is never safe (dry runs only; strict mode like production).
- **Context hierarchy** core, company, client, project, component, environment: single registered
  files, outside the project only with the user's words, hashed and reported as CHANGED; never
  folders, `.env` files or parent and sibling directories.
- **Typed operations, deny by default**: nine read-only and eight change operations; parameters
  validated against the record (a service must be listed, a path must be a registered configuration
  file, versions and counts by strict patterns). No command strings, executables or interpolation.
- **Approval binding.** `I review` shows the operation with a sha256 over target, environment,
  operation, parameters, payload, requirement revision, record and observed state; `I approve` needs
  that review shown, a 12-character prefix and the user's own go (not the original request or the
  operation's reason). Any change, expiry (24 hours by default, 168 at most) or one use invalidates
  it; a staging approval never covers production. Production and staging changes need complete review
  fields (a real rollback included), a verified identity and a current, non-synthetic observation.
- **Sentinel** (`I check`): deterministic verdicts for simulate, approve, handover and run from
  target, environment, capability, parameters, playbook, review fields, identity, current state,
  re-observation after a failure (executed or reported), the bound ledger task's scope, revision and
  mode, the operation budget, dry-run budget, approval and executor. No agent, monitor or hook.
- **Journal**: hash-chained JSONL with a head file; proposed, simulated, approved, handed over,
  executed, failed and claimed entries kept apart; no secret values or whole configuration files; log
  excerpts redacted and bounded. Tamper-evident, not tamper-proof (local, same user).
- **Drift** (`I baseline`, `I drift`): DRIFT, POSSIBLE DRIFT (stale or synthetic observation), MISSING,
  NEW, UNCHANGED; exit 1 only on confirmed drift; nothing corrected, no background scan.
- **Crypto readiness**: an explicit `crypto-readiness` playbook (min. standard) and `I crypto add|report`:
  an inventory by category, location, owner and change method, classified by established families,
  with review dates and dated advisory references; private keys refused. Ideas adapted, in our own
  words, from crypto-readiness-kit (MIT; provenance in `docs/decisions/0015`).
- **DevOps agent** (`agent-core:devops`, Sonnet, medium, 10 turns, Read, Glob, Grep): inventory,
  configuration review, plans, drift and incident analysis as structured blocks; never connects,
  changes or approves. The ledger starts it only for `--infra`, devops or crypto-readiness tasks,
  never in fast mode, once per attempt, within the planning budget.
- **Ledger**: `add-task --infra RECORD` (refused in fast mode; staging, production and unknown need
  strict); the review package's "Infrastructure" section (record changes, journal integrity, each
  operation's labelled outcomes and approval state); audit findings for changed records, broken
  journals and invalid approvals; the Builder's brief names the record without its details.
- **Knowledge**: verified records become `infrastructure`, `environment`, `client` and `risk` nodes
  (no credential references, observations or journal), retrieved only for devops or crypto-readiness
  work and never in fast mode; `infrastructure` learning candidates.
- **Playbooks**: the `devops` playbook gains a short on-demand section; nine infrastructure playbooks
  (read-only assessment, deployment preparation, service configuration review, migration planning,
  backup verification, rollback preparation, certificate readiness, configuration drift, incident
  documentation) and the governance protocol in `references/infrastructure/`, read only when needed.
- **Tests**: twenty deterministic tests on synthetic fixtures (registry, isolation, context,
  environments, parameters, approvals and invalidation, expiry, labelled outcomes, journal tampering
  and redaction, Sentinel scope and budget, DevOps role, drift, read policy, crypto, knowledge
  bounds, fast mode, migration, progressive disclosure).

- **Approvals** are single-use and bound to the operation id, its payload hash, target, environment,
  the target record and its verification, the observed state and baseline, the playbook and the bound
  task's requirement revision; any change invalidates them, and they expire (24 hours by default,
  168 at most). Once an operation is handed over or executed, the Sentinel refuses to approve or hand
  it over again: a new run needs a new operation. Approval and handover each check and write under
  one per-project lock, so concurrent sessions and worktrees of the same project share one journal
  and cannot both use one approval.
- **Read policy**: configuration references, environment sources, context sources inside the
  project, files given to `observe` and the `config-metadata` read follow the project's `Read()` deny
  rules and `K exclude`; a context source is checked against them before any byte is read.

What is enforced, and what is instruction only:

- Enforced by the `I` script (deterministic, tested): no remote executor exists, so `I run` is denied
  for everything but the local `config-metadata` read; the Sentinel verdicts; approval binding,
  expiry and single use; the read policy and the refusal of secret values; the hash chain.
- Enforced by Claude Code: the DevOps, Judge and Observer agents' tool lists (Read, Glob, Grep only).
- Instruction only: the Builder's and Concierge's shells cannot be narrowed by a plugin, so staying
  off servers, SSH, databases and cloud clients is an instruction for them. The script cannot tell
  whether the `--go` it is given was really the user's reply to the review; that rests on the
  Concierge following the gate. Read is not path-restricted beyond the project's own deny rules.

Known limitations: the journal is local and editable by the same user: it is tamper-evident (a
broken chain or head is detected by `I journal verify`), not tamper-proof. The lock is a lock file
that is broken after 120 seconds, so a writer stalled longer than that could overlap another.
Observations and reported outcomes are only as true as their source. All infrastructure tests use
synthetic fixtures: nothing has been tested against a live server, deployment, backup, certificate
store or real client environment, and the DevOps agent has not been exercised in a live session.
There is no remote executor, so every change is handed over. Penpot remains experimental.

## 0.7.0

Product delivery: a bounded lifecycle from client requirements and meeting transcripts through
research, UX, UI, use cases, implementation, functional and visual QA, delivery evidence and an
optional demo code freeze, in the smallest profile that fits. All four agents, the nine skills, the
twelve playbooks of 0.6.0, eleven stack notes, the fast, standard and strict modes, budgets, anti-loop
rules, user intent and requirement revisions, adaptive verification, the two-stage Blind Judge, Review
Arbitration, the Observer's ORCHESTRATION mode, rejection analytics, instruction distillation, the
Knowledge Engine and graph, project skill evolution, exclusions, runtime isolation, every approval gate,
the read-only Judge and Observer and the experimental, optional Penpot workflow are kept. No new agent
or skill; no OpenAI, Codex or other provider integration; no infrastructure governance (0.8.0). Design:
`docs/decisions/0014`; playbook: `skills/specialized-workflows/references/workflows/product-delivery.md`.

- **One playbook, seven stage references.** `product-delivery` is the thirteenth playbook, routed by
  `W suggest` ("build the dashboard from this transcript", "redesign our website", "freeze the demo").
  Stage detail lives in `references/delivery/` (requirements, research, ux-mapping, brand-system,
  use-cases, qa-evidence, demo-freeze), each read only when its stage is next. The `ux-ui`, `qa`,
  `visual-qa` and `penpot` playbooks point to them in a few lines.
- **Profiles.** QUICK CHANGE (implementation and a check; usually no record), FEATURE DELIVERY
  (requirements, UX, UI, use cases, implementation, functional and visual QA), FULL PRODUCT (every
  stage but the demo freeze). `D profile --text` suggests the smallest deterministically; the user's
  choice wins. Profiles complement the execution modes; fast mode loads no delivery context.
- **Delivery record** (`lib/agentcore_delivery.py`, `D`): per project and worktree in the runtime.
  Twelve stages with dependencies (a skipped stage passes its dependencies through); each recorded
  version is copied and hashed and bound to the approved requirements it covers (`--covers`) and the
  versions it builds on. Draft, approved and superseded versions stay apart; `D approve` needs the
  user's words and the sha256 prefix of the version shown, and never covers a later version. A newly
  approved requirements revision invalidates only stages covering a changed requirement and their
  dependents; identical output is UNCHANGED; replacing complete, current output needs `--reason`;
  `D check` says REUSE or RUN; `D next` lists ready work, urgent deliveries first; `D defer`, `D block`
  and `D resume` record why work waits.
- **Requirements from transcripts.** `REQ:` lines labelled stated (with a source), approved (with the
  user's approval), assumption, open, recommendation or out-of-scope, with optional `ACCEPT:` criteria.
  Quotes over 300 characters and transcript-sized files are refused; instruction-like text is flagged
  as data. Only the extraction is kept, never the transcript.
- **Use cases** (`## UC-1` with ten fields) are validated against the approved requirements (in scope,
  existing ids) and, once implementation started, change only with a new requirements revision or the
  user's words.
- **Evidence.** `D evidence add` records a file's sha256, kind, result (passed, failed, blocked,
  not-run, not-applicable), use case or requirement, source, environment, browser, viewport, device
  kind (real-device, real-browser, simulated), matrix cell, capture time only when known, limitation
  and redaction. States are computed: current, changed, missing, outdated (the project changed after a
  build-bound capture), superseded (its use case changed), illustrative (a mockup: never passed).
  Results per use case come only from current evidence. `D evidence verify` records who checked it.
  The compatibility matrix (`D matrix`) is at most 8 cells by default, more only with the user's words,
  24 at most.
- **Read policy.** The delivery script applies the same read policy as the knowledge engine: the
  project's Read() deny rules (a bare Read denies everything) and the user's exclusions (`K exclude`).
  The project snapshot never reads or hashes a hidden file (it counts them as `hidden_by_policy`);
  `D record --file`, `D validate` and `D evidence add` refuse a hidden project path or a folder holding
  one; a recorded file or evidence that becomes hidden later is reported, not re-read.
- **Readiness.** `D readiness` reports approved scope, assumptions, stages, use-case results, evidence,
  matrix coverage, known defects, untested scenarios, blocking issues and recommendations, and keeps
  development completion, customer acceptance (not recorded) and production release (not assessed)
  apart. `D record DID evidence` keeps the report.
- **Demo freeze.** `D freeze` (the user's words; verified work first) records project, worktree,
  branch, commit, file hashes, requirements revision, evidence and known defects; `D freeze-check`
  reports MISMATCH with the changed files; `D unfreeze` keeps the record. A record, not a lock: nothing
  is committed, locked or deployed.
- **Ledger.** `add-task --delivery DID:STAGE` (refused in fast mode) binds a task to the delivery's
  approved requirements revision; `T brief` names the delivery handoff (`D brief`: approved
  requirements, design inputs by path, the relevant use cases); `T evidence` adds a "Product delivery"
  section for the Judge; `T audit` reports a newer approved revision or a mismatched freeze for open
  tasks. Gates, budgets, the Judge and the anti-loop rules are unchanged.
- **Agents.** Concierge: the `D` alias and one paragraph (7 lines). Executor: may run the delivery brief
  line `T brief` prints. Judge: how to read the "Product delivery" section (3 lines). Observer:
  unchanged. Judge and Observer keep Read, Glob and Grep only.
- **Knowledge.** New learning-candidate kinds `research` (needs a source; optional `--review-after`,
  90 days by default through `D research add`), `design` and `brand`. Research is indexed by the
  knowledge engine with its review date; `D research find` reports current or REVIEW DUE so a category
  is not researched again while current. Brand and client material stays in its project.
- **Penpot.** Capabilities re-checked against the official Penpot MCP documentation: the same six
  tools; remote mode cannot export to local files. Tool grants and gates are unchanged; the playbook
  adds the delivery use (boards, tokens, exports as evidence, small scripts confirmed by a read) and a
  local fallback, and the delivery refuses a reversal of the Penpot direction without the user's words.
- **Context size** (characters / 4, estimated, not measured tokens): start-of-session load, prompt plus
  preloaded skills, Concierge ~11.9k -> ~12.3k (+2.9%), Executor ~4.8k -> ~4.9k (+1.9%), Judge ~4.2k ->
  ~4.3k (+3.5%), Observer ~3.9k -> ~3.9k (+1.9%, the operating rules only). On demand: the playbook
  ~2.2k, one stage reference ~0.45k-1.2k.
- **Migration.** Nothing to migrate; nothing is rewritten. Sessions from 0.6.0 continue (no `delivery`
  field, no "Product delivery" section). Deliveries exist only once started.
- **Tests.** 25 new deterministic tests (profiles, stage dependencies, drafts and approvals, reuse,
  deferral and priority, requirement provenance, briefs, invalidation, use cases, evidence and its
  invalidation, the matrix, the freeze, ledger binding, gates and budgets, fast mode, isolation, Penpot,
  research and knowledge, brand rules, no network, layout, the read policy); the manifest test now expects 0.7.0 and
  thirteen playbooks.
- **Known limitations.** Nothing of 0.7.0 has run in a live agent session yet; the deterministic tests
  cover the scripts' logic only, with synthetic fixtures (no real transcript, project, browser or
  Penpot file). Extraction, research, UX and UI quality, evidence content (a capture is what it claims)
  and the choice of stages remain instructions. No real browser, device or video verification has
  been performed: browser, viewport, device and recording fields are metadata the caller supplies, and
  AgentCore does not capture or inspect screenshots or recordings itself. The Penpot integration
  remains experimental and unverified against live Penpot MCP access. The project snapshot hashes every
  tracked and untracked file the read policy allows on each status, readiness or freeze check, which
  can be slow on very large repositories (at most 20000 files). The freeze is a record, not a lock.
  Tests ran on Windows only.

## 0.6.0

Quality and intent: the pipeline keeps to what the user actually asked for, the Builder verifies its
work before the independent review, and review disputes end instead of looping. All four agents, the
nine skills, twelve playbooks, eleven stack notes, the fast, standard and strict modes, budgets,
anti-loop rules, the Blind Judge, approval gates, runtime isolation, the read-only Judge and Observer,
the Knowledge Engine and graph, and the optional Penpot workflow are kept. No new agent or skill; no
OpenAI, Codex or other provider integration. Design: `docs/decisions/0012` and `0013`; protocol:
`skills/task-ledger/references/quality.md`.

- **User intent.** The original request stays U0 in `session.json`; later clarifications, corrections,
  changes, decisions and requests are recorded verbatim (`T intent add --source user --stdin`) in the
  session's `intent.jsonl`, apart from the Concierge's assumptions and interpretations (A#) and the
  Builder's discoveries (B#). Message ids and times are stored only when given and well-formed; the
  Claude Code session id is stored when Claude Code provides it, otherwise "reference not available".
  Nothing from other sessions or whole conversation logs is copied. `T brief ID` gives the Builder the
  user's words first, then the inferences, labelled; the Judge's package shows the same, by source.
- **Requirement revisions.** `T revise ID --intent U# --accept ...` is the only way to change a task's
  criteria: it needs the user's recorded change, correction or decision, refuses unchanged criteria and
  more than 3 revisions, keeps every earlier revision, supersedes the attempt in flight (its late
  results are STALE, its attempt is not counted again, its invocations still count), voids a go given
  before, re-pends the task and names the agents to stop and the dependent tasks. Done tasks are not
  reopened: a follow-up task names them with `--revises`. Budgets are never reset. Judge verdicts bind
  to the revision (`BINDING: ... revision=N`).
- **Intake.** The Concierge classifies every message (new request, clarification, correction, change,
  decision, approval, question, cancellation) before acting; the ledger refuses a task that duplicates
  one already in the session (same title and the same criteria or instructions) unless it was cancelled.
- **Adaptive verification.** Profiles `none`, `targeted`, `tdd`, `strict` per task (`--verify`, with
  `--verify-reason` and a registered `--check` for test-first work; refused in fast mode). The Builder
  writes requirements-first tests where they fit, runs at most 0, 2 or 3 corrective cycles (fast,
  standard, strict) inside its one run, never edits a test to make it pass, never installs a
  dependency, and records the runs in `artifacts/[ID]/verification-[attempt].md`. The ledger parses
  that record: the test-first sequence is `complete` when at least one behaviour test failed before
  the change with its failure recorded (a meaningful RED; an error is not one) and every test passes
  after it; regression tests (`| regression`) may pass before. Cycles over the budget are flagged
  afterwards: the limit is not a live interruption (only `maxTurns` is). TDD is never required for
  documentation, disposable helpers or trivial non-functional changes. The record is the Builder's
  evidence, kept apart from the Concierge's independent checks.
- **Two-stage review and structured findings.** The Judge reviews the clean-room package first and may
  open the Builder's recorded report (`T record-builder`) only for a specific concern, naming it with a
  `STAGE2:` line. Findings use `FINDING: id | C#|P-…|- | category | severity | blocking | source |
  evidence | fix: …` with eleven categories; an optional improvement, cosmetic preference, formatting
  or unconfirmed doubt never blocks, and a blocking finding needs evidence and a fix. Every FAIL needs a
  blocking finding in a structured report. Each finding gets a stable id (category, criterion text,
  source file without line), so the same defect is recognised across attempts. Reports without
  `FINDING:` lines remain valid.
- **Review Arbitration.** After a second rejection of a task the ledger refuses another retry until the
  Concierge records `T arbitrate ID`: each blocking item assessed valid, invalid or optional with a
  reason, and one outcome. RETRY needs a valid item, attempts and invocations left and no deterministic
  stop; REVIEW_AGAIN (one fresh blind review, once per task) only when no item is valid;
  OPTIONAL_FOLLOW_UP, STOP_AND_REPORT, BLOCKED and ASK_USER end the task's work. An arbitration never
  approves anything: only a Judge verdict does.
- **Orchestration checks.** `T audit` checks the ledger's facts (duplicates, user changes applied to no
  task, agents on superseded revisions or closed tasks, due arbitrations, open Observer corrections,
  test-first tasks done without a complete record, exhausted budgets). The Observer gains an
  ORCHESTRATION review of the Concierge's own decisions, on demand only (`invoke --review
  orchestration`, once per attempt, never in fast mode), ending in CONSISTENT or CORRECT.
- **Rejection analytics.** New `lib/agentcore_quality.py analytics` reads only the current project's
  own ledgers (default the last 10 days, at most 365; `--since`/`--until`, `--limit`, `--json`) and
  reports measured values (categories, failing criteria, evidence gaps, repeated defects, arbitration
  outcomes, loop stops, first-pass approval, attempts, revisions, durations), values reported by agents
  (tokens, agent time) and what is not available, with no estimates presented as measurements.
  `--record` keeps at most three unverified learning candidates, deduplicated. Example on a synthetic
  project (three tasks with the same criteria; two rejected for the same defect at different lines):

  ```
  first-pass approval: 0.33 (1 of 3 tasks with a verdict were approved at their first review)
  rejection categories: {'functional-defect': 2}
  repeated failing criteria: {'totals over 100 get 10% off': 2}
  evidence gaps (NOT CHECKED or BLOCKED): {'nothing else changed': 1}
  repeated defects (stable finding ids): {'F-b544b072 (functional-defect in src/cart.py)': 2}
  Reported by agents (not measured): {'agent_duration_ms_total': None, 'tokens_total': None, ...}
  Not available: time spent by the user, cost, tokens of the Concierge itself, agent durations ...
  ```
- **Instruction distillation.** `agentcore_quality.py distill` reads the project's instruction files
  through the knowledge engine's discovery and exclusions, writes nothing, and proposes: files over a
  length limit, lines that weaken a policy, absolute wording for preferences, and duplicated lines.
  Hard invariants (secrets, permissions, approvals, isolation, read-only roles, budgets, evidence,
  production operations, installs, migrations) are listed as KEEP and never proposed. `managing-skills`
  gains `references/instruction-maintenance.md`: every change still goes through its review and the
  user's go.
- **Learning candidates.** New kinds `misunderstanding`, `verification`, `review-finding` and
  `orchestration` (problem or solution records in the knowledge index).
- **Agents.** The Concierge records intent and revisions, chooses profiles, arbitrates and reports the
  verification honestly; the Builder starts from `T brief`, verifies and reports `VERIFICATION:`; the
  Judge reviews in two stages with structured findings; the Observer has the ORCHESTRATION mode. Tools,
  models and turn limits are unchanged. The four agent prompts were distilled (690 to 560 lines, about 22%
  fewer tokens): procedure that a reference already held is a pointer to its section, which a test
  checks exists; the Concierge reads gates.md and quality.md only before its first changing task.
- **Fast mode** stays as light as before: no intent file unless the user corrects something, no
  internal retry, no arbitration, no Observer.
- **Migration.** Nothing to migrate; no runtime file is rewritten and closed sessions are only read.
  Open sessions continue (tasks without `revision` are on revision 1, without `verify` behave as
  `none`; `budget.json` without the new limit gets the mode's default). New ledgers carry
  `ledger_schema: 2`.
- **Tests.** 28 new deterministic tests (intent, revisions, intake, verification, findings,
  arbitration, orchestration, analytics, distillation, fast mode, migration and manifests).
- **Known limitations.** Verified live: the plugin loads, a FAST read-only diagnostic session runs, and
  existing knowledge records are retrieved without rebuilding the index. Not yet exercised in a live
  session: STANDARD and STRICT changing tasks, `T revise` after a mid-task correction, review
  arbitration, the Observer's ORCHESTRATION mode, the Judge's two-stage review and adaptive verification
  on a real project, and `T audit` and distillation on real ledgers and instructions; the deterministic
  tests cover their logic only. The context and prompt reductions are estimates from line and file
  counts, not measured token usage. Tests ran on Windows only.

## 0.5.0

Knowledge Evolution Engine: every project builds up its own reusable knowledge, skills, rules and
decision records, and each task starts from the few records that bear on it. All four agents, the nine
skills, twelve playbooks, eleven stack notes, the fast, standard and strict modes, budgets, anti-loop
rules, the clean-room Judge, gates, runtime isolation, the read-only Judge and Observer and the optional,
experimental Penpot workflow are kept. No new agent or skill; no OpenAI, Codex or other provider
integration. Design: `docs/decisions/0009`, `0010` and `0011`.

- **Knowledge layers.** The core (read-only), the project's instructions, verified reusable project
  knowledge (its skill references and playbooks, rules, decision records, verified candidates) and
  runtime observations. Nothing moves between projects or into the core automatically; project
  knowledge lives in the project's own files and the runtime, so plugin updates never touch it.
- **New `lib/agentcore_knowledge.py`** (standard library and SQLite; no model, network, embeddings or
  server; starts no agent). `init` bootstraps a profile and index from a fixed list of Markdown places
  (at most 400 files) and the application components bounded discovery finds; it does nothing when no
  relevant file changed and writes nothing to the project. `summary`, `status`, `inspect`, `context`,
  `related`, `graph`, `proposals`, `check`, `stale`, `mark`, `relate`, `rebuild`, `maintain`, `memory`,
  `exclude` and `core-draft`.
- **Index and graph.** Records with a stable id, type, project key, title, summary, source path and
  sha256, tags, creation and verification dates, verification and lifecycle status; edges
  (depends_on, applies_to, implemented_in, verified_by, conflicts_with, supersedes, relates_to, solves,
  derived_from) marked verified only when the sources show them, otherwise proposed. Bounded
  breadth-first traversal (depth at most 3, at most 50 results). The index is derived from the project's
  files, `learning/candidates.jsonl` and the new `knowledge/state.jsonl`, and can be rebuilt; it is
  written atomically, one build per worktree at a time.
- **Context retrieval.** `context` returns a compact package (default 6 records, depth 1, 3 neighbours,
  2400 characters, with estimated tokens labelled as estimates; ceilings 20, 3, 10, 12000; configurable
  in the runtime `config.json`), skips `CLAUDE.md`, out-of-use, suspicious and unverified records, marks
  stale ones, and loads nothing in fast mode unless forced.
- **Learning candidates.** New kinds `decision` and `config`; `--scope`, `--usefulness`, `--tags` and
  `--verified-by`; status `verified` (needs evidence, stays open for review). Deduplication ignores case,
  digits and punctuation, and a repeat from the same source adds nothing. Existing candidates keep their
  ids.
- **Lifecycle and stale knowledge.** candidate, verified, active, stale, superseded, archived, rejected;
  stale when a source changed since it was verified, is missing, a dependency changed, or it names files
  missing in the checkout. Marked for verification, never deleted; decision history is kept.
- **Conflict checks.** Confirmed: identifier and structure problems, outdated references, duplicate
  instruction lines. Possible (for a semantic review): opposite instructions, core-name collisions,
  project text that may weaken a mandatory AgentCore policy. Suspicious: stored text that reads like an
  instruction to an agent, never retrieved.
- **Skill evolution.** `managing-skills` handles initialising, showing, finding and maintaining project
  knowledge, and its batch review starts from `proposals` (updates to existing skills and rules first,
  playbooks for repeated procedures, a new skill only for a workflow seen three times, merges, retiring
  archived files, moving detail out of a long `CLAUDE.md`). New reference
  `references/knowledge-engine.md`. Nothing learned changes the plugin, a policy, a gate or a tool list.
- **Core contribution.** `core-draft` refuses drafts with paths, e-mail addresses, non-public URLs, IP
  addresses, internal host names, secrets or the project's name, and keeps clean drafts in the runtime
  for the outbound review and the user's go.
- **Agents.** Concierge: retrieves context once per domain in standard and strict mode, passes record
  ids and paths in briefs, names sources on tasks, records candidates with provenance and scope (at most
  three per session, verified only after a Judge approval). Builder: uses named knowledge, checks it
  against the code, reports `REUSABLE:` lines, never verifies its own conclusions. Judge: reads named
  sources itself and never trusts stored knowledge because it exists. Observer: names context bloat,
  repeated research, unnecessary knowledge files and conflicting instructions when relevant. Tool lists,
  models and turn limits are unchanged.
- **Nested applications and application knowledge** (a live smoke test found an index of four
  metadata records for a repository whose Laravel application sits in a subfolder: detection read only
  the top level). `workflows.py detect` now finds component folders by bounded, breadth-first discovery
  of folder listings (depth 4, 500 folders, 20000 entries, 20 components by default, with ceilings;
  configurable per user or per project in the runtime; dependency, build, cache, hidden, virtual
  environment and symlinked folders, `Read(...)`-denied paths of the project's Claude Code settings and
  user exclusions never entered; never an unrestricted walk) and detects each component's stack (new:
  Filament, Livewire, Vite, TypeScript, Tailwind). The index records `component:[folder]`,
  `dependency:[manifest]#[package]` (declared constraint and section; the version a `composer.lock` or
  `package-lock.json` resolves, as "locked"; installed packages never read) and `file:[manifest]`
  records, each with its exact source path and sha256, as `extracted` (never `verified` automatically),
  with the relations project contains component, component uses technology and depends_on dependency,
  dependency and technology declared_in file, component contains folder, workflow applies_to component.
  No `CLAUDE.md` is needed, and `init` only mentions one as optional.
- **Component retrieval.** `context --component FOLDER` keeps a task to one application; a `--file`
  inside a component favours its records.
- **Retrieval diagnostics.** `context` says why it returned nothing (`no-index`, `empty`,
  `metadata-only`, `excluded` with the reasons, `no-match`) and when everything it returned is stale. New
  read-only `status` and `inspect` (read-only SQLite connection, bounded, never build or write); the
  Concierge may run them and `summary` without wider shell use.
- **Incremental bootstrap.** The fingerprint covers every discovered component's manifests, lock and
  configuration files and the discovery settings, so a changed manifest refreshes the index without a
  rebuild; `init` reports the records added, changed and removed, and the rest stay identical. A verified
  component or dependency keeps its verification through changes that keep its facts (formatting); when
  a declared value changes it becomes stale and shows the verified value. One record per id and one edge
  per (src, rel, dst).
- **One read policy, enforced by the scripts.** Claude Code's permission rules do not reach a Python
  process, so the scripts apply the project's `Read(...)` deny rules (including `//absolute` paths inside
  the project) and the user's exclusions themselves, to discovery, top-level detection, Markdown sources,
  manifest and lock extraction, hashing, the refresh fingerprint, retrieval, `inspect` and `status`. A
  bare `Read` deny stops every read of project content, top-level stack detection and `CLAUDE.md`
  included. Records indexed before a path was excluded are hidden at once and dropped at the next
  refresh; lifecycle decisions and relations about them are kept in `state.jsonl` but not applied.
- **Exclusions kept per project.** New `exclude --add/--remove` (and `init --exclude`) stores project
  exclusions in the project's runtime `config.json`, never in the project; every later refresh,
  retrieval and `workflows.py detect` applies them. The Concierge may add one the user asked for.
- **`.gitignore` in discovery.** `.gitignore` files of the folders discovery lists anyway, and
  `.git/info/exclude`, keep ignored folders and manifests out of component discovery (switch:
  `"gitignore": false`). No extra walk.
- **No discovery walk in fast mode.** The Concierge runs `K init` once per session in standard and
  strict mode and routes with `workflows.py suggest --techs` (new: reuses the known stack); in fast mode
  `suggest --no-detect`. `context --mode fast --force` uses the existing index without a refresh. One
  discovery walk per process.
- **Auto-memory.** New `memory`: a read-only evaluation of Claude Code's auto-memory for the project;
  secrets, text aimed at agents, transcripts, personal (`user`) and `reference` memories, e-mail
  addresses and paths outside the project are excluded; `--adopt` records an accepted entry as an
  unverified candidate with provenance (file and sha256). Memory files are never changed.
- **Ledger.** New optional task field `knowledge` (`add-task --knowledge PATH`, at most six project
  files, inside the project, existing when added); the review package lists each with its sha256. No
  budget changes.
- **Docs.** Operating rules (knowledge layers, untrusted knowledge, learning limits), gates.md and the
  task ledger, specialized workflows, project extensions, README (commands, limits, security, retention),
  decisions 0009 and 0010, 0001 marked as extended.
- **Tests.** Project and worktree isolation, record creation, candidate deduplication, source hashing,
  stale detection, graph and retrieval limits, conflicting identifiers, missing sources, index
  rebuilding, concurrent writes, path traversal, secret exclusion, the knowledge field on tasks, and
  that the engine starts no process and documents every command.

Known limitations in 0.5.0:

- **Fast mode** savings (`context --mode fast`, `suggest --no-detect`, one discovery walk per process)
  are verified at script level only, not measured end to end in a live Concierge session.
- **Exclusions** (`K exclude`, `Read` deny rules) are enforced by the AgentCore scripts only. Claude
  Code's own tools follow its permission rules; prose such as "do not look at legacy/" is an
  instruction, not enforcement. User and managed settings, `core.excludesFile` and `.gitignore`
  negations under an ignored folder are not read.
- **Secret and personal-data detection** uses patterns and catches common forms only. It does not
  replace the outbound review before anything is shared.
- **Bounded discovery** reads at most 400 Markdown sources and the components the bounded walk finds;
  anything beyond those limits is not indexed.
- **Knowledge stays on one machine.** The index, candidates and runtime records live in the user's
  runtime directory and are not shared or synced between machines or teammates; only knowledge
  committed to the project's own files travels with the project.
- **Penpot** remains experimental, as in 0.4.0: not verified against live Penpot MCP tool access.

Migration from 0.4.0: install the update and restart. Nothing is created in projects. Candidates from
0.2.0 and 0.4.0 are kept; the first knowledge command in a project builds its index in the runtime
directory. Running Concierge sessions continue (their tasks have no `knowledge`).

## 0.4.0

Specialized workflows and design intelligence. All four agents, the eight existing skills, the
execution modes, budgets, anti-loop rules, the clean-room Judge, gates, runtime isolation and the
read-only Judge and Observer are kept. There is no 0.3.0 release; integrations with external AI
providers and Codex are not part of this version. Design: `docs/decisions/0007` and `0008`.

- **Penpot is experimental.** The optional Penpot workflow is documented but not yet verified against
  live Penpot MCP tool access, and its approval gates have not been exercised end to end. Treat it as
  experimental and use it only on a scratch file until both are verified.

- **New skill `specialized-workflows`.** A small router and on-demand playbooks for architecture,
  backend, frontend, UX/UI design, database, QA, DevOps, security, performance and technical SEO, plus
  optional visual QA and Penpot. Each playbook has a trigger, preconditions, tools, steps, an
  acceptance-criteria template, verification, stop conditions and rollback. Short stack notes for
  Laravel and PHP, WordPress and WooCommerce, React, Vue and Inertia, Django and Python, Node.js, SQL,
  Docker, Nginx, Linux servers and CI/CD load only when detected and needed. No new agents.
- **`workflows.py`** (standard library, writes nothing): `detect` reads a fixed list of configuration
  files at the project's top level, never the whole repository, and reports project skills, rules and
  project-scope MCP server names (never values); `suggest` returns at most two playbooks (three on
  request) and only the stack notes they use; `list`; read-only design checks `contrast` (WCAG),
  `tokens` and `tokens-diff` (CSS/SCSS/LESS and JSON design tokens, Penpot and Tokens Studio sets).
- **Routing in the Concierge.** It routes before planning, reads only the printed files, prefers
  project skills and rules, takes only the template criteria the request needs, records playbooks on
  the task, and passes their paths in briefs. The Builder follows them; the Judge reads only their
  Verification section and never adds criteria. Workflows change no budget.
- **Ledger.** New task field `workflows` (`add-task --workflow`, at most three; a core playbook,
  `penpot:design-to-code|code-to-design|audit`, or `project:[skill]`). Refused: unknown playbooks, a
  Penpot task that is not risky, a Penpot design change that is not gated outbound, and (exit 2) the
  reverse Penpot direction or a second Penpot audit in one session. The review package lists the
  task's playbooks and every file in the session's new `artifacts/[ID]/` folder with its sha256.
- **Optional Penpot workflow.** Design-to-code, code-to-design and audits of one named file through the
  user's own Penpot MCP server. Only the Builder has Penpot tools (`high_level_overview`,
  `penpot_api_info`, `export_shape`, `execute_code`); `submit_feedback` and `import_image` are
  disallowed. The Judge, Observer and Concierge carry `disallowedTools: mcp__penpot__*` and keep their
  tool lists. The Observer reads every `execute_code` script; a design change is outbound, with the
  scripts as the payload the user approves. Setup and authentication: `docs/penpot-setup.md`. Nothing
  is installed or connected by the plugin.
- **Optional visual QA.** Existing screenshots, Penpot exports, the project's existing Playwright
  configuration (only when requested or required) and, in a normal session, available browser tools;
  evidence is kept apart from preferences, and nothing is installed.
- **Gates.** Changes to externally stored documents and remote actions are outbound and risky;
  general-purpose external execution tools are risky; `penpot.txt` and `remote.txt` payload formats;
  `workflows.py contrast` and `tokens-diff` are allowed Judge checks.
- **Docs.** Operating rules, project extensions (project workflows stay in the project), decision 0005
  updated, `docs/optional-integrations.md` points to the Penpot implementation.
- **Tests.** Routing, detection without a repository walk, design checks, workflow validation and
  session rules, unchanged budgets, review-package artifacts, tool separation and a scan for
  credentials and private details.

Migration from 0.2.0: install the update and restart. Sessions and ledgers from 0.2.0 continue
unchanged (their tasks have no `workflows`). Penpot needs your own setup (`docs/penpot-setup.md`); the
server must be named `penpot` for the Builder to see its tools.

## 0.2.0

Bounded, adaptive and evolving pipeline. All four agents, eight skills, security policies, approval
gates, runtime isolation and read-only roles are kept; the executor keeps its identifier (its role is
now called the Builder). Design: `docs/decisions/0001` to `0006`.

- **Execution modes.** `fast`, `standard` and `strict`, chosen by the Concierge, overridable by the
  user, recorded with `tasks.py mode`. No mode skips a gate, an approval or the Judge for a change.
  Routine plans no longer wait for the user.
- **Budgets enforced by the ledger.** Per mode: tasks per session (1/3/5), attempts per task (1/2/3),
  agent invocations per session (3/16/40) with planning, Judge and Observer sub-limits, two agents at a
  time; target durations 180/600/1200 s are advisory. New `budget.json` per session; usage is counted
  from the ledger, so splitting or renaming tasks never resets it. Defaults can be set in the runtime
  `config.json`. New commands `mode`, `budget`, `close`.
- **Invocation tracking.** Every agent call is registered with `invoke` (refused beyond a budget, for a
  terminal task, or when it would restart a step) and closed with `finish` (agent id, reported tokens,
  tool uses, duration). Late results of superseded attempts are `STALE`, repeated completions
  `DUPLICATE`; `cancel` records whether an agent was really stopped. The Concierge may use `TaskStop`
  for an obsolete agent and has no `SendMessage`, so a turn-limited agent is never resumed.
- **Anti-loop rules.** A retry needs `--hypothesis` and `--expect` (or the user's own words) and is
  refused after the same error twice, the same failing criteria twice, no change in files and check
  results, a repeated hypothesis, an Observer `STOP`, or exhausted attempts or invocations; strict mode
  needs an Observer LOOP review before a third attempt.
- **States.** New `blocked` (waits for the user's words) and `stopped` (terminal, with its reason);
  `cancelled` is now terminal; `failed`, `blocked` and `stopped` need a reason.
- **Clean-room Judge.** `evidence` now writes the whole review package: the request verbatim, the
  criteria `C1..Cn` and their hash, the go, this attempt's Observer verdicts, ledger-computed file
  changes, git facts and check output with secrets redacted, without the Builder's claims or earlier
  verdicts. The Judge gets only that, answers per criterion with BLOCKING and OPTIONAL findings and a
  `BINDING` line, and its report is recorded with the new `record-judge`. `done` needs that bound
  APPROVED (only a fast-mode task with no gate, not risky and no changed file needs none). Acceptance criteria are
  hashed when added and immutable.
- **Agent settings.** `model`, `effort` and `maxTurns`: Concierge Sonnet/medium; Builder Sonnet/medium,
  20 turns; Judge Sonnet/medium, 8 turns; Observer Haiku/low, 6 turns. The Builder reports facts
  (changed files, commands with exit codes, observations, unresolved points), no self-assessment, and
  never starts `claude` or other agent sessions. The Observer's LOOP review also covers progress, scope
  drift and budget, and may end with `OBSERVER: STOP`.
- **Project learning.** `agentcore_runtime.py learn add|list|mark` keeps learning candidates per
  project in the runtime directory; `managing-skills` reviews them in batches, knows `.claude/rules/`,
  and has a new reference for project extensions, initialisation, contributing to the core and Codex
  side by side. `inventory.py` lists rules, Codex skills and agents' `effort` and `maxTurns`.
- **Operating rules**: the core, project and runtime layers, and learning candidates.
- **Docs.** Decision records in `docs/decisions/`; `docs/optional-integrations.md` (provider-neutral
  Observer with an optional OpenAI design, Codex interoperability, Penpot workflow, security-readiness
  extension: designs only, nothing installed or called); `CONTRIBUTING.md` (maintenance and release).
- **Tests.** `tests/test_agentcore.py`: deterministic tests of budgets, anti-loop rules, states, stale
  and duplicate results, bindings, integrity, gates, isolation, learning, agent definitions and versions.

Migration from 0.1.1: install the update and restart. A Concierge session started with 0.1.1 needs
`T mode ...` before it continues; its earlier agent calls were not counted, a `cancelled` task can no
longer be reopened, and `set ID pending` needs `--hypothesis`/`--expect` or `--user`. Runtime state
and project files are unchanged.

## 0.1.1

Prepared for central distribution through GitHub, and renamed AgentCore.

- **Renamed: HITEXIS Hive Mind is now AgentCore.** Display name AgentCore; plugin identifier
  `hitexis-hive-mind` -> `agent-core`; marketplace identifier `hitexis` -> `agent-core` (install id
  `agent-core@agent-core`). Agents and skills are now `agent-core:[name]`, including the Concierge's
  `Agent(agent-core:executor, agent-core:judge, agent-core:observer)` allow-list. Ownership stays with
  HITEXIS. An installed `hitexis-hive-mind@hitexis` is not updated in place: uninstall it and install
  `agent-core@agent-core` (README, "Upgrading from hitexis-hive-mind").
- **Runtime directory renamed.** `%LOCALAPPDATA%\AgentCore` on Windows,
  `${XDG_STATE_HOME:-~/.local/state}/AgentCore` on macOS and Linux; the override is now
  `AGENTCORE_RUNTIME_DIR` (`HITEXIS_RUNTIME_DIR` is no longer used as the runtime directory). The
  shared module is `lib/agentcore_runtime.py`. State left in the earlier folder
  (`%LOCALAPPDATA%\HITEXIS\hive-mind`, `${XDG_STATE_HOME:-~/.local/state}/hitexis/hive-mind` or
  `HITEXIS_RUNTIME_DIR`) is never written, moved or deleted: `where` lists it under
  `legacy_runtime_roots`, and a new session notes it once on stderr.
- **GitHub distribution.** `.gitattributes` keeps LF endings in the repository for every OS; the
  marketplace entry carries the plugin's version.
- **Runtime state outside every project.** Concierge ledgers, snapshots, evidence, payloads and
  reviews, outbound evidence and PR texts, and quarantined downloads move from the project's
  `.local-state/` and `.quarantine/` to the user's runtime directory
  (now the AgentCore runtime directory, above). The plugin no longer writes `.gitignore`
  files, and projects need no `.gitignore` or `.git/info/exclude` entry.
- **Isolation by project, worktree and session.** New shared module (now `lib/agentcore_runtime.py`) derives a
  project key from the canonical project path (the repository's main checkout, shared by its
  worktrees), a worktree key from the checkout, and a unique session id. Scripts write only inside the
  current worktree's runtime folder and accept a ledger or `--session` only from that worktree.
- **Original request kept verbatim.** `tasks.py new --stdin` stores the user's request unchanged in
  `session.json` (`request`, `request_sha256`), together with the project and worktree paths and the
  plugin version. The go check compares against it as well.
- **Observer verdicts persisted.** New `tasks.py record-observer ID --mode safety|loop` writes the
  Observer's report verbatim to `observer/` in the session folder and records its verdict line and
  sha256 in the task. `done` on a risky task needs an intact SAFETY CLEAR for the current attempt.
  `evidence` lists every verdict and whether its report is unchanged; the Judge reads the reports.
- **Staging only from the runtime folder.** `stage` refuses a payload or review outside the current
  worktree's runtime folder.
- **`evidence.py git` and `quarantine.py fetch`** take `--session` and print the session folder; without
  it they make a new outbound or inbound session. `quarantine.py` renames auto-loading files in a
  temporary copy before anything reaches the runtime folder, and sanitizes `--name`. `scan.py --out`
  writes only inside the runtime folder.
- **`local_env.md`** moves to the project's folder in the runtime directory; one left at a project root
  is still read.
- Agents, skills and gates updated for the new locations; all four agents, eight skills, tool lists,
  approval gates and read-only roles are unchanged otherwise.
- README: installation, update and launch commands for Windows, macOS and Linux; migration from 0.1.0.

## 0.1.0

First version, tested end to end in a project.
