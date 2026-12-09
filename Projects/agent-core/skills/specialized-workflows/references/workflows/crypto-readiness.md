---
name: crypto-readiness
title: Crypto readiness (optional)
summary: an inventory of what depends on cryptography (certificates, SSH, libraries, identity, signing, backups), its algorithm metadata and a migration plan with verification and rollback; never rotates, replaces or reconfigures anything
triggers: crypto readiness, cryptographic inventory, crypto inventory, post-quantum, post quantum, pqc, quantum-safe, quantum safe, crypto agility, crypto-agility, cbom, algorithm inventory, tls inventory, certificate inventory, ssh key inventory
stacks: nginx, linux-server, docker
min_mode: standard
explicit: true
---

# Crypto readiness (optional)

Only when the user asks for it; never part of ordinary development work. Ideas adapted, in our own
words, from crypto-readiness-kit (MIT, MDGrey33 and contributors; provenance in the plugin's ADR 0015).
Infrastructure details: `../infrastructure/governance.md` and `certificate-readiness.md` there.

## Trigger
The user wants to know what in a project or its registered infrastructure depends on cryptography,
how exposed it is to an algorithm change, and how a migration would be planned.

## Preconditions
- The scope is the user's words: which components and registered targets, and what may be read.
  Nothing outside it: no unauthorized server, no other project, no scan.
- Infrastructure targets are registry records (`I record list`); repository files obey the project's
  read policy.

## Tools
Read, Grep (repository: dependency manifests, lock files, configuration, code that names algorithms);
`I crypto add` / `I crypto report`; the user's own evidence as observations. The DevOps agent may
draft items from repository files. Nothing connects to a server, and no discovery tool is installed.

## Steps
1. Areas, only those in scope: TLS certificates and protocols, SSH authentication, cryptographic
   libraries and their versions, identity and authentication (SSO signing keys, token signing),
   code signing, backup and data-at-rest encryption, key management, provider dependencies.
2. One item per dependency, metadata only: item, category, algorithm, key size, protocol, library
   and version, location (where it lives, never what it is), what it protects, owner, how it can be
   changed (auto, manual, vendor-only, cannot), data lifetime, provider, source (found, told,
   provided). Never a private key, password, token or connection string; a file that holds secrets
   is located by name, never opened. A secret found in plain view is an incident: tell the user at
   once and record only where it is.
3. `I crypto add --stdin` with ```` ```agentcore-crypto ```` blocks; the script classifies families
   (classical public-key, hybrid, post-quantum per NIST FIPS 203/204/205, symmetric and hash, legacy
   or weak) and refuses secret-looking values.
4. Guidance: before any recommendation, check current guidance against authoritative, dated sources
   (standards bodies, national agencies, the vendor's own advisory) and record each as
   `advisory_refs` with its date. A claim about a cryptographic break that no such source confirms is
   reported as unverified, never as a fact or a reason to act.
5. Plan migrations per item: order (key exchange and long-lived data first unless the user's
   situation says otherwise), preconditions, verification, rollback, owners; items that cannot change
   are isolated, monitored or scheduled for replacement. Each change to a server is an operation
   (`certificate-replace`, `config-apply`, `deploy`) with its own review and the user's approval.

## Acceptance criteria (template)
Use only the criteria the user's request needs. This playbook never adds scope.
- Inventory: every in-scope area has items or an explicit "checked, none found" or "could not see".
- No secret values in any item, plan or report (`I crypto report` lists only metadata).
- Every recommendation cites a dated authoritative source, or is marked unverified.
- Migration plan items name verification and rollback; nothing was rotated, replaced or reconfigured.

## Verification
- `I crypto report` (registrable as a Judge check); the Judge greps the report and plan for
  secret-like values and checks that dated sources back each recommendation.

## Stop conditions
- Reading something would need credentials or access the user has not given: list it under "could
  not see" and who could tell.
- A step would rotate a credential, replace a certificate or change an algorithm: that is a planned,
  approved operation, never part of the inventory.

## Rollback
The inventory changes nothing. Each planned migration carries its own rollback, which is a plan, not
a guarantee.
