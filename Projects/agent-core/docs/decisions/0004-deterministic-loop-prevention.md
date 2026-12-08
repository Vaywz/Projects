# 0004: Loop prevention by deterministic checks, not by asking an agent

Date: 8 December 2026. Status: accepted (0.2.0).

**Context.** Retries in 0.1.x needed only an attempt left. An agent can retry the same idea in new
words, a fresh invocation can quietly restart a turn-limited one, and a late result from an abandoned
attempt can be mistaken for the current one.

**Decision.** The ledger decides from recorded facts:

- A retry needs `--hypothesis` and `--expect`, or the user's own words. It is refused after the same
  error twice (normalised fingerprint), the same failing criteria twice, no change in the task's files
  and check exit codes between attempts, a hypothesis already tried, an Observer `STOP`, or used-up
  attempts or invocations. In strict mode a third attempt needs an Observer LOOP review first.
- One plan, one Builder per step, one SAFETY and one LOOP review per attempt, one Judge per evidence
  state: a second invocation for the same step is refused, so a turn-limited or failed agent is never
  restarted. The Concierge has no SendMessage, so it cannot resume one either.
- `done`, `cancelled` and `stopped` are terminal (in 0.1.x `cancelled` could be reopened). `blocked`
  waits for the user's words. A closed session starts nothing.
- `finish` marks a result STALE when its attempt is superseded, its task is terminal or the invocation
  was cancelled, and DUPLICATE when it already ended.
- Background agents: dispatch in the foreground; an obsolete one is stopped with TaskStop and
  recorded; when it cannot be stopped the ledger says so and its late result is ignored. No monitoring
  loop runs.

**Consequences.** Fingerprints are deliberately simple: two differently worded descriptions of the
same error do not match, and then the remaining rules (attempt and invocation caps, no-progress,
repeated criteria) still end the loop. Stopping is reported as STOP_AND_REPORT with the best partial
result.
