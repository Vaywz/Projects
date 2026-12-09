---
name: deployment-preparation
title: Deployment preparation
summary: a deploy or rollback planned, reviewed and approved, then handed over
capabilities: deployment-version, health-check, service-status, backup-status
changes: deploy, rollback, restart
environments: development, testing, staging, production
approval: the user's approval of the exact review of each deploy; staging approval never covers production
---

# Deployment preparation

Governance: `governance.md` beside this file. Use only what the request needs.

- **Trigger**: A release is to go to a registered environment.
- **Preconditions**: The version is built and identified (tag or commit); the record lists the component and `deploy` in capabilities. A current observation of the deployed version (production and staging: from the user or their tooling, not a fixture). A backup or previous version to return to is named.
- **Authorized tools**: the typed operations above through `I` (the Concierge); the DevOps agent reads and plans only. No shell, SSH, database or cloud console from any agent.
- **Environments**: development, testing, staging, production. Unknown is treated as production.
- **Approvals**: the user's approval of the exact review of each deploy; staging approval never covers production.

## Steps

1. DevOps writes the plan: current and desired version, preconditions, sequence, expected effects, verification, rollback, stop conditions, as one `agentcore-op` block.
2. `I check`, Observer SAFETY, `I review`, the user's go, `I handover`.
3. After the user's process ran it: `I report` and a new observation; `I drift` against the baseline.

## Verification

- The new observation shows the desired version and the health checks the plan named.

## Rollback

The previous version, named in the plan, through a separate `rollback` operation with its own approval.

## Stop conditions

- The deployed version differs from the plan's current state.
- No previous version or backup exists for production.
- Any stop condition of `governance.md` (identity, permission, approval, state, budget, scope).

## Audit

Every operation goes through `I propose`; the journal keeps proposed, simulated, handed-over and claimed outcomes apart. No secret values, whole configuration files or full logs in plans, reports or the journal.
