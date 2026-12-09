# Use-case playbooks

Stage 7 of [product-delivery](../workflows/product-delivery.md). Purpose: the expected behaviour,
written from the approved requirements and UX before implementation, so tests and QA check what was
agreed and not what happened to be built.

## Write only what the scope needs
Scenarios for the agreed requirements: a first-time visitor, a returning user, a form submission and
its validation failure, authentication, navigation, search and filtering, checkout, empty data,
permission restrictions, responsive layout, as the requirements call for. Never derive a use case from
the current implementation alone; every one names the requirements it verifies.

## Format (`use-cases.md` in the work folder)

```
## UC-1: First-time visitor requests a quote
- Requirements: R1, R2
- Role: anonymous visitor
- Preconditions: pricing page published; sales inbox configured
- Start: /pricing, not signed in
- Steps: choose "Team" > "Request a quote"; fill company, size, e-mail; submit
- Expected: confirmation "Thanks, we will reply within one business day"; one message in the sales inbox
- Failure and edge cases: invalid e-mail shows "Enter a valid e-mail" and keeps the input; double submit sends once
- Viewports: desktop 1440x900 (real browser); mobile 390x844 (simulated)
- Evidence: screenshot of the confirmation per viewport; the project's feature test output
- Priority: must
```

Ids are stable (`UC-1`, never renumbered); priority is must, should or could. `D validate use-cases FILE
--delivery DID` checks the fields and that each requirement exists in the approved revision and is in
scope (an assumption is flagged). Record: `D record DID use-cases --file [work]/use-cases.md`.

## Bound to the requirements
- Each use case binds to the requirement ids it names; a new requirements revision that changes them
  makes the use cases stale, and evidence captured for an older use-case version stops counting.
- After implementation has started, the use cases change only with a new approved requirements revision
  or the user's own words (`--user`): the implementation never silently redefines expected behaviour.

## Use
The Concierge writes a task's acceptance criteria from its use cases; the Builder gets them through
`D brief DID --stage implementation --use-case UC-1`. Automated tests that implement a use case name its
id. Functional and visual QA record results per use case (qa-evidence.md).

## Acceptance criteria
- Every in-scope requirement that has observable behaviour is covered by at least one use case.
- Every use case has all ten fields and a failure or edge case.
