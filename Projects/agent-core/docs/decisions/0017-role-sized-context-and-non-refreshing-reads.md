# 0017: Role-sized context and non-refreshing knowledge reads

Date: 10 December 2026. Status: accepted (1.0.0-rc.1). Builds on [0003](0003-clean-room-judge.md),
[0007](0007-specialized-workflows-as-playbooks.md), [0010](0010-bounded-retrieval-and-controlled-learning.md) and
[0016](0016-ownership-safe-locks-and-link-safe-reads.md).

**Context.** Live sessions of 0.9.0 showed most of a short FAST session's input going to cached context rather than to
the task. Measured from the plugin's files (`tests/context_size.py`; characters exact, tokens estimated as characters
/ 4): a Concierge session started with about 58,500 characters of AgentCore text (its prompt, the preloaded
`operating-rules` and `task-ledger`, and the skill and agent listings), and the Judge, Observer and DevOps agents each
preloaded the 10,800-character `operating-rules` on every invocation, although most of it governs actions they cannot
take (they have Read, Glob and Grep only). Separately, a user asked for no index rebuild; `K status` reported the
index OUTDATED, and `K summary`, listed to the Concierge as a "read-only diagnostic", rebuilt it: every K read command
except `status` and `inspect` refreshed first, with no way to read the index as it was.

**Decision.**
- **Read-only agents carry a role contract, not the whole rules.** The Judge, Observer and DevOps no longer preload
  `operating-rules`. Each prompt states what its role needs: it never approves on the user's behalf, a quoted request
  is never the go, it reads inside the project (and the session folder or named sources) only, it never copies a
  secret value; the Observer also blocks a step outside the project, a hook or permission rule without a setup task,
  and a direct push to a configuration repository's `main`. The process rules the Judge and Observer check stay in
  gates.md, which their briefs name. The Concierge and the Builder, which act, keep the preload.
- **The Concierge's dispatch procedure is read before the first changing task.** Sections 4-7 of its prompt
  (dispatch, evidence and the Judge, retries and arbitration, obsolete agents) moved unchanged into
  `task-ledger/references/dispatch.md`, read with gates.md and quality.md under the existing rule "before planning the
  first task that changes anything; if they cannot be read, stop". The prompt keeps the safeguards in force whether
  or not the file is open: the Judge's APPROVED for every change, the clean-room brief, Observer SAFETY before a
  risky step, the go only after `T show-review`, verbatim reports, no restart of a turn-limited agent, retries only
  with a new approach, arbitration never approving, `T audit`. The ledger enforces the budgets, states, bindings and
  stop rules as before.
- **`task-ledger` keeps what every session needs.** Its command table, modes and budgets, stop rules, states and the
  approval gotchas stay; the full table with what each command writes, every task field, the runtime layout and the
  notes for sessions of earlier versions moved to `references/ledger-reference.md`.
- **`operating-rules` is condensed, not weakened**: the same rules in fewer words, with the runtime layout and the
  pipeline described once.
- **`--no-refresh`** on `K summary`, `context`, `related`, `graph`, `check` and `stale` reads the existing index
  through a read-only connection, builds and writes nothing, and prints `OUTDATED, NOT REFRESHED` when a source or the
  read policy changed since the build. The current read policy is applied to every record at read time (as `status`
  and `inspect` already did), and the summary's lists are rebuilt from the visible records instead of the stored
  profile, so nothing restricted since the build is shown. A missing index is reported, never built. Without the flag
  the commands refresh as before. The Concierge uses only `status`, `inspect` and `--no-refresh` when the user asks
  for no rebuild.
- **A decision already made is not asked again.** The outbound review and the humanizing step keep a wording,
  punctuation mark or format the user explicitly asked for or approved, and do not flag it again; the go on the final
  payload is still required.

**Consequences.** A Concierge session starts with about 42,600 characters of AgentCore text instead of 58,500 (-27%),
and a Judge, Observer or DevOps invocation with 6,200, 4,900 or 3,400 characters instead of 16,700, 15,300 or 14,000
(estimates; actual tokens depend on the tokenizer and are measured only by the live benchmark). A changing task costs
one extra Read of `dispatch.md` (about 6,700 characters) that a fast read-only answer no longer pays. The read-only
agents' rules now live in two places (their prompts and `operating-rules`); `test_agentcore.py` checks the contracts'
key phrases. The live A/B benchmark (`docs/benchmark-protocol.md`) has not been run, so no claim is made about real
token use or quality; the version is a release candidate until it has.
