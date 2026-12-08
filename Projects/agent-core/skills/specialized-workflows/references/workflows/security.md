---
name: security
title: Security
summary: security review, vulnerability fixes, secret handling, hardening and dependency advisories within an explicit scope
triggers: security, secure, vulnerability, vulnerabilities, cve, xss, csrf, sql injection, injection, ssrf, authentication, auth bypass, secret, secrets, credential, credentials, hardening, owasp, penetration, pentest, security audit, security review, advisory, advisories, encryption, password hashing
stacks: php-laravel, wordpress, django, node, nginx, docker
min_mode: strict
---

# Security

Use only the criteria the user's request needs. This playbook never adds scope.

## Trigger
A security review, a fix for a vulnerability, secret handling, hardening, or dependency advisories.

## Preconditions
- The scope is explicit: the files, endpoints or systems the user named, and that they own or are
  authorised to test them. Without it: ASK_USER.
- Work is on code and local or test systems. Nothing is scanned, probed or exploited on a live or
  third-party system unless the user named it and authorised that exact action.
- Mode `strict`: every changing task is `risky`.

## Tools
Read, Grep, Edit; the project's declared tests; dependency audit commands the project already uses,
offline where possible. No online scanner on private code without the user's say.

## Steps
1. Map the scope: entry points, trust boundaries, where input enters and where secrets are used.
2. Findings: location, what an attacker could do, severity, the fix. Refer to secrets by location,
   never by value.
3. Fix within scope, keeping other controls intact (no disabled checks, no widened permissions).
4. Add a test that would have caught the issue when the project has tests.
5. Credential rotation and production changes are the user's actions: list them, do not perform them.

## Acceptance criteria (template)
- Explicit scope: only [named files/endpoints] were reviewed or changed.
- Sensitive information: no secret values in code, logs, evidence, findings or output; findings
  name locations only.
- [Vulnerability] in [location] is fixed by [mechanism]; [test] demonstrates it.
- No control is weakened: [auth, validation, CSRF, headers] unchanged or stronger.
- No unauthorised production change; rotations and deployments are listed for the user.

## Verification
- Registered checks: the project's tests for [scope]; `git diff --stat`.
- The Judge reads the fix and the test, greps the changed files and the evidence for secret-like
  values, and confirms nothing outside the scope changed.

## Stop conditions
- Scope or authorisation unclear: ASK_USER.
- The request needs live exploitation, a third-party system or production access: refuse the action,
  report what a safe review can cover.
- A finding needs a decision about risk acceptance: the user's.

## Rollback
Code through git; configuration changes reverted; rotated credentials are the user's to restore.
