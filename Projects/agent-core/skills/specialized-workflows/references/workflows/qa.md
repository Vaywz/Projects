---
name: qa
title: QA and verification
summary: tests, regression coverage and verification of behaviour with the project's own test tools
triggers: qa, test, tests, unit test, integration test, feature test, e2e, end-to-end, regression, test coverage, coverage, flaky, failing test, pytest, phpunit, pest, jest, vitest, playwright, cypress, verify behaviour, verify behavior
stacks: php-laravel, django, node, react, vue-inertia
min_mode: standard
---

# QA and verification

Use only the criteria the user's request needs. This playbook never adds scope.

## Trigger
Writing or fixing tests, reproducing a bug, or verifying behaviour.

## Preconditions
- The project has a test framework and a declared test command. If it has none, adding one is a
  proposal to the user, not part of this task.
- Browser tests run only when the user asked or the approved task needs them, with the project's
  existing configuration. Never install browsers or test runners.
- Live tests that run the application (forms, logins, uploads, mail, queues, large scenario
  matrices): `../qa/runtime-qa.md` first: verified isolation for anything that changes state or sends,
  pre-authorized environment checks, the result semantics (runtime, source, blocked, not run) and the
  matrix check.

## Tools
Read, Grep, Edit; the project's declared test command, limited to the affected tests.

## Steps
1. Read the code under test and the nearest existing tests; copy their structure and fixtures.
2. A bug fix gets a regression test that uses the bug's input and names it.
3. Cover the stated behaviour: one expected case, one refused or invalid case, and the edge the
   request names.
4. No sleeps or timing guesses, no real network or third-party services; use the project's fakes.
5. Run only the affected tests; the full suite only when the task's criteria ask for it.
6. For a task with the `tdd` or `strict` verification profile, write the tests first from the user's
   statements and the criteria, run them before the change and record the result (task-ledger
   `references/verification.md`). At least one behaviour test must fail for the reason the task exists (a
   meaningful RED, not an import or environment error); regression tests may pass, and a behaviour
   test that already passes is investigated, never forced to fail.

7. In a product delivery, tests verify the use cases (`../delivery/use-cases.md`): expected results and
   failure cases from the use-case file, test names carry the use-case id, and each result is recorded
   per use case with its evidence (`../delivery/qa-evidence.md`).

## Acceptance criteria (template)
- [test file] covers [behaviour]: expected case, invalid case, [edge].
- A regression test reproduces [bug] with [input] and passes after the fix.
- Tests use the existing framework and fixtures; no new test dependency.
- No sleeps, real network calls or order dependence in the new tests.
- The project's test command for [scope] exits 0.

## Verification
- Registered checks: the project's declared test command for [scope]; `git diff --stat`.
- The Judge reads the tests: that they assert the behaviour (not only that code runs) and that
  nothing is skipped or marked expected-to-fail to make them pass. Passing tests alone do not prove a
  criterion; the Builder's verification record shows the runs before and after the change, and the
  registered check is the independent re-run.

## Stop conditions
- No test framework: report and propose; do not install one.
- A test is flaky twice with no code change: stop and report the evidence; do not retry it into
  passing.

## Rollback
Tests are files; revert them. Nothing installed.
