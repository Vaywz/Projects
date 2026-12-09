---
name: service-configuration-review
title: Service configuration review
summary: configuration files under version control reviewed against the record and the stack notes
capabilities: config-metadata
changes: config-apply, restart
environments: local, development, testing, staging, production
approval: none to review files; `config-apply` needs the user's approval of its review
---

# Service configuration review

Governance: `governance.md` beside this file. Use only what the request needs.

- **Trigger**: A web server, service unit, container or CI configuration is to be reviewed or changed.
- **Preconditions**: The files are in the repository and allowed by the read policy; their record lists them in `config_refs`.
- **Authorized tools**: the typed operations above through `I` (the Concierge); the DevOps agent reads and plans only. No shell, SSH, database or cloud console from any agent.
- **Environments**: local, development, testing, staging, production. Unknown is treated as production.
- **Approvals**: none to review files; `config-apply` needs the user's approval of its review.

## Steps

1. DevOps reads the files and the stack note, lists findings with file and line.
2. A change is a Builder task on the repository file; applying it to a server is a separate `config-apply` operation with the file's sha256.
3. `I run` of `config-metadata` (local) records the file's hash for drift.

## Verification

- The tool's own local validation where the project has it (registered by the Concierge); the applied file's sha256 equals the approved one.

## Rollback

The previous file from git, applied through its own operation.

## Stop conditions

- A file is excluded or Read-denied: it is not read.
- Any stop condition of `governance.md` (identity, permission, approval, state, budget, scope).

## Audit

Every operation goes through `I propose`; the journal keeps proposed, simulated, handed-over and claimed outcomes apart. No secret values, whole configuration files or full logs in plans, reports or the journal.
