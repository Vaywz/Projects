# 0015: Infrastructure governance without remote execution

Date: 9 December 2026. Status: accepted (0.8.0). Builds on [0002](0002-execution-modes-and-ledger-budgets.md),
[0003](0003-clean-room-judge.md), [0005](0005-optional-integrations-outside-the-core.md),
[0006](0006-ideas-from-crypto-readiness-kit.md), [0009](0009-knowledge-evolution-engine.md) and
[0014](0014-product-delivery-as-a-playbook-and-a-record.md).

**Context.** AgentCore is used for client projects whose servers, deployments, backups and
certificates also need work. Until 0.7.0, anything acting on a remote system was an outbound task the
Builder executed with its unrestricted shell after a go on a free-text plan. That relies on
instructions alone: Claude Code documents that Bash permission rules are not a security boundary, a
plugin agent cannot set its own permission mode, and an MCP tool's arguments cannot be restricted
from a plugin. A typed interface the plugin could restrict and validate was needed, together with
records of what exists, what was approved and what actually happened.

**Decision.**
- **No remote execution in 0.8.0.** No supported mechanism lets a plugin restrict a shell, SSH,
  database or cloud client to safe arguments, so the plugin plans, validates, approves, simulates and
  hands over, and executes only one in-process, local, read-only operation (`config-metadata`).
  A future executor must be a separate, separately approved service holding its own restricted
  credentials and verifying the approval binding itself. The system fails safe when it is absent.
- **One script, per project**: `lib/agentcore_infra.py` keeps the registry, registered context
  sources, operations, observations, baselines, crypto inventory and a hash-chained journal in the
  project's runtime folder (shared by worktrees, never in a repository, never moved between projects
  or clients). Standard library only, no network.
- **A deny-by-default catalogue of typed operations** (nine read-only, eight changes). A record lists
  the operations it allows; every parameter must name something the record lists or match a strict
  pattern. No command strings, executables or shell interpolation exist anywhere in the interface.
- **The user's approval binds the review's sha256**, which covers target, environment, operation,
  parameters, payload hash, requirement revision, record hash and observed state; any change,
  expiry (24 hours by default, 168 at most) or use invalidates it. It needs the review shown first, a
  12-character prefix, and words that are not the original request or the operation's reason.
- **The Sentinel is a deterministic validator**, not an agent or a monitor: target, environment,
  capability, parameters, playbook, review fields, verified identity, current non-synthetic state for
  staging and production changes, re-observation after a failure, scope and budget of the bound
  ledger task, approval and executor, evaluated for simulate, approve, handover and run. It approves
  nothing and watches no terminal. No hook or permission rule was added (deciding-on-hooks).
- **One optional read-only agent, `devops`** (Read, Glob, Grep: an enforced tool allowlist), for
  inventory drafts, configuration review, operation plans, drift and incident analysis, returning
  structured blocks the Concierge records. An agent was chosen over a Builder mode because the
  Builder's shell cannot be narrowed. The ledger starts it only for `--infra`, devops or
  crypto-readiness tasks, never in fast mode, once per attempt, within the planning budget.
- **Ledger**: `add-task --infra RECORD` binds the record's environment and hash, refused in fast
  mode and strict-only for staging, production and unknown; the review package and the audit report
  the record's changes, the journal's integrity and every operation's labelled outcomes.
- **Environments** local, development, testing, staging, production, unknown; a classification needs
  the user's words or a project file naming it; unknown is treated as production.
- **Context hierarchy** core, company, client, project, component, environment: single files only,
  explicitly registered (outside the project only with the user's words), hashed, listed by scope;
  never folders, secret stores or parent and sibling directories.
- **Knowledge**: verified registry records become `infrastructure`, `environment`, `client` and
  `risk` nodes (no credential references, observations or journal), retrieved only for devops or
  crypto-readiness work and never in fast mode.
- **Playbooks**: the `devops` playbook gains an on-demand section; nine infrastructure playbooks and
  the governance protocol live in `specialized-workflows/references/infrastructure/`, each with a
  machine-read list of the operations and environments it allows. `crypto-readiness` is a fourteenth,
  explicit playbook.

**Crypto readiness provenance.** https://github.com/MDGrey33/crypto-readiness-kit, commit
`bb62b70d9894a40d13b7c9013ef101dbda9d027d`, MIT licence (copyright 2026 MDGrey33 and the
crypto-readiness-kit contributors), quarantined with `quarantine.py` (tree sha256
`99f27089f23e5dd3ff6b0f961f4a0c8ff569640829dd77d8db5cb00b22b53806`), scanned with `scan.py` and read
as reference material; nothing was run. Read: README, AGENTS.md, LICENSE, the threat model and
security review, the playbooks index and playbooks 05 and 07, the inventory and readiness-plan
templates, `where-crypto-hides`, the `crypto-inventory` skill and the summary and "not known" sections
of `current-facts`. Taken as ideas, in our own words (no text or code copied): inventory areas and
per-item metadata (location never value, owner, how it changes, data lifetime, provider), "found"
versus "told" sources, secrets in plain view treated as incidents, dated sources for every fact,
migration plans with verification and rollback. Not adopted: its rule that the user's request is the
approval; its scheduled news watch and Codex-first setup; discovery commands that connect to servers;
and its dated claims about late-2026 cryptographic advances, which this plugin cannot verify and does
not state as facts. The workflow instead requires current guidance from authoritative dated sources
at the time of use. No `vetted` record is needed because no outside content entered the plugin; this
record is the provenance.

**Consequences.** Infrastructure work is planned and reviewed from facts with sources, approved
against exactly what will happen, and journaled with proposed, simulated, handed-over, executed,
failed and claimed outcomes kept apart. Nothing reaches a server through AgentCore. What stays
instruction-level: the Builder and Concierge not using their shells on servers, the quality of plans,
and the truth of what people report; real protection needs deployment-side controls (no production
credentials in the development session, read-only service accounts, a separate execution service).

## What is enforced and what is instruction (0015)

| Control | Kind |
|---|---|
| DevOps, Judge, Observer: Read, Glob, Grep only | Claude Code tool allowlist |
| Typed operations, deny by default, validated parameters, no command strings | script |
| Registry isolation by project and client; no secret values; environment source required | script |
| Approval binding, invalidation, expiry, single use; review shown first; go not the request | script |
| Sentinel verdicts; scope, budget and fast-mode refusals for bound tasks | script and ledger |
| Hash-chained journal and head file; labelled outcomes | script (local, editable by the same user: tamper-evident, not tamper-proof) |
| No remote execution | script (no executor exists) |
| Builder and Concierge stay off servers; plan quality; truth of reports | instruction |
