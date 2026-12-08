# 0002: Execution modes, with budgets enforced by the ledger

Date: 8 December 2026. Status: accepted (0.2.0).

**Context.** 0.1.x ran every goal through the same pipeline: three attempts per task, no limit on
agent calls, an Observer whenever a step was risky. Small requests cost as much as large ones, and
nothing bounded the total work of a session.

**Decision.**

- Three modes, chosen by the Concierge and overridable by the user: **fast** (one task, one attempt,
  no Observer), **standard** (up to three tasks, two attempts, Observer for risky tasks), **strict**
  (up to five tasks, three attempts, plan and Observer for every changing task). No mode skips a
  gate, an approval or the Judge for a change.
- Budgets live in `budget.json` beside the ledger (mode, limits); **usage is counted from the ledger
  itself**, so new task ids, splits, renames or replacement agents cannot reset it. Every agent call is
  registered with `invoke` before and `finish` after; the ledger refuses calls beyond the total, per
  role and concurrency limits.
- After the first dispatch the mode only becomes stricter and limits are fixed. Defaults can be set in
  the user's runtime `config.json`, or per session before the first dispatch.
- We say what is enforced: hard limits (tasks, attempts, invocations, concurrency) are refused by the
  ledger; agent turn limits are Claude Code's `maxTurns`; tokens and tool uses are observed only as
  the Concierge copies them from agent usage reports; target durations are advisory, because the
  ledger cannot stop a running agent.
- Models per role: Sonnet at medium effort for Concierge, Builder and Judge; Haiku at low effort for
  the Observer; a stronger model per call only for genuinely complex work, never Opus for routine
  orchestration.

**Consequences.** A session ends, by design, with a partial result when its budget is used; the
Concierge reports it instead of asking for more. A Concierge that does not call `invoke` can still
start agents (an instruction, not a control): the ledger then refuses its verdicts, because
`record-judge` and `record-observer` require a counted, finished invocation, and `done` requires a
recorded verdict.
