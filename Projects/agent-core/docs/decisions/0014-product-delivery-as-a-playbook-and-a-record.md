# 0014: Product delivery as one playbook and one deterministic record

Date: 9 December 2026. Status: accepted (0.7.0). Builds on [0007](0007-specialized-workflows-as-playbooks.md),
[0008](0008-penpot-tool-access-and-role-separation.md), [0009](0009-knowledge-evolution-engine.md),
[0012](0012-user-intent-and-requirement-revisions.md) and [0013](0013-adaptive-verification-and-review-arbitration.md).

**Context.** Client work runs from requirements, often in meeting transcripts, through research, UX,
UI, use cases, implementation, functional and visual QA to delivery evidence and a demo. Without a
record, stages are redone, inferred requirements read like agreed ones, tests are written from the
implementation instead of the agreement, screenshots outlive the build they show, and a demo build
changes after it was verified. The four-agent pipeline, the ledger's budgets and the Judge already
exist; a permanent agent per stage, or the whole lifecycle for every feature, would cost tokens and
interruptions for no gain.

**Decision.**
- **One playbook, not an agent or a skill.** `product-delivery` is the thirteenth playbook of
  `specialized-workflows`, routed by `W suggest` like the others. Seven stage references
  (`references/delivery/`) are read one at a time, only for the stage at hand. Extending the router was
  preferred over a new skill: one routing path, one place for domain playbooks. The agents change by a few
  lines (Concierge 7 added, Executor 1 changed, Judge 3 added; the Observer none).
- **Three profiles, smallest first.** QUICK CHANGE, FEATURE DELIVERY, FULL PRODUCT, suggested
  deterministically from the request (`D profile`), the user's choice winning. They complement fast,
  standard and strict; fast mode loads no delivery context (the ledger refuses `--delivery` there). A
  quick change usually needs no record at all.
- **A deterministic record** (`lib/agentcore_delivery.py`, per project and worktree in the runtime):
  twelve stages with dependencies (skipped ones pass through), each recorded version copied and hashed,
  bound to the approved requirements it covers and to the versions it builds on. Draft, approved and
  superseded versions stay apart; an approval binds to the exact version's sha256. A newly approved
  requirements revision invalidates only stages covering a changed requirement, and what builds on
  them; identical output is UNCHANGED; replacing complete, current output needs a reason.
- **Requirements carry provenance**: stated (with a source), approved (with the user's approval),
  assumption, open, recommendation, out-of-scope. Quotes are short and transcripts are never kept.
  Source text that reads like an instruction to an agent is flagged and treated as data.
- **Use cases bind to requirement ids** and, once implementation started, change only with a new
  approved requirements revision or the user's words.
- **Evidence is a file with a hash**, a result per use case, the environment and device kind
  (real device, real browser, simulated), and a state the script computes: current, changed, missing,
  outdated (the project changed after capture), superseded (its use case changed) or illustrative.
  Only current, non-illustrative evidence supports a result; a passed result needs a use case or
  requirement. The compatibility matrix is small by default (8 cells; more with the user's words, 24
  at most).
- **The Judge assesses delivery evidence when needed** through the existing review package (a "Product
  delivery" section for tasks with `--delivery`); no delivery reviewer is added.
- **A demo freeze is a record**, not a lock: branch, commit, file hashes, requirements revision and
  evidence, checked by `D freeze-check`; it never commits, locks a branch, changes remote settings or
  stops a deployment.
- **Knowledge**: research findings are learning candidates of kind `research` with a source and review
  date (90 days by default), indexed by the existing knowledge engine; `design` and `brand` candidates
  follow the existing managing-skills review. Brand and client material never leaves its project.
- **Penpot stays optional and unchanged in power**: same tools, same gates; the delivery additionally
  refuses a reversal of the Penpot direction without the user's words. Capabilities were checked
  against the official Penpot MCP documentation.

**Consequences.** A delivery's state survives sessions and is reused instead of regenerated; a changed
requirement, build or use case visibly invalidates exactly what it affects; "tested" always means
"tested on this version". What stays instruction-level: the quality of extraction, research, UX and
UI, the choice of matrix and stages, and when to ask the user.

## What is enforced and what is instruction (0014)

| Control | Kind |
|---|---|
| Stage order: a stage is recorded only when its dependencies are complete (requirements: an approved revision) | script |
| Requirement labels: stated needs a source, approved needs the user's approval, quotes under 300 characters, no transcript-sized files | script |
| Approvals bind to the exact version (sha prefix); a stale version cannot be approved; routine stages need none | script |
| Only stages covering a changed requirement, and their dependents, become stale; identical output records nothing | script |
| Use cases: all fields, requirement ids in scope, no change after implementation without a new revision or the user's words | script |
| Evidence: hash, state, a use case for passed and failed, illustrative never passed, matrix size | script |
| Freeze snapshot and mismatch detection; freeze and unfreeze need the user's words | script (a record, not technical enforcement) |
| No delivery context in fast mode; a delivery task binds to the approved revision; audit reports a newer revision or a mismatched freeze | ledger |
| Profile choice, stage selection, extraction quality, research scope, when to ask | instruction |
| Evidence content is what it claims (a real capture of the stated environment) | instruction; the Judge reads the files |
