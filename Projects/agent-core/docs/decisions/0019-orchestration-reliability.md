# 0019 - Orchestration reliability: lifecycle, ownership, recoverable reviews and verified isolation

Date: 11 December 2026. Status: accepted for 1.0.0-rc.3 (synthetic tests only; live validation pending,
`docs/live-validation-rc3.md`). Builds on [0004](0004-deterministic-loop-prevention.md),
[0013](0013-adaptive-verification-and-review-arbitration.md), [0016](0016-ownership-safe-locks-and-link-safe-reads.md)
and [0018](0018-light-mode-and-plain-ledger-commands.md).

## Context

Two strict website QA sessions on a Laravel, Vue, Inertia and Filament site (reported observations; the
customer project was not inspected or re-run for this release) showed failures in orchestration, not in the
work itself:

- A Builder that reached its turn limit, or was cancelled, was treated as stopped. A new attempt started
  while the old agent might still be running, and both wrote to the same artifacts folder.
- A Judge report with `STAGE2: none read` was refused as malformed. The refusal stopped the task, nothing
  kept the report, and a chained `record-judge ...; close` closed the session as if the review had been
  recorded.
- An Observer that stalled on a long brief used the task's only SAFETY review. The ledger had no form for
  "clear only if isolation is verified".
- QA "isolation" rested on proxy variables, dummy credentials and a disabled mailer. Results mixed runtime
  execution with source reading, and a large scenario matrix was reported as reviewed when only part of it
  had been.
- Work larger than one session's budget had no way to continue except a new, unrelated session.

Claude Code's documentation (checked for this release) says:
- Subagents from the main conversation run in the background by default and report through a completion
  notification.
- TaskStop requests a stop. Its result and any stop confirmation are not documented.
- `maxTurns` returns output marked partial, and agents are not told how many turns remain.
- The sandbox does not run on native Windows.

## Decision

1. **The ledger tracks whether a run is settled, not only how it ended.** `max_turns`, `timeout` and
   `unknown` ends, and a cancellation, stay unsettled until evidence from Claude Code is recorded:
   `finish --confirmed`, `cancel --stopped yes --evidence` or `confirm-stop`.
   - Until then the ledger refuses, with exit 2, the task's next attempt, its evidence, and another task's
     Builder or Judge that shares its paths or dependencies. Independent work continues.
   - A later report is kept as a late result and is never accepted.
   - Elapsed time is never evidence.
2. **Each attempt owns its resources.** Each attempt gets its own folders (`workspace`). The Builder
   declares what it uses: ports, processes, databases and credential names (`claim`).
   - An ownership check (`owns`) refuses a stale attempt and a process whose start time or command hash
     changed. A PID alone never proves ownership.
   - AgentCore stops nothing itself. The Builder acts only on what `owns` confirms.
3. **Refused reviews are kept and recover in a bounded way.** Every refused Judge or Observer report is
   kept word for word with its sha256.
   - `STAGE2: none` (and its variants) or no STAGE2 line is valid.
   - A format-only correction must keep every line's words; at most two per attempt.
   - A substantive problem gets one fresh Judge review on the same evidence.
   - Nothing turns REJECTED into APPROVED, and APPROVED needs a completed Judge run.
4. **A session cannot be closed as if it were complete.** `close` refuses while anything is unresolved,
   and `close --as completed` refuses unless every task is done.
   - The user can always end a session on purpose: `--as suspended` (resume later) or `--as cancelled`.
   - The Concierge runs one state-changing ledger command per call and checks its exit code.
5. **The Observer gets one bounded recovery.** A positive verdict needs a completed run. One recovery per
   review kind and attempt is allowed, only after the stall's stop is confirmed and with the cause stated.
   A recorded denial is binding.
   - `CLEAR IF isolation-verified` is the only accepted condition, because the ledger can check it.
6. **Large work continues as a plan of bounded sessions.** `new --continues --user` starts the next
   session (at most 6). In the new session, done work is reused, denied work is refused, and `plan`
   shows the totals. There is no scheduler and no automatic continuation.
7. **Dependencies have kinds.** A dependency is technical (the default), safety or evidence. `--after` is
   a preference only and never blocks. Dependents of a failed task are reported, and independent tasks
   continue.
8. **The budget keeps a final-review reserve.** One invocation is kept for each Judge still owed.
   Invocations are counted by purpose. Limits never grow silently.
9. **Live QA requires verified isolation.** A `--requires-isolation` task is dispatched only after a
   Judge-approved, unchanged, recent isolation record the ledger checked as VERIFIED.
   - The record needs an OS-level mechanism, plus controlled local probes with positive controls on every
     outbound path.
   - It also needs a synthetic, separate database and separate storage.
   - Writes to the original project outside the task's paths block `done`.
   - Results use explicit semantics: runtime, source, blocked or not run. A matrix check reports its
     review coverage honestly.
   - Environment checks are limited to non-destructive forms named at planning.
10. **Status is a read-only CLI** (`status`, with an optional `--watch`). It shows recorded state and
    never claims live state. There is no server and no agent behind it.

## Consequences

- Every ledger rule above is deterministic and tested on synthetic fixtures. Whether TaskStop stops an
  agent, whether a turn-limited agent has ended, and whether a network is isolated depend on Claude Code
  or the operating system. The ledger records the evidence and refuses to act without it; it cannot
  observe processes it was not told about.
- A Builder's shell can still ignore its folder or its claims. That is instruction-only and the Judge
  reviews it; AgentCore does not claim to isolate arbitrary shell activity.
- The Concierge prompt grew by about 1,000 characters (still under its ceiling). The procedures live in
  `skills/task-ledger/references/lifecycle.md` and `skills/specialized-workflows/references/qa/runtime-qa.md`,
  read on demand. No token savings are claimed without a live benchmark.
- rc.2 records keep their meaning: an rc.2 `max_turns` counts as ended, and `cancel --stopped no` stays
  unsettled until confirmed.

## Not done

- No process killing.
- No new agent.
- No Docker, firewall or permission changes.
- No dashboard, server or background monitor.
- No external provider.
- No automatic continuation.
