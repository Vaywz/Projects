---
name: performance
title: Performance optimization
summary: measured improvements to response time, queries, memory, bundle size and rendering
triggers: performance, optimize, optimise, optimization, optimisation, slow, slowness, latency, response time, load time, page speed, core web vitals, lcp, cls, inp, bundle size, memory leak, profiling, profile, benchmark, caching, cache, n+1
stacks: php-laravel, django, node, react, vue-inertia, sql, wordpress, nginx
min_mode: standard
---

# Performance optimization

Use only the criteria the user's request needs. This playbook never adds scope.

## Trigger
Something is too slow or too large, and the request names what.

## Preconditions
- A reproducible measurement exists or can be made locally: the same input, the same method, before
  and after. Without one, the task is a measurement, not an optimisation.
- The target is stated (a number, or "faster than now" with the method fixed).

## Tools
Read, Grep, Edit; the project's benchmark, profiler or build-size command; query logs on a local
database.

## Steps
1. Measure the baseline with a fixed method; save the output under the session's `artifacts/[ID]/`.
2. Find the cause from the measurement (a query count, a hot function, a large chunk), not by guess.
3. Change one cause at a time; keep behaviour identical.
4. Caching only with a stated invalidation rule.
5. Measure again with the same method; report both numbers and the noise you saw.

## Acceptance criteria (template)
- Baseline and result for [metric] measured with [method]: [before] -> [after], meeting [target].
- Behaviour unchanged: [tests] pass.
- [Code path] runs [N] queries instead of [M] (no N+1).
- Any cache has an invalidation rule for [events].
- Bundle: [chunk] at most [size] (frontend).

## Verification
- Registered checks: the project's benchmark or build-size command when it is deterministic; the
  project's tests.
- The Judge reads the change, the measurement artifacts and the registered check output; a result
  inside the noise is not an improvement.

## Stop conditions
- No reproducible measurement: report; do not optimise blind.
- Two changes show no measurable gain: stop and report the measurements.

## Rollback
Git revert; caches cleared through the project's command.
