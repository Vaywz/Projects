---
name: incident-documentation
title: Incident documentation
summary: what happened, when, to which target, from evidence; no live changes
capabilities: service-status, log-excerpt, health-check
changes: 
environments: local, development, testing, staging, production, unknown
approval: none to document; any remedial change is a separate planned operation
---

# Incident documentation

Governance: `governance.md` beside this file. Use only what the request needs.

- **Trigger**: An outage, security event or failed operation is to be written up.
- **Preconditions**: Evidence comes as observations and the journal; secrets in it are redacted before storage.
- **Authorized tools**: the typed operations above through `I` (the Concierge); the DevOps agent reads and plans only. No shell, SSH, database or cloud console from any agent.
- **Environments**: local, development, testing, staging, production, unknown. Unknown is treated as production.
- **Approvals**: none to document; any remedial change is a separate planned operation.

## Steps

1. Timeline from journal entries and observations, each with its source.
2. Impact, cause as known (labelled confirmed or suspected), follow-up operations proposed, not run.
3. A secret seen in plain view is reported to the user at once as an incident; its value is never repeated.

## Verification

- Every timeline entry cites a journal sequence number or observation id.

## Rollback

Nothing changes.

## Stop conditions

- Evidence would require access the user has not given.
- Any stop condition of `governance.md` (identity, permission, approval, state, budget, scope).

## Audit

Every operation goes through `I propose`; the journal keeps proposed, simulated, handed-over and claimed outcomes apart. No secret values, whole configuration files or full logs in plans, reports or the journal.
