# 0020 - Execution efficiency and constraint compliance

Date: 11 December 2026. Status: accepted for 1.0.0-rc.4 (synthetic tests only; live validation pending,
`docs/live-validation-rc4.md`). Builds on [0003](0003-clean-room-judge.md),
[0013](0013-adaptive-verification-and-review-arbitration.md), [0017](0017-role-sized-context-and-non-refreshing-reads.md)
and [0019](0019-orchestration-reliability.md).

## Context

The rc.3 live validation (V1, V2, V3 and V5 on disposable synthetic projects; transcripts read for this
release) showed the rc.3 lifecycle rules holding. It also showed weaknesses that were not about
reliability:

- **Cost per task.** The Concierge made ten sequential ledger calls per reviewed task, plus the check
  lines: set dispatched, invoke, finish, record-builder, checks, evidence, invoke the Judge, finish,
  record-judge, set done. Before closing it ran `audit`, `summary` and `budget`, and it ran
  `validate` after `add-task` and `add-task --help` once. At every session start it read gates.md,
  quality.md and dispatch.md (45,582 characters); each Judge read all of gates.md (19,954) for
  one section, and Builders read all of quality.md (16,162) for two. V1 took 23 API calls, V3 58.
- **A user's process constraint was not reviewed.** In V3 the user asked for each file to be edited
  separately and read back after each edit. A Builder batched the read-backs and said so in its
  report. The Judge approved: the package carried the constraint as one line of text, the Judge's
  output had no line for it, and its C lines covered only the outcome. The Concierge noticed only in
  its final summary.
- **Builders ran out of turns.** Two V3 Builders reached the 20-turn limit with no `STATUS: PARTIAL`
  report and were retried. The brief did not state the limit, and tasks were sized by files, not by
  sequential steps.
- **Small friction.** `--gate none` was refused by argparse (V1). TaskStop on an agent that had already
  completed returned "Task X is not running (status: completed)", which was then used as stop evidence.

V2 and V4 were inconclusive: the operator did not send the stop or suspend message, so neither TaskStop
during a run nor the suspend/resume path was exercised. The V1 and V5 checker FAILs were false
positives: a `;` inside a quoted argument, and a `Get-Command` probe read as an install.

## Decision

1. **Constraints are numbered and reviewed.** Each rule in the user's words for how the work is done is
   one `--constraints` (`K1..Kn`). The brief lists them and asks the Builder for one
   `K#: followed|deviated` line each. A reported deviation fails the attempt before any review: the
   ledger refuses `evidence` and `done` (exit 2) with a message naming the constraint and the two ways
   on (a retry that keeps it, or the user's own change through `revise --constraints`). The package
   lists the constraints, and `record-judge` requires one `K#: PASS|FAIL|NOT CHECKED` line per
   constraint; a FAIL rejects and needs a blocking finding that names it. A task without constraints is
   unchanged.
2. **Every criterion and constraint is mandatory.** APPROVED is refused while any C or K line is not
   PASS (NOT CHECKED, BLOCKED, FAIL or missing), and `done` refuses a recorded approval that leaves one
   without PASS. An unverified line rejects; the work and evidence stay, and the honest results are a
   retry that can show it, `blocked` or `stopped` with what was done, or the user's change. No mode
   completes a task with constraints without the Judge (light mode refuses them). Non-blocking findings
   stay optional.
3. **Steps that always follow each other are one call.** `dispatch ID --role executor|planner` is
   `set dispatched` plus `invoke`. `finish ... --report` records the end and the agent's report by its
   role (Builder, Judge, Observer SAFETY or LOOP), and after a Builder prints the check lines; a
   Judge's `--report --done R` also sets the task done when it APPROVED. Each step keeps its own checks
   and refusals, the first refusal stops the rest, and a refused report is kept as before. `add-task`
   validates the ledger; `close` prints each task, the budget and the audit. The single commands stay.
4. **Each role reads only its part.** The Judge's section of gates.md moved, unchanged apart from the
   constraints, into `references/checks.md`; the verification profiles and the Builder's loop and record
   moved from quality.md into `references/verification.md`. The Concierge reads dispatch.md, checks.md
   and verification.md before its first changing task, gates.md only for a gated or risky task, and
   quality.md only when its moment comes (a revision, an arbitration, an orchestration review,
   learning). The Judge reads checks.md (gates.md only for a gated task), the Builder verification.md.
5. **Turn limits are stated and tasks are sized to them.** The brief prints the Builder's turn limit from
   `agents/executor.md` and asks for `STATUS: PARTIAL` with `REMAINING:` lines with about a fifth of it
   left. dispatch.md sizes a task by its sequential steps (about three quarters of the limit), not by its
   file count.
6. **Stop evidence is classified.** The quoted evidence of a cancellation, an unclear end or a
   confirmed stop is recorded with its kind: native completion, confirmed cancellation, stop requested,
   ambiguous, or unconfirmed. Only a shown completion or cancellation settles a run. A bare "not
   running", a turn limit or the completion notification that reports it never settles a run, even a
   `max_turns` end, and a quote that says the run still
   goes or shows no end is refused. This is word matching, not proof that a process ended.
7. `--gate none` is accepted and means no gate.

## Consequences

- A reviewed task takes five Concierge ledger calls plus the check lines (dispatch, finish with the
  Builder's report, evidence, invoke the Judge, finish with its report and `--done`) instead of ten.
  Before its first changing task a Concierge reads 25,469 characters of references (dispatch.md,
  checks.md, verification.md) instead of 45,582 (dispatch.md, gates.md, quality.md), plus gates.md
  (14,306) for a gated or risky task. A Judge reads 7,911 instead of 19,954, a TDD Builder 5,545
  instead of 16,162. These are file sizes, not measured usage; no live saving is claimed until
  `docs/live-validation-rc4.md` is run.
- A constraint the Builder admits breaking can no longer be approved, one the Judge finds broken
  rejects, and one the evidence cannot show is NOT CHECKED and rejects too. The ledger cannot see how
  the Builder worked, only what it reports and what the files and checks show, so a process constraint
  needs a check or a step log to be approved.
- The Concierge start context is almost unchanged in size (44,991 of its 45,000-character ceiling): the
  added instructions were paid for by moving the retry stop-rule list from the task-ledger skill into
  ledger-reference.md, where `SKILL.md` points.
- No agent, tool, hook, permission, provider or mode was added; no limit changed.
