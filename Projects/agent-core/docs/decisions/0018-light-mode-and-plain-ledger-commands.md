# 0018 - Light mode and plain ledger commands

Date: 10 December 2026. Status: accepted for 1.0.0-rc.2 (validated in one live session). Builds on
[0017](0017-role-sized-context-and-non-refreshing-reads.md).

## Context

The first live A/B/C benchmark (one pass, Windows, Sonnet, medium effort) ran the same isolated bug fix with a
regression test three ways. Plain Claude Code took 5 API calls, 6 tool calls and 14 s of API time. AgentCore 0.9.0
and 1.0.0-rc.1 in standard mode took 23 and 25 API calls, 30 tool calls each, a Builder and a Judge, and 79 and 81 s.
All three passed every functional, acceptance and regression check. For a change this small, the Judge's
independent review added cost but caught nothing the deterministic checks had not already shown. The rc.1 session
also showed avoidable overhead: a refused `--intent U0`, an `add-task --help` lookup, reading project files with
`cat` in the shell, and 16 permission prompts.

## Decision

1. **A fourth mode, `light`, between fast and standard.** It allows one task, one attempt and one invocation (the
   Builder). Each task must name its paths (`--file`) and at least one `--check`. The ledger refuses a gate,
   `--risky`, a playbook, delivery or infrastructure work and the `strict` profile, and refuses any agent but the
   Builder. A light task becomes `done` without a Judge only when the ledger confirms all of the following:
   - the Builder completed;
   - every registered check has output written after the Builder finished, and each exited 0;
   - the changed files stay within the task's paths (untracked `__pycache__/*.pyc` aside);
   - the files and check results are unchanged since the evidence was written;
   - a `tdd` task has its complete test-first record.

   Otherwise the Concierge escalates with `mode standard --reason`. After dispatch that is a move to a stricter
   mode, so standard's limits apply and the Judge reviews; nothing already used is reset. The result line records
   "light: ... no Judge (deterministic verification only, the Builder's own runs are self-reported)".
2. **Nothing else loses its review.** Standard and strict keep the Blind Judge unchanged. Fast is unchanged. Gates,
   approvals, the Observer, delivery and infrastructure rules are untouched; light simply cannot carry them.
3. **Plain commands.** Agents write each ledger call as one plain command from the project folder: no `cd`, shell
   variables, `&&` or `;`. Claude Code checks allow rules against the command as written, so a compound command asks
   the user every time. The task ledger skill's command table is the reference (no `--help`). `U0`, which the
   references already used for the original request, is now accepted by `add-task --intent`. Builders run tests as
   plain commands and do not delete generated caches.
4. **A light task reads less.** The Concierge reads only dispatch.md before a light task, and runs no routing or
   knowledge lookup for it.

## Consequences

- In one live FIX session light mode took 18 API calls, 24 tool calls and 82 s, against 25, 30 and 203 s for rc.1
  in standard mode (CHANGELOG, "Live follow-up"). That is a single run with different cache conditions and launch
  options, not a stable measurement.
- Light routing for sensitive kinds of work is excluded by instructions; the ledger enforces only the structural
  conditions.
- The independent assurance of a light task is limited to deterministic checks the Concierge chose and re-ran. A
  check that does not cover a criterion leaves that criterion unverified. Light is therefore restricted to changes
  that checks can fully verify, and the report labels the result "verified by checks, no independent review".
- The check-time comparison has one-second resolution (the invocation's end time is recorded in seconds), so
  output written within the same second just before the Builder's end would be accepted.
