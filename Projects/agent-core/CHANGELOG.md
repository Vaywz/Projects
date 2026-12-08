# Changelog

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
