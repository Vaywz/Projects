---
name: certificate-readiness
title: Certificate readiness
summary: certificate metadata, expiry and replacement planning; never automatic replacement
capabilities: certificate-metadata
changes: certificate-replace
environments: local, development, testing, staging, production
approval: the user's approval of each replacement's review; keys and certificates are never handled by AgentCore
---

# Certificate readiness

Governance: `governance.md` beside this file. Use only what the request needs.

- **Trigger**: Expiry, a CA or browser change, a key-algorithm change, or the crypto-readiness workflow.
- **Preconditions**: The record lists the certificate; metadata comes from the user or their tooling (subject, issuer, validity, fingerprint, key algorithm), never a private key.
- **Authorized tools**: the typed operations above through `I` (the Concierge); the DevOps agent reads and plans only. No shell, SSH, database or cloud console from any agent.
- **Environments**: local, development, testing, staging, production. Unknown is treated as production.
- **Approvals**: the user's approval of each replacement's review; keys and certificates are never handled by AgentCore.

## Steps

1. Record metadata as observations and crypto inventory items.
2. Plan replacement order (pins and dependants first), verification and rollback; check current CA and browser guidance against dated sources.

## Verification

- The new observation shows the new fingerprint and validity on every endpoint the plan named.

## Rollback

Before the old certificate is revoked, it can be reinstalled; after, only forward.

## Stop conditions

- A plan would need a private key or password in the conversation.
- Any stop condition of `governance.md` (identity, permission, approval, state, budget, scope).

## Audit

Every operation goes through `I propose`; the journal keeps proposed, simulated, handed-over and claimed outcomes apart. No secret values, whole configuration files or full logs in plans, reports or the journal.
