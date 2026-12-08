# 0003: The Judge reviews in a clean room, and its verdict is bound

Date: 8 December 2026. Status: accepted (0.2.0).

**Context.** In 0.1.x the Judge received the Executor's CHANGED and VERIFY lists and the whole task
record, including earlier failures. A reviewer that reads the author's account first tends to confirm
it, and one that reads the previous verdict tends to repeat it.

**Decision.**

- The ledger writes a **review package** (`T evidence ID`) after the Builder finished: the user's
  request verbatim, the instructions, the fixed acceptance criteria `C1..Cn` and their hash, the go,
  this attempt's Observer verdicts, the files the ledger saw change since dispatch, git facts and the
  registered checks' output with exit codes. Secret-like values in check output are redacted. It leaves
  out the Builder's summary, self-assessment and claims, and earlier verdicts.
- The Judge gets a **fresh brief** with only the package path and hash, gates.md and the session
  folder, reads the files itself, does not read the ledger or earlier verdicts, never runs anything,
  never adds criteria, and separates BLOCKING defects from OPTIONAL improvements.
- **Acceptance criteria are immutable**: hashed when a task is added; `validate` reports a change.
- The verdict carries `BINDING: task attempt criteria evidence` and one line per criterion.
  `record-judge` refuses a stale binding, a duplicate verdict, a missing or invented criterion, an
  APPROVED with a failure and a REJECTED without one. `done` needs the recorded APPROVED for the current
  attempt, criteria and evidence; evidence written after the verdict makes it stale.
- Missing evidence is NOT CHECKED, or BLOCKED when critical; the Judge may ask for a read-only check
  (`REQUEST:`), which the Concierge registers and runs.

**Consequences.** The Builder's own words never reach the Judge; its useful hints reach the Concierge,
which turns them into registered checks. In fast mode only, a task that changed no project file, has no
gate and is not risky needs no Judge (the ledger checks this itself); "no change" is measured on the
project's files, so work with effects elsewhere must be marked risky, as gates.md already requires. The Judge's `maxTurns` of 8 is tight for large changes;
it is told to write a partial verdict rather than run out, and a turn-limited Judge is not re-run on the
same evidence.
