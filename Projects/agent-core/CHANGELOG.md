# Changelog

## 0.6.0

Quality and intent: the pipeline keeps to what the user actually asked for, the Builder verifies its
work before the independent review, and review disputes end instead of looping. All four agents, the
nine skills, twelve playbooks, eleven stack notes, the fast, standard and strict modes, budgets,
anti-loop rules, the Blind Judge, approval gates, runtime isolation, the read-only Judge and Observer,
the Knowledge Engine and graph, and the optional Penpot workflow are kept. No new agent or skill; no
OpenAI, Codex or other provider integration. Design: `docs/decisions/0012` and `0013`; protocol:
`skills/task-ledger/references/quality.md`.

- **User intent.** The original request stays U0 in `session.json`; later clarifications, corrections,
  changes, decisions and requests are recorded verbatim (`T intent add --source user --stdin`) in the
  session's `intent.jsonl`, apart from the Concierge's assumptions and interpretations (A#) and the
  Builder's discoveries (B#). Message ids and times are stored only when given and well-formed; the
  Claude Code session id is stored when Claude Code provides it, otherwise "reference not available".
  Nothing from other sessions or whole conversation logs is copied. `T brief ID` gives the Builder the
  user's words first, then the inferences, labelled; the Judge's package shows the same, by source.
- **Requirement revisions.** `T revise ID --intent U# --accept ...` is the only way to change a task's
  criteria: it needs the user's recorded change, correction or decision, refuses unchanged criteria and
  more than 3 revisions, keeps every earlier revision, supersedes the attempt in flight (its late
  results are STALE, its attempt is not counted again, its invocations still count), voids a go given
  before, re-pends the task and names the agents to stop and the dependent tasks. Done tasks are not
  reopened: a follow-up task names them with `--revises`. Budgets are never reset. Judge verdicts bind
  to the revision (`BINDING: ... revision=N`).
- **Intake.** The Concierge classifies every message (new request, clarification, correction, change,
  decision, approval, question, cancellation) before acting; the ledger refuses a task that duplicates
  one already in the session (same title and the same criteria or instructions) unless it was cancelled.
- **Adaptive verification.** Profiles `none`, `targeted`, `tdd`, `strict` per task (`--verify`, with
  `--verify-reason` and a registered `--check` for test-first work; refused in fast mode). The Builder
  writes requirements-first tests where they fit, runs at most 0, 2 or 3 corrective cycles (fast,
  standard, strict) inside its one run, never edits a test to make it pass, never installs a
  dependency, and records the runs in `artifacts/[ID]/verification-[attempt].md`. The ledger parses
  that record: the test-first sequence is `complete` when at least one behaviour test failed before
  the change with its failure recorded (a meaningful RED; an error is not one) and every test passes
  after it; regression tests (`| regression`) may pass before. Cycles over the budget are flagged
  afterwards: the limit is not a live interruption (only `maxTurns` is). TDD is never required for
  documentation, disposable helpers or trivial non-functional changes. The record is the Builder's
  evidence, kept apart from the Concierge's independent checks.
- **Two-stage review and structured findings.** The Judge reviews the clean-room package first and may
  open the Builder's recorded report (`T record-builder`) only for a specific concern, naming it with a
  `STAGE2:` line. Findings use `FINDING: id | C#|P-…|- | category | severity | blocking | source |
  evidence | fix: …` with eleven categories; an optional improvement, cosmetic preference, formatting
  or unconfirmed doubt never blocks, and a blocking finding needs evidence and a fix. Every FAIL needs a
  blocking finding in a structured report. Each finding gets a stable id (category, criterion text,
  source file without line), so the same defect is recognised across attempts. Reports without
  `FINDING:` lines remain valid.
- **Review Arbitration.** After a second rejection of a task the ledger refuses another retry until the
  Concierge records `T arbitrate ID`: each blocking item assessed valid, invalid or optional with a
  reason, and one outcome. RETRY needs a valid item, attempts and invocations left and no deterministic
  stop; REVIEW_AGAIN (one fresh blind review, once per task) only when no item is valid;
  OPTIONAL_FOLLOW_UP, STOP_AND_REPORT, BLOCKED and ASK_USER end the task's work. An arbitration never
  approves anything: only a Judge verdict does.
- **Orchestration checks.** `T audit` checks the ledger's facts (duplicates, user changes applied to no
  task, agents on superseded revisions or closed tasks, due arbitrations, open Observer corrections,
  test-first tasks done without a complete record, exhausted budgets). The Observer gains an
  ORCHESTRATION review of the Concierge's own decisions, on demand only (`invoke --review
  orchestration`, once per attempt, never in fast mode), ending in CONSISTENT or CORRECT.
- **Rejection analytics.** New `lib/agentcore_quality.py analytics` reads only the current project's
  own ledgers (default the last 10 days, at most 365; `--since`/`--until`, `--limit`, `--json`) and
  reports measured values (categories, failing criteria, evidence gaps, repeated defects, arbitration
  outcomes, loop stops, first-pass approval, attempts, revisions, durations), values reported by agents
  (tokens, agent time) and what is not available, with no estimates presented as measurements.
  `--record` keeps at most three unverified learning candidates, deduplicated. Example on a synthetic
  project (three tasks with the same criteria; two rejected for the same defect at different lines):

  ```
  first-pass approval: 0.33 (1 of 3 tasks with a verdict were approved at their first review)
  rejection categories: {'functional-defect': 2}
  repeated failing criteria: {'totals over 100 get 10% off': 2}
  evidence gaps (NOT CHECKED or BLOCKED): {'nothing else changed': 1}
  repeated defects (stable finding ids): {'F-b544b072 (functional-defect in src/cart.py)': 2}
  Reported by agents (not measured): {'agent_duration_ms_total': None, 'tokens_total': None, ...}
  Not available: time spent by the user, cost, tokens of the Concierge itself, agent durations ...
  ```
- **Instruction distillation.** `agentcore_quality.py distill` reads the project's instruction files
  through the knowledge engine's discovery and exclusions, writes nothing, and proposes: files over a
  length limit, lines that weaken a policy, absolute wording for preferences, and duplicated lines.
  Hard invariants (secrets, permissions, approvals, isolation, read-only roles, budgets, evidence,
  production operations, installs, migrations) are listed as KEEP and never proposed. `managing-skills`
  gains `references/instruction-maintenance.md`: every change still goes through its review and the
  user's go.
- **Learning candidates.** New kinds `misunderstanding`, `verification`, `review-finding` and
  `orchestration` (problem or solution records in the knowledge index).
- **Agents.** The Concierge records intent and revisions, chooses profiles, arbitrates and reports the
  verification honestly; the Builder starts from `T brief`, verifies and reports `VERIFICATION:`; the
  Judge reviews in two stages with structured findings; the Observer has the ORCHESTRATION mode. Tools,
  models and turn limits are unchanged. The four agent prompts were distilled (690 to 560 lines, about 22%
  fewer tokens): procedure that a reference already held is a pointer to its section, which a test
  checks exists; the Concierge reads gates.md and quality.md only before its first changing task.
- **Fast mode** stays as light as before: no intent file unless the user corrects something, no
  internal retry, no arbitration, no Observer.
- **Migration.** Nothing to migrate; no runtime file is rewritten and closed sessions are only read.
  Open sessions continue (tasks without `revision` are on revision 1, without `verify` behave as
  `none`; `budget.json` without the new limit gets the mode's default). New ledgers carry
  `ledger_schema: 2`.
- **Tests.** 28 new deterministic tests (intent, revisions, intake, verification, findings,
  arbitration, orchestration, analytics, distillation, fast mode, migration and manifests).
- **Known limitations.** Verified live: the plugin loads, a FAST read-only diagnostic session runs, and
  existing knowledge records are retrieved without rebuilding the index. Not yet exercised in a live
  session: STANDARD and STRICT changing tasks, `T revise` after a mid-task correction, review
  arbitration, the Observer's ORCHESTRATION mode, the Judge's two-stage review and adaptive verification
  on a real project, and `T audit` and distillation on real ledgers and instructions; the deterministic
  tests cover their logic only. The context and prompt reductions are estimates from line and file
  counts, not measured token usage. Tests ran on Windows only.

## 0.5.0

Knowledge Evolution Engine: every project builds up its own reusable knowledge, skills, rules and
decision records, and each task starts from the few records that bear on it. All four agents, the nine
skills, twelve playbooks, eleven stack notes, the fast, standard and strict modes, budgets, anti-loop
rules, the clean-room Judge, gates, runtime isolation, the read-only Judge and Observer and the optional,
experimental Penpot workflow are kept. No new agent or skill; no OpenAI, Codex or other provider
integration. Design: `docs/decisions/0009`, `0010` and `0011`.

- **Knowledge layers.** The core (read-only), the project's instructions, verified reusable project
  knowledge (its skill references and playbooks, rules, decision records, verified candidates) and
  runtime observations. Nothing moves between projects or into the core automatically; project
  knowledge lives in the project's own files and the runtime, so plugin updates never touch it.
- **New `lib/agentcore_knowledge.py`** (standard library and SQLite; no model, network, embeddings or
  server; starts no agent). `init` bootstraps a profile and index from a fixed list of Markdown places
  (at most 400 files) and the application components bounded discovery finds; it does nothing when no
  relevant file changed and writes nothing to the project. `summary`, `status`, `inspect`, `context`,
  `related`, `graph`, `proposals`, `check`, `stale`, `mark`, `relate`, `rebuild`, `maintain`, `memory`,
  `exclude` and `core-draft`.
- **Index and graph.** Records with a stable id, type, project key, title, summary, source path and
  sha256, tags, creation and verification dates, verification and lifecycle status; edges
  (depends_on, applies_to, implemented_in, verified_by, conflicts_with, supersedes, relates_to, solves,
  derived_from) marked verified only when the sources show them, otherwise proposed. Bounded
  breadth-first traversal (depth at most 3, at most 50 results). The index is derived from the project's
  files, `learning/candidates.jsonl` and the new `knowledge/state.jsonl`, and can be rebuilt; it is
  written atomically, one build per worktree at a time.
- **Context retrieval.** `context` returns a compact package (default 6 records, depth 1, 3 neighbours,
  2400 characters, with estimated tokens labelled as estimates; ceilings 20, 3, 10, 12000; configurable
  in the runtime `config.json`), skips `CLAUDE.md`, out-of-use, suspicious and unverified records, marks
  stale ones, and loads nothing in fast mode unless forced.
- **Learning candidates.** New kinds `decision` and `config`; `--scope`, `--usefulness`, `--tags` and
  `--verified-by`; status `verified` (needs evidence, stays open for review). Deduplication ignores case,
  digits and punctuation, and a repeat from the same source adds nothing. Existing candidates keep their
  ids.
- **Lifecycle and stale knowledge.** candidate, verified, active, stale, superseded, archived, rejected;
  stale when a source changed since it was verified, is missing, a dependency changed, or it names files
  missing in the checkout. Marked for verification, never deleted; decision history is kept.
- **Conflict checks.** Confirmed: identifier and structure problems, outdated references, duplicate
  instruction lines. Possible (for a semantic review): opposite instructions, core-name collisions,
  project text that may weaken a mandatory AgentCore policy. Suspicious: stored text that reads like an
  instruction to an agent, never retrieved.
- **Skill evolution.** `managing-skills` handles initialising, showing, finding and maintaining project
  knowledge, and its batch review starts from `proposals` (updates to existing skills and rules first,
  playbooks for repeated procedures, a new skill only for a workflow seen three times, merges, retiring
  archived files, moving detail out of a long `CLAUDE.md`). New reference
  `references/knowledge-engine.md`. Nothing learned changes the plugin, a policy, a gate or a tool list.
- **Core contribution.** `core-draft` refuses drafts with paths, e-mail addresses, non-public URLs, IP
  addresses, internal host names, secrets or the project's name, and keeps clean drafts in the runtime
  for the outbound review and the user's go.
- **Agents.** Concierge: retrieves context once per domain in standard and strict mode, passes record
  ids and paths in briefs, names sources on tasks, records candidates with provenance and scope (at most
  three per session, verified only after a Judge approval). Builder: uses named knowledge, checks it
  against the code, reports `REUSABLE:` lines, never verifies its own conclusions. Judge: reads named
  sources itself and never trusts stored knowledge because it exists. Observer: names context bloat,
  repeated research, unnecessary knowledge files and conflicting instructions when relevant. Tool lists,
  models and turn limits are unchanged.
- **Nested applications and application knowledge** (a live smoke test found an index of four
  metadata records for a repository whose Laravel application sits in a subfolder: detection read only
  the top level). `workflows.py detect` now finds component folders by bounded, breadth-first discovery
  of folder listings (depth 4, 500 folders, 20000 entries, 20 components by default, with ceilings;
  configurable per user or per project in the runtime; dependency, build, cache, hidden, virtual
  environment and symlinked folders, `Read(...)`-denied paths of the project's Claude Code settings and
  user exclusions never entered; never an unrestricted walk) and detects each component's stack (new:
  Filament, Livewire, Vite, TypeScript, Tailwind). The index records `component:[folder]`,
  `dependency:[manifest]#[package]` (declared constraint and section; the version a `composer.lock` or
  `package-lock.json` resolves, as "locked"; installed packages never read) and `file:[manifest]`
  records, each with its exact source path and sha256, as `extracted` (never `verified` automatically),
  with the relations project contains component, component uses technology and depends_on dependency,
  dependency and technology declared_in file, component contains folder, workflow applies_to component.
  No `CLAUDE.md` is needed, and `init` only mentions one as optional.
- **Component retrieval.** `context --component FOLDER` keeps a task to one application; a `--file`
  inside a component favours its records.
- **Retrieval diagnostics.** `context` says why it returned nothing (`no-index`, `empty`,
  `metadata-only`, `excluded` with the reasons, `no-match`) and when everything it returned is stale. New
  read-only `status` and `inspect` (read-only SQLite connection, bounded, never build or write); the
  Concierge may run them and `summary` without wider shell use.
- **Incremental bootstrap.** The fingerprint covers every discovered component's manifests, lock and
  configuration files and the discovery settings, so a changed manifest refreshes the index without a
  rebuild; `init` reports the records added, changed and removed, and the rest stay identical. A verified
  component or dependency keeps its verification through changes that keep its facts (formatting); when
  a declared value changes it becomes stale and shows the verified value. One record per id and one edge
  per (src, rel, dst).
- **One read policy, enforced by the scripts.** Claude Code's permission rules do not reach a Python
  process, so the scripts apply the project's `Read(...)` deny rules (including `//absolute` paths inside
  the project) and the user's exclusions themselves, to discovery, top-level detection, Markdown sources,
  manifest and lock extraction, hashing, the refresh fingerprint, retrieval, `inspect` and `status`. A
  bare `Read` deny stops every read of project content, top-level stack detection and `CLAUDE.md`
  included. Records indexed before a path was excluded are hidden at once and dropped at the next
  refresh; lifecycle decisions and relations about them are kept in `state.jsonl` but not applied.
- **Exclusions kept per project.** New `exclude --add/--remove` (and `init --exclude`) stores project
  exclusions in the project's runtime `config.json`, never in the project; every later refresh,
  retrieval and `workflows.py detect` applies them. The Concierge may add one the user asked for.
- **`.gitignore` in discovery.** `.gitignore` files of the folders discovery lists anyway, and
  `.git/info/exclude`, keep ignored folders and manifests out of component discovery (switch:
  `"gitignore": false`). No extra walk.
- **No discovery walk in fast mode.** The Concierge runs `K init` once per session in standard and
  strict mode and routes with `workflows.py suggest --techs` (new: reuses the known stack); in fast mode
  `suggest --no-detect`. `context --mode fast --force` uses the existing index without a refresh. One
  discovery walk per process.
- **Auto-memory.** New `memory`: a read-only evaluation of Claude Code's auto-memory for the project;
  secrets, text aimed at agents, transcripts, personal (`user`) and `reference` memories, e-mail
  addresses and paths outside the project are excluded; `--adopt` records an accepted entry as an
  unverified candidate with provenance (file and sha256). Memory files are never changed.
- **Ledger.** New optional task field `knowledge` (`add-task --knowledge PATH`, at most six project
  files, inside the project, existing when added); the review package lists each with its sha256. No
  budget changes.
- **Docs.** Operating rules (knowledge layers, untrusted knowledge, learning limits), gates.md and the
  task ledger, specialized workflows, project extensions, README (commands, limits, security, retention),
  decisions 0009 and 0010, 0001 marked as extended.
- **Tests.** Project and worktree isolation, record creation, candidate deduplication, source hashing,
  stale detection, graph and retrieval limits, conflicting identifiers, missing sources, index
  rebuilding, concurrent writes, path traversal, secret exclusion, the knowledge field on tasks, and
  that the engine starts no process and documents every command.

Known limitations in 0.5.0:

- **Fast mode** savings (`context --mode fast`, `suggest --no-detect`, one discovery walk per process)
  are verified at script level only, not measured end to end in a live Concierge session.
- **Exclusions** (`K exclude`, `Read` deny rules) are enforced by the AgentCore scripts only. Claude
  Code's own tools follow its permission rules; prose such as "do not look at legacy/" is an
  instruction, not enforcement. User and managed settings, `core.excludesFile` and `.gitignore`
  negations under an ignored folder are not read.
- **Secret and personal-data detection** uses patterns and catches common forms only. It does not
  replace the outbound review before anything is shared.
- **Bounded discovery** reads at most 400 Markdown sources and the components the bounded walk finds;
  anything beyond those limits is not indexed.
- **Knowledge stays on one machine.** The index, candidates and runtime records live in the user's
  runtime directory and are not shared or synced between machines or teammates; only knowledge
  committed to the project's own files travels with the project.
- **Penpot** remains experimental, as in 0.4.0: not verified against live Penpot MCP tool access.

Migration from 0.4.0: install the update and restart. Nothing is created in projects. Candidates from
0.2.0 and 0.4.0 are kept; the first knowledge command in a project builds its index in the runtime
directory. Running Concierge sessions continue (their tasks have no `knowledge`).

## 0.4.0

Specialized workflows and design intelligence. All four agents, the eight existing skills, the
execution modes, budgets, anti-loop rules, the clean-room Judge, gates, runtime isolation and the
read-only Judge and Observer are kept. There is no 0.3.0 release; integrations with external AI
providers and Codex are not part of this version. Design: `docs/decisions/0007` and `0008`.

- **Penpot is experimental.** The optional Penpot workflow is documented but not yet verified against
  live Penpot MCP tool access, and its approval gates have not been exercised end to end. Treat it as
  experimental and use it only on a scratch file until both are verified.

- **New skill `specialized-workflows`.** A small router and on-demand playbooks for architecture,
  backend, frontend, UX/UI design, database, QA, DevOps, security, performance and technical SEO, plus
  optional visual QA and Penpot. Each playbook has a trigger, preconditions, tools, steps, an
  acceptance-criteria template, verification, stop conditions and rollback. Short stack notes for
  Laravel and PHP, WordPress and WooCommerce, React, Vue and Inertia, Django and Python, Node.js, SQL,
  Docker, Nginx, Linux servers and CI/CD load only when detected and needed. No new agents.
- **`workflows.py`** (standard library, writes nothing): `detect` reads a fixed list of configuration
  files at the project's top level, never the whole repository, and reports project skills, rules and
  project-scope MCP server names (never values); `suggest` returns at most two playbooks (three on
  request) and only the stack notes they use; `list`; read-only design checks `contrast` (WCAG),
  `tokens` and `tokens-diff` (CSS/SCSS/LESS and JSON design tokens, Penpot and Tokens Studio sets).
- **Routing in the Concierge.** It routes before planning, reads only the printed files, prefers
  project skills and rules, takes only the template criteria the request needs, records playbooks on
  the task, and passes their paths in briefs. The Builder follows them; the Judge reads only their
  Verification section and never adds criteria. Workflows change no budget.
- **Ledger.** New task field `workflows` (`add-task --workflow`, at most three; a core playbook,
  `penpot:design-to-code|code-to-design|audit`, or `project:[skill]`). Refused: unknown playbooks, a
  Penpot task that is not risky, a Penpot design change that is not gated outbound, and (exit 2) the
  reverse Penpot direction or a second Penpot audit in one session. The review package lists the
  task's playbooks and every file in the session's new `artifacts/[ID]/` folder with its sha256.
- **Optional Penpot workflow.** Design-to-code, code-to-design and audits of one named file through the
  user's own Penpot MCP server. Only the Builder has Penpot tools (`high_level_overview`,
  `penpot_api_info`, `export_shape`, `execute_code`); `submit_feedback` and `import_image` are
  disallowed. The Judge, Observer and Concierge carry `disallowedTools: mcp__penpot__*` and keep their
  tool lists. The Observer reads every `execute_code` script; a design change is outbound, with the
  scripts as the payload the user approves. Setup and authentication: `docs/penpot-setup.md`. Nothing
  is installed or connected by the plugin.
- **Optional visual QA.** Existing screenshots, Penpot exports, the project's existing Playwright
  configuration (only when requested or required) and, in a normal session, available browser tools;
  evidence is kept apart from preferences, and nothing is installed.
- **Gates.** Changes to externally stored documents and remote actions are outbound and risky;
  general-purpose external execution tools are risky; `penpot.txt` and `remote.txt` payload formats;
  `workflows.py contrast` and `tokens-diff` are allowed Judge checks.
- **Docs.** Operating rules, project extensions (project workflows stay in the project), decision 0005
  updated, `docs/optional-integrations.md` points to the Penpot implementation.
- **Tests.** Routing, detection without a repository walk, design checks, workflow validation and
  session rules, unchanged budgets, review-package artifacts, tool separation and a scan for
  credentials and private details.

Migration from 0.2.0: install the update and restart. Sessions and ledgers from 0.2.0 continue
unchanged (their tasks have no `workflows`). Penpot needs your own setup (`docs/penpot-setup.md`); the
server must be named `penpot` for the Builder to see its tools.

## 0.2.0

Bounded, adaptive and evolving pipeline. All four agents, eight skills, security policies, approval
gates, runtime isolation and read-only roles are kept; the executor keeps its identifier (its role is
now called the Builder). Design: `docs/decisions/0001` to `0006`.

- **Execution modes.** `fast`, `standard` and `strict`, chosen by the Concierge, overridable by the
  user, recorded with `tasks.py mode`. No mode skips a gate, an approval or the Judge for a change.
  Routine plans no longer wait for the user.
- **Budgets enforced by the ledger.** Per mode: tasks per session (1/3/5), attempts per task (1/2/3),
  agent invocations per session (3/16/40) with planning, Judge and Observer sub-limits, two agents at a
  time; target durations 180/600/1200 s are advisory. New `budget.json` per session; usage is counted
  from the ledger, so splitting or renaming tasks never resets it. Defaults can be set in the runtime
  `config.json`. New commands `mode`, `budget`, `close`.
- **Invocation tracking.** Every agent call is registered with `invoke` (refused beyond a budget, for a
  terminal task, or when it would restart a step) and closed with `finish` (agent id, reported tokens,
  tool uses, duration). Late results of superseded attempts are `STALE`, repeated completions
  `DUPLICATE`; `cancel` records whether an agent was really stopped. The Concierge may use `TaskStop`
  for an obsolete agent and has no `SendMessage`, so a turn-limited agent is never resumed.
- **Anti-loop rules.** A retry needs `--hypothesis` and `--expect` (or the user's own words) and is
  refused after the same error twice, the same failing criteria twice, no change in files and check
  results, a repeated hypothesis, an Observer `STOP`, or exhausted attempts or invocations; strict mode
  needs an Observer LOOP review before a third attempt.
- **States.** New `blocked` (waits for the user's words) and `stopped` (terminal, with its reason);
  `cancelled` is now terminal; `failed`, `blocked` and `stopped` need a reason.
- **Clean-room Judge.** `evidence` now writes the whole review package: the request verbatim, the
  criteria `C1..Cn` and their hash, the go, this attempt's Observer verdicts, ledger-computed file
  changes, git facts and check output with secrets redacted, without the Builder's claims or earlier
  verdicts. The Judge gets only that, answers per criterion with BLOCKING and OPTIONAL findings and a
  `BINDING` line, and its report is recorded with the new `record-judge`. `done` needs that bound
  APPROVED (only a fast-mode task with no gate, not risky and no changed file needs none). Acceptance criteria are
  hashed when added and immutable.
- **Agent settings.** `model`, `effort` and `maxTurns`: Concierge Sonnet/medium; Builder Sonnet/medium,
  20 turns; Judge Sonnet/medium, 8 turns; Observer Haiku/low, 6 turns. The Builder reports facts
  (changed files, commands with exit codes, observations, unresolved points), no self-assessment, and
  never starts `claude` or other agent sessions. The Observer's LOOP review also covers progress, scope
  drift and budget, and may end with `OBSERVER: STOP`.
- **Project learning.** `agentcore_runtime.py learn add|list|mark` keeps learning candidates per
  project in the runtime directory; `managing-skills` reviews them in batches, knows `.claude/rules/`,
  and has a new reference for project extensions, initialisation, contributing to the core and Codex
  side by side. `inventory.py` lists rules, Codex skills and agents' `effort` and `maxTurns`.
- **Operating rules**: the core, project and runtime layers, and learning candidates.
- **Docs.** Decision records in `docs/decisions/`; `docs/optional-integrations.md` (provider-neutral
  Observer with an optional OpenAI design, Codex interoperability, Penpot workflow, security-readiness
  extension: designs only, nothing installed or called); `CONTRIBUTING.md` (maintenance and release).
- **Tests.** `tests/test_agentcore.py`: deterministic tests of budgets, anti-loop rules, states, stale
  and duplicate results, bindings, integrity, gates, isolation, learning, agent definitions and versions.

Migration from 0.1.1: install the update and restart. A Concierge session started with 0.1.1 needs
`T mode ...` before it continues; its earlier agent calls were not counted, a `cancelled` task can no
longer be reopened, and `set ID pending` needs `--hypothesis`/`--expect` or `--user`. Runtime state
and project files are unchanged.

## 0.1.1

Prepared for central distribution through GitHub, and renamed AgentCore.

- **Renamed: HITEXIS Hive Mind is now AgentCore.** Display name AgentCore; plugin identifier
  `hitexis-hive-mind` -> `agent-core`; marketplace identifier `hitexis` -> `agent-core` (install id
  `agent-core@agent-core`). Agents and skills are now `agent-core:[name]`, including the Concierge's
  `Agent(agent-core:executor, agent-core:judge, agent-core:observer)` allow-list. Ownership stays with
  HITEXIS. An installed `hitexis-hive-mind@hitexis` is not updated in place: uninstall it and install
  `agent-core@agent-core` (README, "Upgrading from hitexis-hive-mind").
- **Runtime directory renamed.** `%LOCALAPPDATA%\AgentCore` on Windows,
  `${XDG_STATE_HOME:-~/.local/state}/AgentCore` on macOS and Linux; the override is now
  `AGENTCORE_RUNTIME_DIR` (`HITEXIS_RUNTIME_DIR` is no longer used as the runtime directory). The
  shared module is `lib/agentcore_runtime.py`. State left in the earlier folder
  (`%LOCALAPPDATA%\HITEXIS\hive-mind`, `${XDG_STATE_HOME:-~/.local/state}/hitexis/hive-mind` or
  `HITEXIS_RUNTIME_DIR`) is never written, moved or deleted: `where` lists it under
  `legacy_runtime_roots`, and a new session notes it once on stderr.
- **GitHub distribution.** `.gitattributes` keeps LF endings in the repository for every OS; the
  marketplace entry carries the plugin's version.
- **Runtime state outside every project.** Concierge ledgers, snapshots, evidence, payloads and
  reviews, outbound evidence and PR texts, and quarantined downloads move from the project's
  `.local-state/` and `.quarantine/` to the user's runtime directory
  (now the AgentCore runtime directory, above). The plugin no longer writes `.gitignore`
  files, and projects need no `.gitignore` or `.git/info/exclude` entry.
- **Isolation by project, worktree and session.** New shared module (now `lib/agentcore_runtime.py`) derives a
  project key from the canonical project path (the repository's main checkout, shared by its
  worktrees), a worktree key from the checkout, and a unique session id. Scripts write only inside the
  current worktree's runtime folder and accept a ledger or `--session` only from that worktree.
- **Original request kept verbatim.** `tasks.py new --stdin` stores the user's request unchanged in
  `session.json` (`request`, `request_sha256`), together with the project and worktree paths and the
  plugin version. The go check compares against it as well.
- **Observer verdicts persisted.** New `tasks.py record-observer ID --mode safety|loop` writes the
  Observer's report verbatim to `observer/` in the session folder and records its verdict line and
  sha256 in the task. `done` on a risky task needs an intact SAFETY CLEAR for the current attempt.
  `evidence` lists every verdict and whether its report is unchanged; the Judge reads the reports.
- **Staging only from the runtime folder.** `stage` refuses a payload or review outside the current
  worktree's runtime folder.
- **`evidence.py git` and `quarantine.py fetch`** take `--session` and print the session folder; without
  it they make a new outbound or inbound session. `quarantine.py` renames auto-loading files in a
  temporary copy before anything reaches the runtime folder, and sanitizes `--name`. `scan.py --out`
  writes only inside the runtime folder.
- **`local_env.md`** moves to the project's folder in the runtime directory; one left at a project root
  is still read.
- Agents, skills and gates updated for the new locations; all four agents, eight skills, tool lists,
  approval gates and read-only roles are unchanged otherwise.
- README: installation, update and launch commands for Windows, macOS and Linux; migration from 0.1.0.

## 0.1.0

First version, tested end to end in a project.
