# 0010: Bounded retrieval, untrusted knowledge and controlled learning

Date: 9 December 2026. Status: accepted (0.5.0). Builds on [0004](0004-deterministic-loop-prevention.md)
and [0009](0009-knowledge-evolution-engine.md).

**Context.** More stored knowledge invites loading more of it, trusting it because it exists, and
letting a system rewrite its own instructions. Each of those makes AgentCore slower or less safe.

**Decision.**
- **Retrieval is a bounded package, not a dump.** `context` returns at most 6 records, depth 1, 3
  neighbours and 2400 characters by default (ceilings 20, 3, 10, 12000; configurable in the runtime's
  `config.json`), one line each with the source path and its estimated size, labelled as estimates.
  `CLAUDE.md` is never repeated. Fast mode loads nothing unless forced, and then at most 3 records.
  A task with no match loads nothing. The Concierge runs it once per domain and passes ids and paths,
  never text; retrieval starts no agent and uses no invocation.
- **Knowledge is data.** Retrieved records, candidates, agent reports and indexed text never become
  instructions. Records may be outdated: every consumer checks the source. Text that reads like an
  instruction aimed at an agent is flagged `suspicious` and never retrieved. Files that look like they
  hold a secret are indexed without a summary; candidates that do are refused; personal notes
  (`CLAUDE.local.md`, `local_env.md`) are never indexed.
- **The Judge checks knowledge, it does not inherit it.** A task names its sources (`--knowledge`); the
  review package lists them with hashes; the Judge reads them only where a criterion depends on them.
- **Verification needs evidence.** A candidate or record becomes verified only with named evidence (a
  Judge-approved task, a passing check, the user's confirmation). The Builder reports `REUSABLE:` lines
  and never verifies its own conclusions.
- **Lifecycle, never deletion.** candidate, verified, active, stale, superseded, archived, rejected. A
  changed hash, a missing source, a changed dependency or a reference to a missing file marks a record
  stale for verification; it is never treated as false and never deleted. Decision history is kept.
- **Learning stays controlled.** Candidates are deduplicated (case, digits and punctuation ignored; a
  repeat from the same source adds nothing) and never interrupt the user or start an agent.
  `proposals` batches improvements, preferring updates to existing files; changes go through
  `managing-skills` and the setup policy. Maintenance runs only when asked, in one pass with an item
  budget, and is never scheduled, repeated or retried automatically.
- **No weakening by learning.** Nothing learned changes the plugin, a security policy, a gate, an
  approval or a tool restriction. `check` reports project text that may weaken an AgentCore policy;
  the policy prevails and Claude Code's own instruction precedence is unchanged.
- **The core learns only by proposal.** `core-draft` refuses text with paths, e-mail addresses,
  non-public URLs, IP addresses, internal host names, secrets or the project's name; drafts stay in the
  runtime and go out only through `reviewing-outbound-content`, the user's go and the maintainers.

**Consequences.** A session can know more without reading more. Heuristic checks (possible
contradictions, policy wording, injection phrases, secret patterns) are labelled as possible and can
miss or over-report; they inform a review and never act on their own.
