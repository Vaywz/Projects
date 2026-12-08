---
name: architecture
title: Architecture
summary: structure, module boundaries, interfaces, technology choices and decision records
triggers: architecture, architectural, restructure, refactor the structure, module boundary, module boundaries, layering, decouple, decoupling, dependency graph, monolith, microservice, microservices, service boundary, technology choice, decision record, adr, scalability
stacks:
min_mode: strict
---

# Architecture

Use only the criteria the user's request needs. This playbook never adds scope.

## Trigger
A decision or change about structure: boundaries, interfaces, layering, a technology choice.

## Preconditions
- The problem is stated as a need (what hurts, what must become possible), not only as a solution.
- The project's existing decisions are read first: its decision records, README architecture notes,
  CLAUDE.md and `.claude/rules/`.

## Tools
Read, Grep, Glob on the modules the request touches; Edit only for an approved plan; the project's
tests.

## Steps
1. Map only the modules the request touches: their entry points, public interfaces and callers
   (Grep for the interface names), not the whole repository.
2. When a choice is open, give two or three options with their trade-offs (cost, risk, reversibility)
   and recommend one. A decision only the user can make is ASK_USER.
3. Plan the change in steps that keep the system working after each one; each behaviour-changing step
   is its own task.
4. Record a lasting decision where the project keeps decisions, when the project keeps them.

## Acceptance criteria (template)
- The change follows [existing boundaries/conventions] in [modules].
- Public interfaces change only as [the request] names; every caller of [interface] is updated.
- No new dependency, service or layer unless requested, and then its reason is recorded.
- Behaviour is unchanged for a refactor: [tests] pass.
- The decision, its options and consequences are recorded in [location] (when requested).

## Verification
- Registered checks: the project's tests; `git diff --stat` (only the named modules).
- The Judge reads the changed interfaces and greps for their callers.

## Stop conditions
- Requirements conflict, or the change reaches modules outside the request: ASK_USER.
- A large refactor without tests: propose the plan and the tests first; do not change code.

## Rollback
Small commits per step, reverted in reverse order; data-format changes need a `database` task with
its own way back.
