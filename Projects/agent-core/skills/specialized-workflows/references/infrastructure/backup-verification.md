---
name: backup-verification
title: Backup verification
summary: whether listed backups exist, are recent and restorable, from provided evidence
capabilities: backup-status
changes: restore
environments: local, development, testing, staging, production
approval: none to review provided evidence; a restore needs the user's approval of its review
---

# Backup verification

Governance: `governance.md` beside this file. Use only what the request needs.

- **Trigger**: Before a risky change, or when the user asks whether backups work.
- **Preconditions**: The record lists its backups.
- **Authorized tools**: the typed operations above through `I` (the Concierge); the DevOps agent reads and plans only. No shell, SSH, database or cloud console from any agent.
- **Environments**: local, development, testing, staging, production. Unknown is treated as production.
- **Approvals**: none to review provided evidence; a restore needs the user's approval of its review.

## Steps

1. Collect backup status as observations (from the user or their tooling).
2. A restore test happens only in a non-production target, as an approved `restore`.

## Verification

- Last success time within the policy the user states; a restore test result, when one was run.

## Rollback

A restore test target is disposable; production restores are recovery operations of their own.

## Stop conditions

- No evidence: report the backup as unverified, never as working.
- Any stop condition of `governance.md` (identity, permission, approval, state, budget, scope).

## Audit

Every operation goes through `I propose`; the journal keeps proposed, simulated, handed-over and claimed outcomes apart. No secret values, whole configuration files or full logs in plans, reports or the journal.
