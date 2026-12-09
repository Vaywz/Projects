---
name: configuration-drift
title: Infrastructure configuration drift
summary: approved metadata compared with a newer observation; nothing corrected automatically
capabilities: deployment-version, config-metadata, certificate-metadata, service-status
changes: 
environments: local, development, testing, staging, production, unknown
approval: the baseline needs the user's words; correcting drift is a separate planned operation
---

# Infrastructure configuration drift

Governance: `governance.md` beside this file. Use only what the request needs.

- **Trigger**: The user asks whether a target still matches what was approved, or before a change.
- **Preconditions**: An approved baseline (`I baseline`) and a newer observation.
- **Authorized tools**: the typed operations above through `I` (the Concierge); the DevOps agent reads and plans only. No shell, SSH, database or cloud console from any agent.
- **Environments**: local, development, testing, staging, production, unknown. Unknown is treated as production.
- **Approvals**: the baseline needs the user's words; correcting drift is a separate planned operation.

## Steps

1. `I drift REC`; explain DRIFT, POSSIBLE DRIFT (stale or synthetic), MISSING and NEW separately.
2. Suggest an operation for confirmed drift only if the user wants one.

## Verification

- The drift report's observation id, source and time.

## Rollback

Nothing changes.

## Stop conditions

- No baseline or no newer observation: report that, not drift.
- Any stop condition of `governance.md` (identity, permission, approval, state, budget, scope).

## Audit

Every operation goes through `I propose`; the journal keeps proposed, simulated, handed-over and claimed outcomes apart. No secret values, whole configuration files or full logs in plans, reports or the journal.
