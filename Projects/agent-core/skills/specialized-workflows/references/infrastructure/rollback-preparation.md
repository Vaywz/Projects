---
name: rollback-preparation
title: Rollback preparation
summary: a tested-as-far-as-possible way back prepared before a change
capabilities: deployment-version, backup-status, config-metadata
changes: rollback, restore
environments: development, testing, staging, production
approval: the rollback is an operation of its own and needs its own approval when it is used
---

# Rollback preparation

Governance: `governance.md` beside this file. Use only what the request needs.

- **Trigger**: Every consequential change; or the user asks how to return to a previous state.
- **Preconditions**: The previous version, configuration hash or backup is identified and observed.
- **Authorized tools**: the typed operations above through `I` (the Concierge); the DevOps agent reads and plans only. No shell, SSH, database or cloud console from any agent.
- **Environments**: development, testing, staging, production. Unknown is treated as production.
- **Approvals**: the rollback is an operation of its own and needs its own approval when it is used.

## Steps

1. Write the rollback as its own `agentcore-op` (proposed, not approved).
2. Name what a rollback cannot restore (data written since, external effects).

## Verification

- The previous version or backup exists in a current observation.

## Rollback

This playbook is the rollback; a written plan is not a guarantee.

## Stop conditions

- Nothing to return to: the change stops before review.
- Any stop condition of `governance.md` (identity, permission, approval, state, budget, scope).

## Audit

Every operation goes through `I propose`; the journal keeps proposed, simulated, handed-over and claimed outcomes apart. No secret values, whole configuration files or full logs in plans, reports or the journal.
