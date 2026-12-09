# 0013: Adaptive verification, structured findings and Review Arbitration

Date: 9 December 2026. Status: accepted (0.6.0). Builds on [0003](0003-clean-room-judge.md),
[0004](0004-deterministic-loop-prevention.md) and [0012](0012-user-intent-and-requirement-revisions.md).

**Context.** Routine failures reached the Judge because the Builder did not verify its own work, which
cost a Judge invocation and an attempt per failure. Judge findings were free text, so a possible
improvement could read like a defect and nothing could recognise the same defect twice. After two
rejections the only choices were another attempt or a stop, with no record of whether the rejection
was right, which invites both perfectionism loops and quiet overrides.

**Decision.**
- **Verification profiles** `none`, `targeted`, `tdd`, `strict`, chosen per task by scope and risk.
  `tdd` and `strict` need a mode above fast, a stated authority for running tests and a registered
  check the Concierge re-runs independently; no test dependency is ever installed. TDD is
  requirements-first and never forces a failing test: it needs one meaningful RED (a behaviour test
  failing for the reason the task exists), not a failure of every test, and regression tests may
  pass before the change. Documentation, disposable helpers and trivial non-functional changes never
  need it.
- **The Builder's loop stays inside its invocation**: at most 0, 2 or 3 corrective cycles (fast,
  standard, strict; `max_verify_cycles`, at most 3), an instruction checked afterwards from the record
  rather than a live interruption (only `maxTurns` stops a running agent), ending early on a repeated
  failure, no progress, a refusal, missing information, scope or an approval. It adds no attempt or
  invocation. Its record (`verification-[attempt].md`) is checked by the ledger for order and
  completeness and shown to the Judge as Builder-produced evidence, apart from independent checks. A
  test-first sequence is reported only when the record shows it complete.
- **Structured findings**: id, criterion or process check, one of eleven categories, severity,
  blocking or not, source, evidence and a required fix. Four categories never block. Every failing
  criterion has a blocking finding. The ledger gives each a stable id from its category, the
  criterion's text and the source file. Free-text reports from earlier Judges stay valid.
- **Two-stage review in one invocation.** Stage 1 is the unchanged clean room. Stage 2, for a specific
  concern only, may read the Builder's recorded report; each file read is named on a `STAGE2:` line
  and recorded.
- **Review Arbitration after the second rejection**, recorded by the Concierge and checked by the
  ledger: every blocking item assessed valid, invalid or optional; RETRY only with a valid item and
  attempts and budget left and no loop rule; one fresh blind review at most (REVIEW_AGAIN) when no
  item is valid; otherwise STOP_AND_REPORT, BLOCKED, ASK_USER or OPTIONAL_FOLLOW_UP (stopped, not
  done). An arbitration never approves.
- **Deterministic first.** `T audit` checks orchestration facts; the Observer's ORCHESTRATION review is
  on demand only, within the Observer budget (none in fast mode). Rejection analytics and instruction
  distillation are scripts over the project's own ledgers and instruction files, run on request.

**Consequences.** Fewer Judge invocations spent on routine failures, findings that can be counted and
compared, and a bounded, recorded end to a review dispute. What stays instruction-level: the
Builder's cycles inside a run (checked afterwards, not interrupted), the order of the Judge's two
stages, and the Concierge's classification and assessments.

## What is enforced and what is instruction (0012 and 0013)

| Control | Kind |
|---|---|
| Criteria change only through `revise`, citing a recorded user change; old revisions kept; attempts never reset; at most 3 revisions per task | ledger |
| Results of a superseded revision or attempt are STALE; a go given before a revision is void | ledger |
| Every dispatch is bound to a revision, criteria hash and the user statements known then | ledger |
| `tdd` and `strict` profiles need a mode above fast, a stated authority for tests and a registered check | ledger |
| The verification record's order and completeness, and its cycles against the budget | ledger, afterwards (it checks what is written, not whether a run happened) |
| Judge findings: categories, severities, never-blocking categories, a fix for every blocking finding, a finding for every failing criterion | ledger (`record-judge`) |
| No retry after the second rejection without an arbitration; RETRY only with a valid item, attempts and budget; one fresh review at most; no approval by arbitration | ledger |
| Duplicate tasks (same title and the same criteria or instructions) | ledger |
| The Builder's internal cycle limit | instruction, checked afterwards: nothing interrupts a running Builder at the limit; `maxTurns` is the only live stop, and the ledger flags a record over the limit when `T evidence` reads it |
| Classifying messages, choosing a profile, assessing findings, deciding when the Observer reviews the orchestration | instruction (the Concierge's judgment, checked by `T audit` and the Observer) |
| The Judge reads stage 2 material only after its own assessment | instruction (`STAGE2:` lines record what it read) |

