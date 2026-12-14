# Quality and intent in the Concierge pipeline

How the pipeline keeps the user's actual intent, verifies before the Judge, reviews in two stages and
stops arguing with itself. `T` is the ledger command (task-ledger, "Commands"). Read the section your
role needs, when it needs it (the Concierge prompt and dispatch.md say when). Which controls the ledger
enforces and which stay instructions: `docs/decisions/0013` in the plugin.

## Contents
- User intent
- Requirement revisions
- Intake: what kind of message is this
- Verification profiles (adaptive TDD): in verification.md
- Structured findings
- Two-stage review
- Review Arbitration
- Orchestration review and the audit
- Rejection analytics and learning

## User intent

The user's words are the authority for what a task is for, within the security policies, the
permissions, the gates and higher-priority instructions. The ledger keeps four sources apart:

| Source | Where | Records |
|---|---|---|
| What the user said | `session.json` (U0, the original request) and `intent.jsonl` (`--source user`) | `request`, `clarification`, `correction`, `change`, `decision`, verbatim |
| What the Concierge inferred | `intent.jsonl` (`--source concierge`) | `assumption`, `interpretation` |
| What the Builder discovered | `intent.jsonl` (`--source builder`) | `discovery` (unverified) |
| What the Judge verified | the Judge records | per criterion, bound to the revision |

```
T intent add --source user --kind correction --task T1 --stdin <<'AGENTCORE_USER'
[the user's message, word for word: only the part that bears on the work]
AGENTCORE_USER
```

- `--message-id` and `--source-at` only with an identifier or time Claude Code actually shows; never
  a guess. `new` keeps `CLAUDE_CODE_SESSION_ID` as the source conversation when Claude Code sets it;
  otherwise the record says the reference is not available. No transcript path is stored and no other
  session's history is read.
- `T brief ID` prints the task's revision, criteria, profile, verification budget and the relevant
  statements verbatim, labelled by source. The Builder runs it first; the Observer gets it. The review
  package carries the same statements for the Judge (without earlier verdicts). Each record is cut at
  4000 characters there and at most 20 are shown; no conversation log is ever copied.

## Requirement revisions

A task's criteria are fixed for an attempt. When the user materially changes a requirement:

1. Record their words: `T intent add --source user --kind change --stdin`.
2. For each affected task that is not finished:
   `T revise ID --intent U# --accept "[criterion]" [--accept ...] [--instructions "..."] [--reason "..."]`;
   `--constraints` (repeat) replaces the task's constraints, `--constraints none` removes them. The
   previous revision is kept; an attempt in flight is superseded (it does not count against the
   task's attempts; its invocations still count against the session); late results from it are
   STALE; a payload, review or go of the old revision is void. The command names active agents to
   stop (TaskStop, then `T cancel`) and dependents to check.
3. Done work the change does not affect is reused. Done work it does affect gets a follow-up task:
   `T add-task ID ... --revises DONE_ID --intent U#`, within the session's task cap.

`revise` refuses unchanged criteria and constraints (that is a clarification: link it with `--task`,
nothing restarts), a terminal task, words that are not a recorded user correction, change or decision, the
same record twice, and a fourth revision. Never rewrite criteria to make work pass; a material scope
reduction needs the user's words like any other change.

## Intake: what kind of message is this

| Message | Action |
|---|---|
| status question | `T summary` (and `T audit`), then answer from it; no record |
| simple informational question | answer; no task, no record (fast) |
| clarification that leaves the criteria as they are | `intent add --kind clarification --task ID`; nothing restarts |
| correction of how the work is being done | `intent add --kind correction --task ID`; next brief or retry carries it |
| changed requirement | `intent add --kind change`, then `revise` or a follow-up task |
| continuation of existing work | continue the existing task; never a second task for the same work |
| new work in the session | `intent add --kind request`, then `add-task --intent U#` within the cap |

## Verification profiles (adaptive TDD)

In [verification.md](verification.md) since 1.0.0-rc.4, with the Builder's verification loop and
record: which profile a task gets, the requirements-first test cycle, its budget and the record's format.

## Structured findings

The Judge writes one line per finding:

```
FINDING: F1 | C2 | functional-defect | high | blocking | src/cart.py:42 | discount applies at exactly 100; the user asked for "over 100" | fix: compare with > 100
FINDING: F2 | - | optional-improvement | low | non-blocking | src/cart.py | the helper name could be clearer
```

Fields: local id; the criterion (`C2`), constraint (`K1`), process check (`P-scope`) or `-`; category; severity
(`critical`, `high`, `medium`, `low`); `blocking` or `non-blocking`; source; objective evidence;
`fix:` (required when blocking). Categories: `requirement-violation`, `functional-defect`,
`security-defect`, `critical-evidence-missing`, `process-violation`, `regression`, `scope-expansion`,
`optional-improvement`, `cosmetic-preference`, `report-formatting`, `uncertain`. The last four never
block. A confirmed defect has evidence; a speculative risk is `uncertain`. Every FAIL or BLOCKED
criterion has a blocking finding. The ledger gives each finding a stable id (`F-` and 8 hex digits,
from its category, the criterion's text and the source file), so the same defect is recognised across
attempts and revisions. `BLOCKING:` and `OPTIONAL:` lines from earlier Judges stay valid.

## Two-stage review

Stage 1 is the clean-room review of the package: the user's statements, the revision's criteria, the
implementation, independently collected evidence, the Builder-produced verification record (test
adequacy) and the process. Stage 2 happens in the same invocation, only for a specific concern
(fabricated evidence, unexpected changes, missing verification, a process violation), and only after
every criterion was assessed: the Judge may read the Builder's recorded report (`T record-builder ID`,
which `T finish ... --report` runs) listed under "Stage 2 material" and names each file with `STAGE2: [path] - [the concern]`. The ledger records what was read
and whether it was the material offered. There is no unrestricted access to the Builder's
conversation, and no second Judge invocation for stage 2.

## Review Arbitration

After the second rejection of a task (the ledger prints `ARBITRATION DUE`), set it failed and record
an assessment of every blocking item of the latest verdict (its failing criteria, its blocking
findings by stable id, or B1.. for an unstructured report) against the user's words, the current
revision, the criteria, the evidence, the security policies, the budget and the progress so far:

```
T arbitrate T1 <<'AGENTCORE_ARBITRATION'
ITEM: C2 | valid | U0 asks for "over 100"; check 2 still exits 1
ITEM: F-3c9a1e07 | valid | the same defect as C2
OUTCOME: RETRY | compute the threshold before tax, which no attempt tried
AGENTCORE_ARBITRATION
```

| Outcome | Allowed when | Effect |
|---|---|---|
| RETRY | an item is valid, attempts and two invocations remain, no loop rule applies | one hypothesis retry |
| STOP_AND_REPORT | always | stopped; best partial result reported |
| BLOCKED | essential requirements, evidence or permissions are missing | blocked; continues only with the user's words |
| ASK_USER | a genuine scope decision or approval is the user's | blocked; one question to the user |
| OPTIONAL_FOLLOW_UP | no item is valid | stopped, not done; items listed as optional follow-up |
| REVIEW_AGAIN | no item is valid, no earlier fresh review, a Judge invocation left | one fresh, blind Judge on the current evidence |

An arbitration never changes a verdict and never marks work done: only an APPROVED verdict does. An
invalid finding is recorded with its reason; requirements are never dropped to make a task pass, and a
material scope reduction needs the user's words. One arbitration per rejection; an exhausted budget is
reported, never extended on the Concierge's own initiative.

## Orchestration review and the audit

`T audit` checks the facts without a model: duplicate tasks, user changes applied to no task, agents
still active on a superseded revision or a finished task, an arbitration that is due, an open
orchestration correction, a test-first claim the record does not support, a used-up budget. Run it
before answering a status question about non-trivial work, after a revision, and before the report.

The Observer's ORCHESTRATION review (`T invoke ID --role observer --review orchestration`; recorded
with `T record-observer ID --mode orchestration`) checks the Concierge itself: classification, reuse
of existing tasks, the user's intent kept, the right project and component, ledger state over memory,
exclusions, mode, gates, duplicated work, budgets, accurate progress reports and disputed findings. It
ends with `OBSERVER: CONSISTENT` or `OBSERVER: CORRECT - [what to correct]`. Its brief carries
`T brief ID`, `T summary`, `T audit`'s output and the Concierge's question. It runs only on demand
(when: the Concierge's instructions; never in fast mode, which has no Observer budget), uses an
Observer invocation like any other and changes no verdict, gate or budget.

## Rejection analytics and learning

`python3 -I -B "${CLAUDE_PLUGIN_ROOT}/lib/agentcore_quality.py" analytics [--days N] [--json]`
summarises this project's recent Concierge sessions (default 10 days, 50 sessions): rejection
categories, repeated failing criteria, evidence gaps, repeated defects, process violations,
unnecessary review cycles, attempts per completed task, first-pass approval rate, anti-loop stops and
duration against the advisory target. Measured, agent-reported and unavailable values are kept apart.
Run it when the user asks or in a `managing-skills` review, never after every task. `--record` keeps
at most three unverified learning candidates (deduplicated). Findings feed learning to prevent
recurring defects; they never lower the Judge's criteria or teach the Builder to avoid verification.

Learning candidate kinds (at most three per session; operating rules, "Learning"): a user's
correction (`correction`), a workflow that worked (`workflow`), a repeated error and its fix (`bug`),
a decision (`decision`), a missing or outdated instruction (`missing-instruction`, `outdated-skill`),
a repeated configuration problem (`config`), a Builder's `REUSABLE:` line (`solution`), a
misunderstood requirement (`misunderstanding`), a verification approach that worked (`verification`),
a recurring Judge finding (`review-finding`), an orchestration decision that proved wrong
(`orchestration`); in a product delivery, a sourced research finding (`research`, recorded with
`agentcore_delivery.py research add`), a validated UX/UI pattern, component, journey or accessibility
fix (`design`), an approved brand-system convention (`brand`, project only), and a repeated QA failure
or a useful compatibility check (`bug`, `verification`).
