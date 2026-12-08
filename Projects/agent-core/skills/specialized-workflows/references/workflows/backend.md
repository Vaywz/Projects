---
name: backend
title: Backend development
summary: server-side business logic, APIs, validation, authorization and error handling
triggers: backend, back-end, api, endpoint, controller, route handler, service class, business logic, validation, validate input, authorization, authorisation, permission check, policy, webhook, queue, job, cron job, server-side, rest api, graphql
stacks: php-laravel, wordpress, django, node
min_mode: standard
---

# Backend development

Use only the criteria the user's request needs. This playbook never adds scope.

## Trigger
A change to server-side behaviour: an endpoint, a handler, a service, a job, a rule.

## Preconditions
- The behaviour is stated well enough to write an example input and its expected result. If not, it
  is a question for the user (ASK_USER), not an assumption.
- The project's own conventions are known: read a neighbouring handler and its test first, and the
  stack note the router printed. A project skill or rule for this area comes first.

## Tools
Read, Grep, Edit; the project's declared test command for the affected tests only.

## Steps
1. Find the entry point (route, controller, command, job) and follow it to the code that changes.
   Read those files and their tests, nothing wider.
2. Put validation and authorization where the project already does (form requests, serializers,
   middleware, policies), not inline in a new style.
3. Errors: the project's error shape and status codes; no stack traces, SQL or secrets in responses;
   log with the project's logger.
4. Several writes that must succeed together run in one transaction. A schema change is a separate
   `database` task.
5. Add or update the nearest test for the new behaviour, including one refused case.

## Acceptance criteria (template)
- Business logic: [named input] gives [named result]; [edge case] gives [result].
- Input validation: [fields] are validated by [rules]; invalid input gets [status/error shape].
- Authorization: [role/owner] may [action]; [other role] gets [403/redirect]; checked server-side.
- Error handling: failures of [dependency] return [error] without internal details, and are logged.
- Database consistency: [writes] happen in one transaction; no partial record on failure.
- Tests: [test file] covers the new behaviour and one refused case, and passes.

## Verification
- Registered checks: the project's declared test command limited to the affected tests;
  `git diff --stat` (only the task's files).
- The Judge reads the handler, the validation and policy code and the tests; greps the changed files
  for debug leftovers (`dd(`, `var_dump`, `print(`, `console.log`, `debugger`) and hard-coded secrets.

## Stop conditions
- The business rule is ambiguous or contradicts existing behaviour: ASK_USER.
- It needs production data, credentials or a live third-party account: BLOCKED.
- It needs a schema change: split off a `database` task.

## Rollback
Code through git (revert the task's commit). Behind a feature flag when the project has them.
