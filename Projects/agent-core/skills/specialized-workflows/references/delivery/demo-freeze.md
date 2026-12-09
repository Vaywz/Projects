# Demo code freeze (optional)

Stage 12 of [product-delivery](../workflows/product-delivery.md), only when the user asks for it.
Purpose: keep the tested demo version stable, and notice when the code no longer matches the evidence.

## Freeze
```
D freeze DID --scope "client demo on 12 Jan: pricing, quote request" --user '[the user's words]' [--build "CI #482"] [--defect "UC-4 slow on mobile"]
```
`D freeze` is refused until the delivery's verification stages are complete. It records the project
and worktree, the branch and commit (where there is git), the sha256 of every tracked and untracked
(not ignored) file, the approved requirements revision, the current evidence, known defects (failed
evidence plus `--defect`), the scope and the time. File contents are hashed, never copied; excluded and Read-denied files are not read or hashed.

## What it is, and what it is not
A freeze is a record in the AgentCore runtime. It does not commit, lock a branch, change GitHub
settings or stop a deployment; Git and the deployment infrastructure stay as they are. Say so whenever
you report a freeze.

## Check
`D freeze-check DID`: `FROZEN SNAPSHOT MATCHES` (exit 0), or `MISMATCH` (exit 1) with what differs:
another worktree, the branch, the commit, changed files (named), a newer requirements revision, or
changed evidence. A mismatch means earlier verification no longer describes this version: never report
it as valid for the changed build. `D status`, `D readiness` and the Judge's review package show the
same check; `T audit` reports a mismatch for the delivery's open tasks.

During a freeze, a change inside the frozen scope is the user's decision: ask before starting one.

## Unfreeze
`D unfreeze DID --user '[the user's words]' --reason R`: the freeze ends, its record stays in the
delivery's history. A new freeze is a new record after new verification.
