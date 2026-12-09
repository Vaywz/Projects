# 0012: The user's words as the authority, and requirement revisions

Date: 9 December 2026. Status: accepted (0.6.0). Builds on [0002](0002-execution-modes-and-ledger-budgets.md),
[0003](0003-clean-room-judge.md) and [0004](0004-deterministic-loop-prevention.md).

**Context.** Until 0.5.0 the only verbatim record of intent was the first request. Everything later
(clarifications, corrections, changed requirements) lived in the Concierge's memory and reached the
Builder and the Judge as the Concierge's rewording. Criteria were immutable, so a changed requirement
meant a new task, which spent the task cap and left the old attempt running. The Judge could not tell
what the user said from what the Concierge assumed.

**Decision.**
- **Four sources, kept apart.** `session.json` keeps the original request (U0). `intent.jsonl` keeps
  later user statements verbatim (`clarification`, `correction`, `change`, `decision`, `request`), the
  Concierge's `assumption` and `interpretation`, and the Builder's `discovery`. Judge verdicts are
  their own records. `T brief ID` and the review package print the user's statements first, labelled,
  bounded (20 records, 4000 characters each), never the conversation.
- **No invented provenance.** Message ids and source times are stored only when given; the session
  keeps `CLAUDE_CODE_SESSION_ID` when Claude Code sets it. No transcript path, no other session's
  history.
- **Revisions instead of new tasks.** `revise` records a new revision of a task's criteria (and
  optionally instructions) only from a recorded user correction, change or decision; the previous
  revision is kept. An attempt in flight is superseded: its late results are STALE (invocations carry
  their revision), its go is void, it does not count against the task's attempts, and its invocations
  still count against the session. Done work is never reopened: a follow-up task names it
  (`--revises`) and the user's words, within the task cap. At most three revisions per task.
- **Bound attempts.** Each dispatch records the revision, criteria hash, verification profile and the
  last intent record known then; the Judge's `BINDING` may name the revision and must match it.
- **Clarifications restart nothing.** Unchanged criteria are refused by `revise`; the record is linked
  to the task instead.
- **Duplicates are refused.** A task with the same title and the same criteria or instructions as an
  existing one is not added.

**Consequences.** The user's actual words reach every role; a requirement change costs one revision,
not a task and not a reset budget; stale work cannot slip into a verdict. The Concierge still decides
what a message is; `T audit` and the Observer's orchestration review check that decision.
