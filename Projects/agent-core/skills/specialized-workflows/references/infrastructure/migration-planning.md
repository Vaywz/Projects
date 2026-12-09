---
name: migration-planning
title: Database migration planning
summary: a migration of existing data planned with a backup, verification and recovery
capabilities: backup-status, deployment-version
changes: migrate, restore
environments: development, testing, staging, production
approval: the user's approval of each migration's review; destructive operations are one risk level higher
---

# Database migration planning

Governance: `governance.md` beside this file. Use only what the request needs.

- **Trigger**: A schema or data migration is to run on a registered database.
- **Preconditions**: The migration is named and reviewed in the repository (database playbook). A verified backup newer than the plan (backup-status observation).
- **Authorized tools**: the typed operations above through `I` (the Concierge); the DevOps agent reads and plans only. No shell, SSH, database or cloud console from any agent.
- **Environments**: development, testing, staging, production. Unknown is treated as production.
- **Approvals**: the user's approval of each migration's review; destructive operations are one risk level higher.

## Steps

1. Plan: current schema version, desired version, lock and duration estimate, sequence, verification queries, recovery.
2. Dry run against a non-production copy where one exists (its result is an observation).
3. Review, approval, handover; report and observe.

## Verification

- The schema version and row counts the plan named, observed after the run.

## Rollback

Down migration where it preserves data; otherwise restore from the verified backup (a separate, approved `restore`). Not guaranteed: say what is lost.

## Stop conditions

- No verified backup.
- The migration cannot be reversed and the user has not accepted that in words.
- Any stop condition of `governance.md` (identity, permission, approval, state, budget, scope).

## Audit

Every operation goes through `I propose`; the journal keeps proposed, simulated, handed-over and claimed outcomes apart. No secret values, whole configuration files or full logs in plans, reports or the journal.
