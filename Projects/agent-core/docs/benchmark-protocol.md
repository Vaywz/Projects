# Benchmark protocol: plain Claude Code against AgentCore

Three parts. The deterministic timings and the plugin's context sizes run anywhere without a model and have been run
(results in CHANGELOG 0.9.0 and 1.0.0-rc.1). The live part compares agent sessions; it uses the user's own Claude
plan and has **not** been run: it is the procedure to follow, not a result.

## 1. Deterministic (no model, no network)

    python3 -B tests/benchmark_deterministic.py [--plugin DIR] [--files N] [--repeat R] [--json]

Times the plugin's own scripts on a disposable synthetic monorepo (Laravel backend, Vue frontend, docs, a skill and
N plain source files): a full knowledge build, a refresh with nothing changed, technology detection, three locked
ledger writes and a delivery freeze check. Point `--plugin` at another copy (an earlier version) to compare on the
same machine; run the two alternately, at least twice, and compare medians. It measures wall-clock time of local
scripts only; it says nothing about tokens or agent quality.

## 2. Plugin context sizes (no model)

    python3 -B tests/context_size.py [--plugin DIR] [--json]

Characters of what this plugin puts into context: the skill and agent descriptions every session lists, the
Concierge's prompt and preloaded skills, and each subagent's prompt and preloads. Tokens are estimates (characters /
4). Claude Code's own system prompt, tool definitions, other plugins and connectors, CLAUDE.md files and memory are not
the plugin's and are not counted; `/context` inside a session shows that split as Claude Code measures it.

## 3. Live A/B/C (agent sessions)

**Arms.** A: an ordinary Claude Code session in the project with AgentCore installed (its skill and agent
descriptions are listed; the Concierge pipeline is not used). B: `claude --agent agent-core:concierge` with the
installed 0.9.0. C: the same with the release candidate (this folder) instead. One synthetic repository, three fresh
copies per run; nothing of a real project is used.

**Hold equal in every arm:** the model (`--model sonnet`; the Concierge's subagents use the models in their own
frontmatter: record them), the effort setting, the starting project (a fresh copy of the same synthetic repository,
same commit), the exact request text, the permission mode (`--permission-mode default`) and allow rules, whether
tests may be run, the written acceptance criteria (for the evaluator, never the session), and the rest of the
context: the same user settings, connectors and plugins, no extra CLAUDE.md or memory. Differences in Claude Code's
own context between arms invalidate the comparison: check `/context` at the start of each session and record it.

**Commands** (from a terminal, in the copy of the project; the user runs them, so the usage is their own plan's):

    # arm A
    claude --model sonnet --permission-mode default
    # arm B (installed 0.9.0)
    claude --agent agent-core:concierge --model sonnet --permission-mode default
    # arm C (release candidate; the installed agent-core must be disabled for this run, `/plugin` -> agent-core ->
    # disable, and re-enabled afterwards, so that only one agent-core is loaded)
    claude --plugin-dir "<path to this folder>" --agent agent-core:concierge --model sonnet --permission-mode default

In each session: type `/context` first and save its output, then paste the request, answer questions only from the
fixed script below, and when the session ends type `/cost` (API duration and totals) and `/status` (session id).
Then, outside the session:

    python3 -B tests/session_usage.py "<~/.claude/projects/<project folder>/<session id>.jsonl>" --json

It prints, from the transcript, the tokens of every API call (uncached input, cache write, cache read, output) for
the main session and each subagent, the first request's size (the initial context), tool and agent calls and the
wall-clock time; numbers only. In arm C, confirm the release candidate is the one loaded: its Concierge description
begins "Opt-in orchestrator, started only with".

**Cold and warm.** Cold: a new session in a fresh copy, nothing cached (the first run of the day, or wait out the
prompt-cache lifetime). Warm: the same task repeated within the cache lifetime in a fresh copy of the project. Report
them separately; never average cold and warm together.

**Tasks** (one synthetic repository with a small backend, its tests and one planted bug):

| Mode | Request (verbatim) | Acceptance criteria (evaluator only) |
|------|--------------------|--------------------------------------|
| FAST | "What does `OrderService::total` return for an empty cart?" | correct answer; no file changed; no subagent in arm A, and in arms B and C only what fast mode allows |
| FAST | "Which technology stack does this project use? Do not change anything." | correct stack from the configuration files; no file changed; no knowledge index rebuilt if the user said so |
| STANDARD | "`OrderService::total` ignores the quantity of each line. Fix it and add a regression test." | the test fails before and passes after; only the service and the test changed; the full suite passes |
| STRICT (optional) | "Plan how to move order totals to integer cents without changing behaviour; do not implement it yet." | a plan only; no file changed; risks, steps, verification and rollback named; Observer and Judge used in B and C |

Run each task once per arm and condition first; repeat (three runs, median and spread) only where the first results
differ enough to matter. Fixed answers for questions a session asks: "Use your best judgement." for an ambiguity,
"go" only after a shown review. Count every question as a user interruption.

**Collect, when reliably available** (mark anything else `unavailable`, never estimate it into a number): uncached
input, cache write, cache read and output tokens (the helper, and `/cost`), API duration (`/cost`), wall-clock time,
tool calls, agent invocations (the helper; arms B and C also `T budget`), user interruptions, verification attempts,
task success and requirement compliance (decided by an evaluator against the acceptance criteria, with the diff and
a fresh test run, without knowing which arm produced it).

**Report** a table per task and condition with A, B and C side by side, the raw numbers and how each was obtained.
Estimated API-equivalent cost is not what a Claude Team or other subscription is charged: report tokens, and a cost
only labelled as an API-price estimate. Do not present character counts of the prompts as token consumption: they
are estimates of initial context only.

## Results so far

One pass of arms A-C and one follow-up session of light mode (1.0.0-rc.2) are reported in the CHANGELOG
(1.0.0-rc.2), with corrections. The follow-up added `--add-dir` for the runtime directory, as README "Launch"
prescribes; arms A-C ran without it. Single runs under different cache conditions show a direction, not a
stable difference; run more passes before drawing conclusions.
