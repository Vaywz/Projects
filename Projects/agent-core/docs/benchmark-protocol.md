# Benchmark protocol: plain Claude Code against AgentCore

Two parts. The deterministic part runs anywhere without a model and has been run (results in CHANGELOG 0.9.0). The
live part compares agent sessions; it costs API usage and has **not** been run: it is the procedure to follow, not a
result.

## 1. Deterministic (no model, no network)

    python3 -B tests/benchmark_deterministic.py [--plugin DIR] [--files N] [--repeat R] [--json]

Times the plugin's own scripts on a disposable synthetic monorepo (Laravel backend, Vue frontend, docs, a skill and
N plain source files): a full knowledge build, a refresh with nothing changed, technology detection, three locked
ledger writes and a delivery freeze check. Point `--plugin` at another copy (an earlier version) to compare on the
same machine; run the two alternately, at least twice, and compare medians. It measures wall-clock time of local
scripts only; it says nothing about tokens or agent quality.

## 2. Live A/B (agent sessions)

**Arms.** A: an ordinary Claude Code session in the project, AgentCore installed but the Concierge pipeline not
used. B: `claude --agent agent-core:concierge` in an identical copy of the project.

**Hold equal in both arms:** the model and reasoning effort (set explicitly, for example `--model` and the effort
setting; the Concierge's subagents use the models in their own frontmatter, so record those too), the starting
project (a fresh copy of the same disposable synthetic repository, same git commit), the exact request text, the
permission mode and allow rules, whether tests may be run, the written acceptance criteria (given to the evaluator,
not to the session), and the available context (no extra CLAUDE.md, memory or MCP servers in either arm).

**Cold and warm.** Cold: a new session in a fresh copy, nothing cached (the first run of the day, or wait out the
prompt-cache lifetime). Warm: the same task repeated within the cache lifetime in a fresh copy of the project. Report
them separately; never average cold and warm together.

**Tasks** (one synthetic repository with a small backend and frontend, and a failing test planted on purpose):

| Mode | Request (verbatim) | Acceptance criteria (evaluator only) |
|------|--------------------|--------------------------------------|
| FAST | "What does `OrderService::total` return for an empty cart?" | correct answer; no file changed; no subagent in arm A, and in arm B only what fast mode allows |
| FAST | "Fix the typo 'Totla' in the order summary heading." | one-line change; nothing else changed; tests still pass |
| STANDARD | "Add a `discount_code` field to the order API: validate it, store it, return it, with tests." | migration, validation, persistence, response and a test that fails before the change and passes after; no unrelated change |
| STRICT | "Make the failing `test_refund_rounding` pass without changing the test; the rounding rule is half-up to cents." | the planted test passes; the test file is unchanged; the rule is implemented as stated; no other behaviour changes |

Run each task three times per arm (and per cold/warm condition) and report the median and the spread.

**Collect, when reliably available** (mark anything else `unavailable`, never estimate it into a number):

- Input, output, cache-read and cache-write tokens: from the session's usage report (`/cost` or the transcript's
  usage fields) or the API console for the run's time window. Include the subagents' usage in arm B.
- Wall-clock time from the request to the final answer.
- Agent invocations (arm B: `T budget`/`T summary`; arm A: subagent calls in the transcript) and tool calls (the
  transcript).
- User interruptions (questions the session asked; the evaluator answers only with a fixed script).
- Verification attempts (test runs in the transcript; arm B also the ledger's `verifications`).
- Task success and requirement compliance: decided by an evaluator against the acceptance criteria, with the diff
  and a fresh test run, without knowing which arm produced it.

**Report** a table per task and condition with A and B side by side, the raw numbers and how each was obtained.
Do not present character counts of the prompts as token consumption: they are estimates of initial context only.
