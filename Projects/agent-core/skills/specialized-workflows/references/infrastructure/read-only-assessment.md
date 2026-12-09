---
name: read-only-assessment
title: Read-only server assessment
summary: what a registered target runs, in which environment, and in what state, without changing it
capabilities: service-status, deployment-version, health-check, disk-usage, resource-usage, log-excerpt, certificate-metadata, backup-status, config-metadata
changes: 
environments: local, development, testing, staging, production, unknown
approval: none for local dry runs; any remote read needs the user's approval of its review (and there is no remote executor: it is handed over)
---

# Read-only server assessment

Governance: `governance.md` beside this file. Use only what the request needs.

- **Trigger**: The user asks what a server or service runs, whether it is healthy, or to identify an unknown environment.
- **Preconditions**: The target is a registry record (or a record draft from repository files). For an unknown environment: the aim is to identify it; nothing else happens until it is classified.
- **Authorized tools**: the typed operations above through `I` (the Concierge); the DevOps agent reads and plans only. No shell, SSH, database or cloud console from any agent.
- **Environments**: local, development, testing, staging, production, unknown. Unknown is treated as production.
- **Approvals**: none for local dry runs; any remote read needs the user's approval of its review (and there is no remote executor: it is handed over).

## Steps

1. DevOps reads the repository files the record's `config_refs` name and drafts or corrects the record.
2. Propose one read-only operation per fact needed; simulate it.
3. Facts the user gathers themselves come back as `I observe REC --source user`.
4. Report what is known, from which source and when, and what is not.

## Verification

- Every fact names its observation id and source; fixtures are labelled synthetic.

## Rollback

Nothing changes, so nothing is rolled back.

## Stop conditions

- The target's identity or environment cannot be established: stop, keep it unknown.
- Any stop condition of `governance.md` (identity, permission, approval, state, budget, scope).

## Audit

Every operation goes through `I propose`; the journal keeps proposed, simulated, handed-over and claimed outcomes apart. No secret values, whole configuration files or full logs in plans, reports or the journal.
