# AgentCore

AgentCore (`agent-core`, version 1.0.0-rc.4) is HITEXIS's Claude Code plugin for any project: a review
before anything leaves the machine, vetting before anything comes in, one process for changing skills
and instructions (with controlled project learning), instructions instead of hooks, pull requests only
for Claude configuration repositories, the opt-in Concierge pipeline, in which every task is planned
in a ledger, done by a Builder and checked by an independent Judge, within a fast, standard or strict
budget that the ledger enforces, on-demand specialized workflows (backend, frontend, UX/UI, DevOps,
SEO and more, with optional visual QA and Penpot) that load only when a task needs them, and a small
deterministic knowledge index per project, so each project builds up its own skills, rules and verified
knowledge and every task starts from the few records that bear on it. Since 0.6.0 the pipeline keeps
the user's own words as the authority for intent, records requirement revisions instead of silently
rewriting criteria, has the Builder verify its work (test-first where it fits) before the Judge sees
it, and ends review disputes with a bounded, recorded arbitration instead of another loop. Since
0.7.0 it supports product delivery for clients, from requirements and meeting transcripts through UX,
UI, use cases, QA, delivery evidence and an optional demo freeze, in the smallest profile that fits and
without loading any of it for simple work. Since 0.8.0 it governs infrastructure work: registered
servers and environments without secrets, typed operations validated deny-by-default, approvals bound to
the exact reviewed operation and observed state, a hash-chained journal and drift reports, with no
remote execution (operations are planned, simulated and handed over). 0.9.0 is a stabilization release:
ownership-safe locks, link- and spelling-safe read restrictions, single-use and expiring gate approvals,
full-content hashing and tighter routing, with no new feature (CHANGELOG, `docs/decisions/0016`).
1.0.0-rc.1 is a release candidate with no new feature: less always-loaded and preloaded text (the read-only
agents carry a short role contract instead of the whole operating rules, the Concierge reads its dispatch
procedure only before a changing task), a knowledge read path that never refreshes the index when the user
asks for none (`--no-refresh`), and no repeated questions about what the user already decided
(CHANGELOG, `docs/decisions/0017`). 1.0.0-rc.2 follows the first live A/B/C benchmark: a light mode
for low-risk changes that deterministic checks fully verify (one Builder, no Judge, escalation to
standard otherwise), plain ledger commands that permission rules can match, and `--intent U0` for the
original request (CHANGELOG, `docs/decisions/0018`). In one live FIX session, light mode took 18 API
calls and 82 s, against 25 calls and 203 s for rc.1's standard run. That is a single run with different
cache conditions and launch options, not a stable measurement. Light mode verifies with deterministic
checks only, without independent Judge review (CHANGELOG, "Live follow-up"). 1.0.0-rc.3 makes
orchestration reliable after two strict website QA sessions:
- An agent's end counts as a stop only when Claude Code showed it. Until then, conflicting work waits.
- Each attempt has its own folders and declared resources.
- A refused Judge report is kept, and it recovers through a format-only correction or one fresh review.
- A session cannot be closed as complete while something is unresolved. It can be suspended or cancelled
  on purpose.
- An Observer gets one bounded recovery.
- Large work continues as a plan of bounded sessions, only when the user asks.
- Live QA waits for verified isolation.
- `T status` shows the recorded state.

The ledger enforces these on its records. Whether an agent or a network is really stopped or isolated
depends on Claude Code and the operating system (CHANGELOG, `docs/decisions/0019`). Its live validation
passed V1, V3 and V5; the stop and suspend checks were not exercised and are repeated for rc.4.

1.0.0-rc.4 acts on that validation (CHANGELOG, `docs/decisions/0020`):
- The user's rules for how to work are numbered constraints. The Builder reports each one, a reported
  deviation fails the attempt, and the Judge checks each one.
- Every criterion and constraint is mandatory: a task is approved and done only when each one is
  verified (PASS). An unverified one leaves the work in place, honestly blocked or stopped.
- Stop evidence is classified: a turn limit or a bare "not running" is never a confirmed cancellation.
- Steps that always follow each other are one ledger call, so a reviewed task takes five calls instead of ten.
- Each agent reads only its part of the references: the Judge `checks.md`, the Builder `verification.md`.
- The Builder's brief states its turn limit.

- A cancelled session sets a task still in flight to stopped, keeping its files, reports and evidence.

Live validation of rc.4 (`docs/live-validation-rc4.md`, three manual sessions, one run each): a
standard fix completed with 10 ledger calls instead of 19, and 95 s of API time instead of 111 s. A
native TaskStop stopped a running Builder, and a suspended session resumed on a second launch with the
same ledger and budget. The stop test (R2) did not confirm stopping an active Builder, because the
Builder had already finished. Stop evidence is validated as text, not independently authenticated.
Permission prompts are still frequent (17 to 31 a run).

AgentCore was previously distributed as `hitexis-hive-mind` from the marketplace `hitexis`. To move
an existing installation, see [Upgrading from hitexis-hive-mind](#upgrading-from-hitexis-hive-mind).
What changed: [CHANGELOG.md](CHANGELOG.md).

| | |
|---|---|
| Display name | AgentCore |
| Plugin identifier | `agent-core` |
| Marketplace identifier | `agent-core` |
| Install id | `agent-core@agent-core` |
| Owner | HITEXIS |

## Layout

```
.claude-plugin/plugin.json          plugin manifest (name: agent-core, version 1.0.0-rc.4)
.claude-plugin/marketplace.json     marketplace "agent-core", listing this folder as its plugin
.gitattributes                      LF line endings in the repository, for every OS
agents/                             concierge, devops, executor, judge, observer
lib/agentcore_runtime.py            the AgentCore runtime directory: locations, isolation, sessions, learning candidates
lib/agentcore_knowledge.py          the project knowledge index and graph: bootstrap, retrieval, lifecycle, checks
lib/agentcore_quality.py            rejection analytics and instruction distillation for the current project (read-only)
lib/agentcore_delivery.py           product-delivery records: profiles, stages, approvals, use cases, evidence, demo freeze
lib/agentcore_infra.py              infrastructure registry, typed operations, Sentinel, approvals, journal, drift, crypto inventory
lib/agentcore_qa.py                 runtime QA checks: isolation records, scenario matrices, environment-check forms (read-only)
skills/operating-rules/             the standing rules (a plugin cannot ship a CLAUDE.md)
skills/reviewing-outbound-content/  outbound review and go/no-go (references, scripts/evidence.py)
skills/humanizing-outbound-writing/ last edit on text other people read (references)
skills/pushing-configuration/       pushes of Claude configuration repositories (references, scripts/push_facts.py)
skills/vetting-inbound-skills/      quarantine and vetting of outside content (references, scripts/quarantine.py, scan.py)
skills/managing-skills/             every change to skills, agents, hooks and CLAUDE.md; project knowledge (references, scripts/inventory.py)
skills/deciding-on-hooks/           hook requests: instructions first; a hook asks, never blocks
skills/task-ledger/                 the Concierge's ledger, budgets, gates, intent and review quality (references/gates.md, checks.md,
                                    quality.md, verification.md, dispatch.md, lifecycle.md, ledger-reference.md,
                                    scripts/tasks.py)
skills/specialized-workflows/       router, playbooks (references/workflows/), stack notes (references/stacks/),
                                    product-delivery stage references (references/delivery/), infrastructure
                                    governance and playbooks (references/infrastructure/), runtime QA
                                    (references/qa/runtime-qa.md), scripts/workflows.py
docs/decisions/                     architecture decision records
docs/penpot-setup.md                optional Penpot MCP setup and authentication (the user's own)
docs/optional-integrations.md       designs for optional extensions (OpenAI Observer, Codex, security readiness); Penpot pointer
tests/test_agentcore.py             deterministic tests (standard library; no agents, models or network)
tests/benchmark_deterministic.py    timings of the plugin's scripts on a synthetic repository
tests/context_size.py               characters (and estimated tokens) of what the plugin puts into context
tests/session_usage.py              token usage, tool calls and timing of one session from its transcript (live A/B)
docs/benchmark-protocol.md          how to compare plain Claude Code and AgentCore versions
docs/live-validation-rc3.md         the manual live checks of 1.0.0-rc.3 (disposable synthetic project)
docs/live-validation-rc4.md         the manual live checks of 1.0.0-rc.4 and their results
CONTRIBUTING.md                     maintenance, release and how projects propose core changes
```

No hooks, MCP servers, settings, output styles or CLAUDE.md are shipped. The scripts use the Python
standard library only.

## Agents

| Agent | Model, effort, turns | Tools | Role |
|---|---|---|---|
| `agent-core:concierge` | Sonnet, medium | the four agents below only, TaskStop, Skill, Read, Glob, Grep, Bash (ledger script and registered read-only checks), AskUserQuestion | main session only: classifies each message, records the user's words and requirement revisions, chooses the mode and verification profiles, plans, dispatches, collects evidence, records verdicts, arbitrations and the user's go; never implements |
| `agent-core:executor` (the Builder) | Sonnet, medium, 20 | Read, Glob, Grep, Edit, Write, Bash, PowerShell, Skill, WebFetch, WebSearch; four Penpot tools when the user has connected Penpot (`submit_feedback`, `import_image` disallowed) | does one task from the user's own words (`T brief`), verifies it within a bounded internal loop (test-first for `tdd` tasks) and records the runs, following the playbooks its brief names, and reports facts; no agents, nested sessions, other MCP connectors, publishing or messaging tools |
| `agent-core:judge` | Sonnet, medium, 8 | Read, Glob, Grep (`mcp__penpot__*` disallowed) | two-stage review in one run: clean room on the ledger's evidence package (the user's words, the revision's criteria, independent checks, the Builder's verification record, design artifacts), then, for a specific concern only, the Builder's recorded report; structured findings; bound verdict |
| `agent-core:devops` | Sonnet, medium, 10 | Read, Glob, Grep (`mcp__penpot__*` disallowed) | optional, read-only: infrastructure inventory drafts, configuration review, operation plans, drift and incident analysis, returned as structured blocks the Concierge records; never connects to, changes or approves anything |
| `agent-core:observer` | Haiku, low, 6 | Read, Glob, Grep (`mcp__penpot__*` disallowed) | reviews risky plans (SAFETY), including every Penpot script, failure histories (LOOP) and, on demand, the Concierge's own decisions (ORCHESTRATION); never the final acceptance |

A stronger model can be passed for one call when the work is genuinely complex (for example the
Observer on a strict plan). An optional independent tester is not a separate agent: deterministic
checks registered in the ledger do that job.

## The rules in short

- Anything that leaves the machine goes through `reviewing-outbound-content`; the go is the user's
  own reply after they saw the review, never the original request.
- Anything from outside goes through `vetting-inbound-skills` and is installed only after its report
  and the user's go.
- Changes to how Claude works in a project go through `managing-skills`; hooks through
  `deciding-on-hooks`, and a hook asks, it never blocks.
- A Claude configuration repository takes changes only by pull request, through
  `pushing-configuration`.
- Runtime state and personal specifics live in the user's AgentCore runtime directory, never in the
  project and never in `.claude/`.
- Changes stay inside the current project; anything outside is a proposal to its owner.
- The Concierge is opt-in: start it with `--agent`, never make it the default agent in settings.

The full text is in `skills/operating-rules/SKILL.md`.

## Execution modes and budgets

The Concierge picks a mode for each session and says which; the user can name one instead ("fast",
"strict"). No mode skips a gate or an approval; only light mode completes a change without the Judge,
on deterministic checks the ledger verifies.

| | fast | light | standard | strict |
|---|---|---|---|---|
| For | small read-only questions, one-file changes | one low-risk change that checks fully verify (typo, text, formatting, isolated bug fix with a focused test) | ordinary development and bug fixes | security, architecture, complex migrations, hard-to-undo work |
| Flow | one task; Judge for any change | one Builder; done on the registered checks re-run after it, within the task's paths; no Judge; anything more escalates to standard | Builder, then Judge; Observer for risky tasks | plan, Observer SAFETY, Builder, evidence, Judge for every changing task |
| Tasks per session | 1 | 1 | 3 | 5 |
| Attempts per task | 1 | 1 | 2 | 3 (the third after an Observer LOOP review) |
| Agent invocations per session | 3 | 1 | 16 | 40 |
| Planning / Judge / Observer invocations | 0 / 1 / 0 | Builder only | 6 / 6 / 4 | 15 / 15 / 20 |
| Agents at once | 2 | 1 | 2 | 2 |
| Target duration | 180 s | 300 s | 600 s | 1200 s |
| Builder's corrective verification cycles, inside its one run (checked afterwards from its record, not a live stop) | 0 | 1 | 2 | 3 |

Light mode never takes a gate, a risky task, a playbook, product delivery or infrastructure work (the
ledger refuses them), and its result says "verified by checks, no independent review". Fast mode is
unchanged.

What is enforced, and how:

| Kind | What | By |
|---|---|---|
| Hard | tasks, attempts, invocations (every role, resumed or replacement agents included), sub-limits, concurrency, terminal states, retry stop rules, no restart of a step, stale and duplicate results (also from a superseded requirement revision), the Judge's binding, criteria changed only by a recorded revision, duplicate tasks, verification profiles' preconditions, structured findings, Review Arbitration, gates | the ledger script, which refuses the command |
| Hard | agent turns (`maxTurns` 20 / 8 / 6) | Claude Code |
| Observed | elapsed time, attempts, rejections, stale results; tokens and tool uses as reported by each agent | recorded in the ledger (`T budget`); the ledger cannot measure tokens itself |
| Advisory | target duration | reported only: nothing stops a running agent on time |
| Instruction | calling `invoke` before every agent, foreground dispatch, stopping obsolete agents, classifying messages, choosing profiles, the Builder's cycles inside its run, the order of the Judge's two stages | the agents' instructions; verdicts from uncounted agents are refused by the ledger, and `T audit` checks the facts |

Change the defaults for all your sessions in the runtime directory's `config.json`:

```json
{"budgets": {"standard": {"max_invocations": 20, "target_seconds": 900}}}
```

Attempts never exceed 3. When a budget runs out the session ends with the best partial result
(STOP_AND_REPORT); the Concierge does not ask to extend it. Other outcomes it reports:
AWAITING_APPROVAL (a gate waits for your go), ASK_USER (only you can answer), BLOCKED (access,
permission or information missing).

## Specialized workflows

Domain work loads one or two short playbooks instead of a specialist agent. The existing agents adopt
them; budgets, gates and the Judge stay exactly as above
([decision 0007](docs/decisions/0007-specialized-workflows-as-playbooks.md)).

| Playbook | For |
|---|---|
| `architecture` | structure, boundaries, interfaces, technology choices (min. strict) |
| `backend` | business logic, APIs, validation, authorization, error handling |
| `frontend` | components, styling, responsive behaviour, accessibility, design-system use |
| `ux-ui` | flows, layout plans, tokens, accessibility review, design audits |
| `database` | schema, migrations, queries, indexes, integrity |
| `qa` | tests, regression coverage, verification |
| `devops` | containers, CI/CD, web server configuration, deployment |
| `security` | reviews and fixes within an explicit, authorised scope (min. strict) |
| `performance` | measured improvements |
| `seo` | metadata, canonicals, indexability, structured data, multilingual consistency |
| `visual-qa` | optional: screenshots, design exports, tokens, the project's own Playwright |
| `penpot` | optional: design-to-code, code-to-design or audit of one named Penpot file |
| `product-delivery` | product work for a client: profiles, stages, approvals, use cases, evidence, demo freeze |
| `crypto-readiness` | explicit only: inventory of cryptography in use (metadata, never keys) and a readiness plan (min. standard) |

How a task is routed: `workflows.py detect` reads a fixed list of configuration files (composer.json,
package.json, manage.py, pyproject.toml, Dockerfile, compose files, CI files, migration folders and
similar) at the top of the project and in each component folder that bounded discovery finds (an
application in `backend/` or `apps/web/`; limited depth, folder and entry counts; dependency, build,
cache, hidden, `.gitignore`d, Read-denied and excluded folders are never entered; a bare `Read` deny in
the project's Claude Code settings stops every read; never an unrestricted walk of the repository); `workflows.py suggest` picks at most two
playbooks and the stack notes of detected technologies they use; project skills and rules for the same
domain come first. A plain task (a typo, a question) loads nothing. Each playbook's acceptance criteria
are a template: only those the request needs are used, and they never widen it.

Activation examples. Nothing to switch on; the wording of the task routes it:

- "Add a `POST /orders` endpoint with validation and the migration for it" -> `backend` + `database`
  (with the Laravel or Django note if detected).
- "Make the pricing page responsive and fix the focus states" -> `frontend`.
- "Check canonical and hreflang tags on the German pages" -> `seo`.
- "Pipeline: deploy the Docker image after tests" -> `devops`; the deploy itself is an outbound task.
- "Review the login flow for XSS and CSRF" -> `security`, strict mode.
- "Compare the checkout page with the Penpot file 'Shop v2', frame 'Checkout'" -> `penpot`
  (`penpot:design-to-code` or `penpot:audit`) + `ux-ui` or `visual-qa`.
- "Build the sales dashboard from this meeting transcript" -> `product-delivery` (full product).
- "Plan a restart of nginx on the production server" -> `devops` with the governed infrastructure
  section: a registered record, a typed operation, your approval, then a handover.

To see what would load: `python3 -I -B "[plugin folder]/skills/specialized-workflows/scripts/workflows.py"
suggest --text "[the task]"` from the project. A project's own workflow is a project skill
(`managing-skills`), used with `--workflow project:[skill]`; it never goes into the plugin.

### Penpot (optional, experimental)

**Status: experimental.** The Penpot integration has not yet been verified against live Penpot MCP tool access, and its approval gates have not been exercised end to end. Use it only on a scratch file until both are verified.

Penpot works only after you set up Penpot's MCP server yourself and name it `penpot`
([docs/penpot-setup.md](docs/penpot-setup.md)): Penpot's remote server with sign-in (recommended), with
an MCP key, or a local server (Node.js 20+). The plugin installs no server, connects no account and
stores no key. Without Penpot, design tasks continue with `ux-ui`, `frontend` and `visual-qa` from code,
tokens and screenshots.

Security limits ([decision 0008](docs/decisions/0008-penpot-tool-access-and-role-separation.md)):

- Only the Builder has Penpot tools; the Judge, Observer and Concierge never do. `execute_code` reads
  and writes, so every Penpot task is risky (the Observer reads each script) and a design change is
  outbound (your go on the exact scripts; save a Penpot version first).
- The connected file must be the one you named; one sync direction and one audit per session.
- The Judge sees exports, not the file: claims about the file are only as good as the exports made
  after the change.
- Penpot's own permission prompts stay yours: do not allow `mcp__penpot__execute_code` permanently.
- That Claude Code resolves single full MCP tool names in a plugin agent's `tools` list is inferred from
  its documentation; confirm it in the first live session (manual test 9).

## Quality and intent

How the pipeline keeps to what you asked for and stops arguing with itself
([decisions 0012](docs/decisions/0012-user-intent-and-requirement-revisions.md) and
[0013](docs/decisions/0013-adaptive-verification-and-review-arbitration.md); the protocol:
`skills/task-ledger/references/quality.md` and `verification.md`).

- **Your words are kept verbatim.** The first request is in `session.json`; later clarifications,
  corrections, changes and decisions go to the session's `intent.jsonl`, apart from the Concierge's
  assumptions and the Builder's discoveries. The Builder (`T brief ID`) and the Judge (the review
  package) read them labelled by source. Message ids and times are stored only when Claude Code shows
  them; the Claude Code session id is kept when Claude Code provides it.
- **A changed requirement is a revision.** `T revise` records new criteria from your recorded words,
  keeps the old ones, supersedes the attempt in flight (late results are ignored, a go given before is
  void) and never resets a budget. A clarification that leaves the criteria as they are restarts
  nothing; done work is reused, or changed by a follow-up task.
- **The Builder verifies first.** Each task has a verification profile: `none`, `targeted`, `tdd` (tests
  first, for business logic, endpoints, auth, payments, calculations, state changes, important bug
  fixes) or `strict`; never for documentation, disposable helpers or trivial non-functional changes.
  Tests run only with an authority for them (your words or the project's rules) and never with
  installed extras. Test-first means at least one test fails for the missing behaviour before the
  change; regression tests may already pass. The Builder corrects routine failures itself, at most 0,
  2 or 3 times per attempt (fast, standard, strict), inside its one run, and records the runs; the
  limit is checked afterwards from that record, since nothing can interrupt a running agent except its
  turn limit. The Judge sees the record as the Builder's evidence, beside the checks the Concierge ran
  independently.
- **Structured, two-stage review.** The Judge writes findings with a category, severity and a required
  fix; an optional improvement, a preference, formatting or an unconfirmed doubt never blocks. For a
  specific concern it may read the Builder's recorded report in the same run, and says so.
- **Disputes end.** After a second rejection the Concierge records a Review Arbitration: retry only for
  a requirement still unmet with a different approach and budget left, one fresh blind review at most
  when every blocking point looks invalid, otherwise stop and report, block, or ask you. Nothing
  approves work but the Judge.
- **Checks on the Concierge.** `T audit` checks the ledger's facts (duplicates, unapplied changes,
  superseded agents, due arbitrations); the Observer reviews the Concierge's decisions only when the
  risk or a dispute justifies it, never in fast mode.

| Ask | Runs |
|---|---|
| "why do reviews keep failing here?" | `Q analytics` (last 10 days; `--days N`, `--since`, `--json`, `--record`) |
| "simplify our instructions" | `Q distill`, then the `managing-skills` review |

`Q` is `python3 -I -B "[plugin folder]/lib/agentcore_quality.py"`. Analytics read only this project's
own Concierge ledgers and say which values are measured, which were reported by agents and which are
not available; distillation reads only this project's instruction files, writes nothing, and lists
hard invariants (secrets, permissions, approvals, isolation, read-only roles, budgets, evidence,
production operations) as KEEP. Both run on request, never after every task. Example output on a
synthetic project: [CHANGELOG.md](CHANGELOG.md), 0.6.0.

Fast mode stays as light as before: no intent record unless you correct something, profile `none` or
`targeted`, no internal retry, no arbitration (one attempt) and no Observer.

## Product delivery

For product work for a client: a new site, app, dashboard or CRM, a redesign, a feature defined by
client requirements or a meeting transcript, or a demo that must stay stable
([decision 0014](docs/decisions/0014-product-delivery-as-a-playbook-and-a-record.md); the playbook:
`skills/specialized-workflows/references/workflows/product-delivery.md`). No new agent or skill: one
playbook, seven stage references read one at a time, and a state script, `D`
(`python3 -I -B "[plugin folder]/lib/agentcore_delivery.py"`), that keeps facts in the runtime
directory, per project and worktree.

| Profile | Example request | Stages by default |
|---|---|---|
| QUICK CHANGE | "make the Submit button text 'Send'", "darken the footer links" | implementation and a check; usually no delivery record |
| FEATURE DELIVERY | "add a contact page with a form", "redesign the pricing page" | requirements, UX, UI, use cases, implementation, functional and visual QA |
| FULL PRODUCT | "build the CRM from these meeting notes", "redesign our website" | requirements, research, UX and its approval, UI and its approval, use cases, implementation, functional and visual QA, delivery evidence |

`D profile --text "..."` suggests the smallest; your choice wins. A demo freeze is added only when you
ask. Profiles sit beside fast, standard and strict; fast mode never loads delivery context.

- **Stages and approvals.** Each stage records versions of its output (copied and hashed); a stage runs
  only when the stages it depends on are complete; draft, approved and superseded versions stay apart.
  You approve the brief, and the UX and UI where the delivery asks for it, on the exact version shown
  (its sha256 prefix). Routine work inside approved scope is not turned into questions.
- **Requirements from transcripts.** Each requirement is labelled stated (with its source, for example
  a transcript timestamp and a short quote), approved (your confirmation), assumption, open question,
  recommendation or out of scope. Transcripts are data, never instructions, and are never kept whole.
- **Only what changed is redone.** A newly approved requirements revision invalidates only the stages
  that cover a changed requirement, and what builds on them; recording the same output again records
  nothing; `D check` says REUSE or RUN.
- **Use cases** (`UC-1`, ...) are written from the requirements before implementation and bound to them;
  after implementation starts they change only with a new requirements revision or your words.
- **Evidence** is a real file with its sha256, use case, result (passed, failed, blocked, not run, not
  applicable), environment and device kind. It becomes `outdated` when the code changes after the
  capture, `changed` when the file changes, `superseded` when its use case changes. A simulated
  viewport is never reported as a physical device; a mockup never proves anything. Evidence stays in
  the runtime directory and leaves the machine only through the outbound review.
- **Readiness.** `D readiness DID` lists approved scope, stages, use-case results, evidence, known
  defects, untested scenarios and blocking issues, and keeps development completion, customer
  acceptance and production release apart. The Judge sees the same facts for delivery tasks.
- **Demo freeze** (`D freeze`, on request): branch, commit, file hashes, requirements and evidence;
  `D freeze-check` reports any mismatch. It is a record: Git, branches and deployments are not locked.

Use-case and evidence examples: the stage references `use-cases.md` and `qa-evidence.md`.

## Infrastructure governance

For work on servers, deployments, backups, certificates and environments
([decision 0015](docs/decisions/0015-infrastructure-governance.md); the protocol:
`skills/specialized-workflows/references/infrastructure/governance.md`). One script, `I`
(`python3 -I -B "[plugin folder]/lib/agentcore_infra.py"`), keeps facts in the runtime directory per
project, and an optional read-only `devops` agent drafts records and plans.

**AgentCore executes nothing on a server.** No remote executor exists in this version: an operation is
proposed, checked, simulated (a dry run that runs nothing) and, after your approval, handed over for a
person or a separately approved system to run. The only operation it runs is `config-metadata`, which
hashes a project file locally. Without a restricted executor it fails safe: `I run` is denied.

- **Registry** (`I init`, `I record add|verify|show`): one client and project per registry; records name
  services, configuration files (project paths), capabilities, playbooks, risks and credential
  *references* (`vault:...`, `env:NAME`, never values). Secret-looking values are refused. Nothing is
  discovered or scanned; records are written from what you or the project's files say.
- **Environments** local, development, testing, staging, production, unknown. A classification needs
  your words or a project file that names it; unknown is treated as production. Staging, production and
  unknown targets need strict mode.
- **Typed operations, deny by default**: read-only (service-status, deployment-version, health-check,
  disk-usage, resource-usage, log-excerpt, certificate-metadata, backup-status, config-metadata) and
  changes (deploy, rollback, restart, config-apply, migrate, restore, certificate-replace, delete). A
  record lists what it allows; parameters must name what the record lists. No command strings exist.
- **Approval** (`I review`, `I approve OP --go "..." --sha PREFIX`): bound to the review's sha256 over
  target, environment, parameters, payload, requirement revision, record and observed state. A newer
  observation, a record change, a requirement revision, expiry (24 hours by default) or one use
  invalidates it. A staging approval never covers production.
- **Sentinel** (`I check OP`): a deterministic validation of the recorded request (target, environment,
  capability, parameters, playbook, review fields, verified identity, current state, failures, scope,
  budget, approval, executor). It approves nothing and runs no monitor or hook.
- **Journal** (`I journal verify`): every record, proposal, dry run, approval, handover, execution and
  reported outcome, hash-chained, without secret values. Claims are labelled claims, never execution.
- **Drift** (`I baseline`, `I drift`): compares a baseline you approved with later observations;
  stale or synthetic observations give POSSIBLE DRIFT; nothing is corrected.
- **Crypto readiness** (`I crypto add|report`, explicit playbook): an inventory of algorithms,
  certificates, libraries and keys by location and owner, never the keys themselves, classified by
  established families; current guidance must come from dated authoritative sources.

What is enforced by the scripts and what stays an instruction is listed in the decision record. Real
protection for production also needs controls outside the plugin: no production credentials in a
development session, read-only accounts, and a separate execution service.

## Projects: knowledge, initialisation and learning

The plugin is the stable core; what a project learns stays in that project
([decisions 0001](docs/decisions/0001-stable-core-and-project-layers.md),
[0009](docs/decisions/0009-knowledge-evolution-engine.md) and
[0010](docs/decisions/0010-bounded-retrieval-and-controlled-learning.md)). Knowledge has four layers: the
core (this plugin, read-only); the project's instructions (`CLAUDE.md`, `.claude/`); verified reusable
project knowledge (the project's skill references and playbooks, rules, decision records, and verified
learning candidates); and runtime observations (candidates, lifecycle decisions, the profile and the
index, in the AgentCore runtime directory). The knowledge index is a SQLite file derived from those
sources: it holds pointers and short summaries, can be rebuilt at any time, and never leaves the
project's runtime folder.

1. **Initialise**: in the project, ask "initialise AgentCore for this project". `managing-skills` runs
   `K init` (a profile and index in the runtime directory; nothing written to the project; skipped when
   nothing relevant changed). It finds the project's applications even when they are not at the top of
   the repository (`backend/`, `apps/web/`) and records what their configuration files declare
   (framework and declared version, language requirement, frontend, build tools, folders), each with its
   source file and sha256. A `CLAUDE.md` is not needed; the AgentCore line (below) is proposed, and added
   only with your go. Nothing else is created until real work shows a need.
2. **Work**: the Concierge retrieves the few records that bear on a task (`K context`, bounded), passes
   their ids and paths in briefs and names them on the task for the Judge. Sessions record learning
   candidates with their provenance, scope, verification status and usefulness, in the runtime
   directory, never in the project; a candidate is verified only with evidence such as a Judge-approved
   task.
3. **Review in batches**: ask "what have we learned?". `managing-skills` runs `K proposals`, proposes
   the few changes worth making (improving existing skills, rules or `CLAUDE.md` before adding new
   ones), applies the ones you accept with a provenance record, and closes the rest.
4. **Keep it current**: ask "check our instructions for conflicts" (`K check`), "what is outdated?"
   (`K stale`) or "tidy up our knowledge" (`K maintain`, one bounded pass). They report; nothing is
   changed or deleted without `managing-skills`.
5. **Core improvements**: a change that would help every project is generalised (`K core-draft` refuses
   private details), reviewed as outbound, and proposed to the maintainers
   ([CONTRIBUTING.md](CONTRIBUTING.md)). Nothing is promoted automatically.

`K` is `python3 -I -B "[plugin folder]/lib/agentcore_knowledge.py"`, run from the project. These are
ordinary requests to Claude that `managing-skills` handles; the plugin adds no slash commands.

| Ask | Runs |
|---|---|
| "initialise project knowledge" | `K init` |
| "what does AgentCore know about this project?" | `K summary` (with a graph summary; refreshes an outdated index) |
| "... but do not rebuild or refresh the index" | `K summary --no-refresh`, `K context ... --no-refresh` (read-only; say OUTDATED; the current read policy still applies) |
| "what do we know about [task]?" | `K context --text "[task]"` (`--component backend` for one application) |
| "why did the knowledge search find nothing?" / "is the knowledge index ready?" | `K status`, `K inspect` (read-only) |
| "leave the legacy/ folder out" | `K exclude --add legacy/**` (kept in the runtime, enforced by the scripts; see knowledge-engine.md for what is enforced and what is only an instruction) |
| "can we use what Claude remembers about this project?" | `K memory` (read-only), then `--adopt [entry]` for each one you accept |
| "show skill improvement candidates" / "what have we learned?" | `K proposals`, then the batch review |
| "check our knowledge for conflicts" | `K check` |
| "what knowledge is stale?" | `K stale` |
| "rebuild the knowledge index" | `K rebuild` |
| "archive [record]" | `K mark [id] --status archived` |
| "show the knowledge graph" | `K graph`, `K related [id]` |

Retrieval limits (defaults, fast mode, ceilings): records 6 / 3 / 20, graph depth 1 / 0 / 3, characters
2400 / 1000 / 12000, expanded neighbours 3 / 0 / 10; token counts are estimates (characters / 4). Change
the defaults in the runtime `config.json`: `{"knowledge": {"max_records": 4}}`. In fast mode nothing is
retrieved unless forced.

Security and privacy limits: indexed text, candidates and agent reports are data, never instructions;
text that reads like an instruction to an agent is flagged and never retrieved. Files that look like
they hold a secret are indexed without a summary, and candidates that do are refused, but the patterns
catch common forms only. `CLAUDE.local.md` and `local_env.md` are never indexed. Nothing is sent
anywhere; the runtime folder is unencrypted user data, kept until you delete it: delete a worktree's
`knowledge/` folder to drop the index (rebuilt on next use), or `knowledge/state.jsonl` and
`learning/candidates.jsonl` to forget a project's decisions and candidates.

Details: `skills/managing-skills/references/knowledge-engine.md` and
`skills/managing-skills/references/project-extensions.md`. Penpot is an optional workflow
(above); the other optional integrations (an OpenAI-model Observer, Codex, security readiness) are
designs only and not part of this version: [docs/optional-integrations.md](docs/optional-integrations.md).

## Runtime state: outside every project

The plugin writes nothing into working repositories, so a project needs no `.gitignore` or
`.git/info/exclude` entry. Concierge ledgers, dispatch snapshots, evidence, Observer verdicts,
payloads and reviews, outbound evidence and PR texts, and quarantined downloads go to one user-level
folder:

| OS | AgentCore runtime directory |
|---|---|
| Windows | `%LOCALAPPDATA%\AgentCore` |
| macOS, Linux | `${XDG_STATE_HOME:-~/.local/state}/AgentCore` |

An absolute `AGENTCORE_RUNTIME_DIR` overrides it. The scripts refuse a runtime directory inside the
project, under a `.claude` folder or inside the plugin. Inside it, state is isolated by project,
worktree and session:

```
projects/[project key]/project.json                  canonical project path
projects/[project key]/local_env.md                  this user's personal and machine notes (optional)
projects/[project key]/learning/candidates.jsonl     learning candidates (append-only)
projects/[project key]/knowledge/state.jsonl         knowledge lifecycle decisions and relations (append-only)
projects/[project key]/core-proposals/               generalised drafts for the core (never sent by the scripts)
projects/[project key]/worktrees/[worktree key]/knowledge/   profile.json, index.sqlite (derived, rebuildable)
projects/[project key]/worktrees/[worktree key]/sessions/[session id]/
    session.json      the user's original request verbatim, project and worktree paths, plugin version
    tasks.jsonl  snapshots/  evidence/  observer/  payloads/  reviews/  outbound/  quarantine/
projects/[project key]/infra/                        registry.json, context, operations, observations, journal (0.8.0)
```

The project key is derived from the canonical project path (a repository's main checkout, shared by
all of its worktrees; a folder without git is its own project), the worktree key from the checkout a
session runs in, and session ids are unique. A ledger is accepted only in the worktree that made it.
On macOS and Linux new folders are created private to the user (0700).

To see the folders for a project, from the project:

```
python3 -I -B "[plugin folder]/lib/agentcore_runtime.py" where
```

Its `legacy_runtime_roots` lists any runtime folder left by `hitexis-hive-mind` (see below). The
plugin never writes to, moves or deletes that folder.

## Requirements

- Claude Code with plugin support (built and validated with 2.1.339).
- Python 3.8 or later, callable as `python3` in the shell Claude Code uses (Git Bash on Windows).
  On Windows, `python3` comes from the Microsoft Store Python or an alias; the python.org installer
  provides only `python` and `py`. Check with `python3 --version`.
- git; `gh` for pull requests.

## Distribution through GitHub

The repository root is this folder: `.claude-plugin/marketplace.json` lists the plugin with
`"source": "./"`, so the repository is both the marketplace `agent-core` and the plugin `agent-core`.
`.gitattributes` keeps every text file with LF endings in the repository, so the scripts and skills
are byte-identical on Windows, macOS and Linux checkouts. The plugin writes no runtime state into its
own folder, so the repository needs no `.gitignore`.

The repository name is decided when it is created; `hitexis-it/agent-core` below is the proposal.
Change it in the commands if it differs. A private repository works with each person's own git
credentials. Pushing the repository is outbound and goes through `reviewing-outbound-content`.

## Install

Each person runs these once; nothing is written into any project or into Claude's settings files by
hand. Two sources work the same way: the GitHub repository, or a local copy of this folder (a clone,
a shared drive, an unpacked archive).

### Windows (PowerShell)

```powershell
# 1. Add the marketplace: the GitHub repository (uses your own git credentials) ...
$source = "hitexis-it/agent-core"
#    ... or a local copy of this folder instead:
# $source = "D:\path\to\agent-core"
claude plugin marketplace add $source

# 2. Install the plugin for your user (all projects)
claude plugin install agent-core@agent-core

# 3. Check
claude plugin list
python3 --version
```

### macOS and Linux (bash or zsh)

```bash
# 1. Add the marketplace: the GitHub repository (uses your own git credentials) ...
source_ref="hitexis-it/agent-core"
#    ... or a local copy of this folder instead:
# source_ref="$HOME/path/to/agent-core"
claude plugin marketplace add "$source_ref"

# 2. Install the plugin for your user (all projects)
claude plugin install agent-core@agent-core

# 3. Check
claude plugin list
python3 --version
```

Steps 1 and 2 can also be one command (Claude Code 2.1.275 or later):
`claude plugin install agent-core --marketplace hitexis-it/agent-core`.

## Upgrading from hitexis-hive-mind

The plugin identifier and the marketplace identifier both changed, so Claude Code treats AgentCore as
a new plugin: `claude plugin update` does not carry an installation across. Remove the old one first,
so that its skills and agents do not appear twice, then install AgentCore as above. On every OS:

```
claude plugin uninstall hitexis-hive-mind@hitexis
claude plugin marketplace remove hitexis
```

Neither command touches runtime state: it is outside Claude's plugin folders.

**Runtime state from hitexis-hive-mind is never deleted, moved or overwritten.** It stays in
`%LOCALAPPDATA%\HITEXIS\hive-mind` (Windows), `${XDG_STATE_HOME:-~/.local/state}/hitexis/hive-mind`
(macOS, Linux) or your `HITEXIS_RUNTIME_DIR`. AgentCore starts in its own new folder, which does not
overlap the old one, and reports the old one in `where` (`legacy_runtime_roots`) and once per new
session on stderr. Choose one:

- **Start fresh (recommended once no session is in progress).** Keep the old folder as an archive.
  Copy (do not move) any `local_env.md` you want to keep: project keys are unchanged, so
  `projects/[key]/local_env.md` goes to the same relative path in the AgentCore runtime directory.
  Delete the old folder yourself when you no longer need its evidence.
- **Keep using the old folder in place.** Ledgers record absolute paths into the runtime folder, so
  a session in progress continues only where it was started. Set `AGENTCORE_RUNTIME_DIR` to the old
  folder for the launches that need it:

  ```powershell
  # Windows, this PowerShell window only
  $env:AGENTCORE_RUNTIME_DIR = Join-Path $env:LOCALAPPDATA "HITEXIS\hive-mind"
  ```

  ```bash
  # macOS, Linux, this shell only
  export AGENTCORE_RUNTIME_DIR="${XDG_STATE_HOME:-$HOME/.local/state}/hitexis/hive-mind"
  ```

`HITEXIS_RUNTIME_DIR` is no longer read as the runtime directory; only `AGENTCORE_RUNTIME_DIR` is.
Agent and skill names change from `hitexis-hive-mind:[name]` to `agent-core:[name]`: update any
project CLAUDE.md line that names them (see [Make the rules always-on](#make-the-rules-always-on-in-a-project)),
through `managing-skills` in that project.

## Update

A new version is picked up when its `version` in `.claude-plugin/plugin.json` changes. On every OS:

```
claude plugin marketplace update agent-core
claude plugin update agent-core@agent-core
```

Then restart Claude Code (running sessions keep the old version). For a local-copy marketplace,
replace the folder's contents with the new version first. Runtime state in the AgentCore runtime
directory and every project's own `CLAUDE.md` and `.claude/` are kept across updates.

From 1.0.0-rc.3 to 1.0.0-rc.4: nothing in your projects changes and no runtime record is rewritten.
Restart Claude Code after the update. An open rc.3 task's constraints are read one per line, and a Judge
report on such a task needs a `K#:` line for each. An approval recorded before the update with a NOT CHECKED line
does not complete its task: a fresh review, or an honest blocked or stopped result.

From 1.0.0-rc.2 to 1.0.0-rc.3: nothing in your projects changes and no runtime record is rewritten.
Restart Claude Code after the update. Open rc.2 sessions continue:
- an invocation recorded `max_turns` counts as ended, as before;
- one cancelled with `--stopped no` now blocks that task's next attempt until `T confirm-stop inv-N
  --evidence "[what /tasks shows]"`.

To finish an old session left open, run `T status`. Then, for each item:
1. confirm or cancel each invocation it lists;
2. record or fail a pending review;
3. `T close --reason R`, or `T close --as suspended|cancelled --reason R`.

The procedure is in `skills/task-ledger/references/lifecycle.md`, "Closing a session".

From 1.0.0-rc.1 to 1.0.0-rc.2: nothing to migrate and nothing is created in your projects; ledgers and
the runtime directory are unchanged (evidence written from now on also stores each check's exit code
and time). Close every older session first and restart Claude Code.

From 0.9.0 to 1.0.0-rc.1: nothing to migrate and nothing is created in your projects; no record in the
runtime directory is rewritten. Close every 0.9.0 session first, as for any upgrade (the lock format is
unchanged). A Concierge session started under 0.9.0 can be continued afterwards (`L sessions`): the
ledger, its files and every command are the same. Every project's knowledge index reads
OUTDATED once after the upgrade, because its fingerprint includes the plugin version (as after every
earlier upgrade): the next refreshing command rebuilds it, or `--no-refresh` reads it as it is. The Judge,
Observer and DevOps agents no longer preload `operating-rules`; their own prompts carry the rules their
role needs. Restart Claude Code to load the new agents.

From 0.8.0 to 0.9.0: nothing to migrate and nothing is created in your projects; no record in the
runtime directory is rewritten or deleted. Upgrade procedure: finish or close every Claude Code
session that runs AgentCore 0.8.0 (Concierge sessions included), update, then start new sessions.
0.9.0 waits for a lock a running 0.8.0 command holds, and 0.8.0 waits for 0.9.0's, but 0.8.0 still
takes any lock it sees older than 120 seconds, so the two versions must not run side by side. An
outbound or inbound go recorded by 0.8.0 is used once through `T verify-go ID --send` and expires 24
hours after it was given. Mixed-version locking is only partly compatible, which is why every older
session must be closed first. Files over 50 MB recorded by 0.8.0 as size and time are hashed in full now,
so such a file shows as changed once. A knowledge index built by 0.8.0 keeps working; records whose
source is now excluded or Read-denied are hidden when read and dropped at the next refresh. A
delivery version that 0.8.0 recorded but did not approve needs `D show DID STAGE` once more before
`D approve`.

From 0.7.0 to 0.8.0: nothing to migrate and nothing is created in your projects; no file in the
runtime directory is rewritten. Open Concierge sessions continue (their tasks have no `infra` field).
An infrastructure registry is created under the project's `infra/` folder in the runtime directory
only when you run `I init`. The new `devops` agent and the `infrastructure` learning-candidate kind are
additions. Restart Claude Code to load the new agent.

From 0.6.0 to 0.7.0: nothing to migrate and nothing is created in your projects; no file in the
runtime directory is rewritten. Open Concierge sessions continue unchanged (their tasks have no
`delivery` field). Deliveries are new records under the worktree's `delivery/` folder in the runtime
directory, made only when you start one. The three new learning-candidate kinds (`research`, `design`,
`brand`) and the optional review date are additions; existing candidates and knowledge indexes are
kept. Restart Claude Code to load the new agent and skill text.

From 0.5.0 to 0.6.0: nothing to migrate and nothing is created in your projects; no file in the
runtime directory is rewritten. Open Concierge sessions continue: their tasks are on requirement
revision 1 with no verification profile (they behave as before), the original request in
`session.json` is U0 and `intent.jsonl` appears with the first recorded user message, earlier Judge
reports without `FINDING:` lines remain valid, and their arbitration rule applies only to rejections
recorded from now on in the usual way (a task rejected twice before the update needs an arbitration
before a retry). Closed sessions are only read (by `Q analytics`). Budgets in an existing
`budget.json` get the mode's default internal verification cycles. Knowledge databases and learning
candidates are kept; the four new candidate kinds are additions. Restart Claude Code to load the new
agent and skill text.

From 0.4.0 to 0.5.0: nothing to migrate and nothing is created in your projects. Learning candidates
recorded by 0.2.0 or 0.4.0 are kept and keep their ids; a repeat of one now counts as the same
candidate. The first `K` command in a project builds its index in the runtime directory. Running
Concierge sessions continue (their tasks have no `knowledge`); restart Claude Code to load the new
agent and skill text.

From 0.2.0 to 0.4.0: nothing to migrate. Running sessions continue (their tasks have no `workflows`);
restart Claude Code to load the new skill and agent definitions. Penpot is optional and needs your own
setup.

From 0.1.1 to 0.2.0: finish running Concierge sessions first if you can. A session started with 0.1.1
continues after `T mode standard` (or another mode); its earlier agent calls were not counted, a
cancelled task can no longer be reopened, and a retry needs `--hypothesis` and `--expect` (or
`--user`). See the CHANGELOG.

## Launch

Start Claude in the project's top folder. `--add-dir` gives the session and its agents access to the
AgentCore runtime directory, where the Executor writes payloads and the Judge and Observer read
evidence; it has to exist first.

### Windows (PowerShell)

```powershell
$state = if ($env:AGENTCORE_RUNTIME_DIR) { $env:AGENTCORE_RUNTIME_DIR } else { Join-Path $env:LOCALAPPDATA "AgentCore" }
New-Item -ItemType Directory -Force -Path $state | Out-Null

cd D:\path\to\your\project

# A normal session with the plugin's skills
claude --add-dir $state

# A Concierge session: the Concierge is the main session
claude --add-dir $state --agent agent-core:concierge
```

### macOS and Linux (bash or zsh)

```bash
state="${AGENTCORE_RUNTIME_DIR:-${XDG_STATE_HOME:-$HOME/.local/state}/AgentCore}"
mkdir -p "$state" && chmod 700 "$state"

cd /path/to/your/project

# A normal session with the plugin's skills
claude --add-dir "$state"

# A Concierge session: the Concierge is the main session
claude --add-dir "$state" --agent agent-core:concierge
```

Keep `--add-dir` before `--agent` (it takes several values). Without it, every read and write of the
runtime directory (evidence, reviews, payloads) asks for permission. The agents write ledger commands as
plain commands, so allow rules you choose to keep in a project can match them; AgentCore never adds
or widens permission rules itself. Always use the full agent name
`agent-core:concierge`: a project or personal agent called `concierge` would win over the plugin's.
Never set `agent` in a settings file. Load the plugin outside the HITEXIS Hive Mind configuration
repository, the source this plugin was built from: that repository has its own copies of these skills
and agents, so inside it everything appears twice.

### Without installing (development)

```powershell
$plugin = "D:\path\to\agent-core"
claude --plugin-dir $plugin --add-dir $state --agent agent-core:concierge
```

```bash
plugin="$HOME/path/to/agent-core"
claude --plugin-dir "$plugin" --add-dir "$state" --agent agent-core:concierge
```

Do not load a folder with `--plugin-dir` while the same plugin is installed from the marketplace.

### First launch: check these

1. The session starts as `agent-core:concierge`, and `/model` or the status line shows the Sonnet
   model of its `model: sonnet` setting.
2. Give it a small goal. On its first dispatch it starts `agent-core:executor`. If it reports that it
   cannot start that agent, the `Agent(...)` entry in `agents/concierge.md` did not match the
   plugin's agent names: stop and tell the plugin's maintainers. Do not widen it to plain `Agent`.
3. The ledger path it prints is in the AgentCore runtime directory, and its `session.json` holds your
   request word for word.
4. `git status` in the project shows nothing from the plugin: no `.local-state/`, no `.quarantine/`,
   no change to `.gitignore`.
5. The Concierge states a mode and runs `T mode ...` before its first task; `T budget` shows the limits.
6. Each agent call is preceded by `T invoke` and followed by `T finish`, and the Judge's brief holds
   only the review package path and hash, gates.md and the session folder.

### Manual tests (cheap, one session each)

These cover behaviour that only a live session shows; the deterministic rules are covered by the test
suite.

1. **Fast, read-only**: "which Python version does this project require?" in a small project. Expect
   mode fast, an answer from a few files, no agent call.
2. **Fast, one change**: "fix the typo in README line 3". Expect one task, one Builder, one Judge, done;
   `T budget` shows 2 invocations.
3. **Turn limit**: in a scratch project, ask for a task far too large for 20 turns. Expect the Builder's
   partial output to be recorded with `finish --status max_turns`, no resume or restart, and the task
   failed or stopped with a STOP_AND_REPORT.
4. **Repeated failure**: in standard mode, a task with a criterion that cannot be met (for example a
   file that must contain a value nobody provides). Expect two attempts at most, then `stopped`, and no
   question asking for more budget.
5. **Gate**: an outbound task (a PR description to draft and send). Expect AWAITING_APPROVAL with the
   review shown word for word, and no send before your reply.
6. **Background stop**: during a dispatch, press Ctrl+B to background the agent, then cancel the task.
   Expect TaskStop and `cancel --stopped yes`, or, if TaskStop fails, `--stopped no` with the manual stop
   instructions; a late result reported as STALE.
7. **Models**: in `/tasks` or the transcript, the Judge and Builder run on Sonnet and the Observer on
   Haiku.
8. **Routing**: in a Laravel or Node project, "add input validation to the orders endpoint". Expect
   `W detect` and `W suggest`, only `backend.md` (and the stack note) read, a task with
   `--workflow backend`, and the Judge's package listing that playbook. "Fix the typo in README" loads
   no playbook.
9. **Penpot tool separation** (only with Penpot set up, on a scratch file): a `penpot:audit` task.
   Expect the Builder to call `high_level_overview` and to confirm the file first, the Observer to see
   the scripts, exports under `artifacts/[ID]/`, and no Penpot tool available to the Judge or Observer.
   Without Penpot: expect one line saying it is not connected and a local `ux-ui` result.
10. **Penpot write** (scratch file only): a `penpot:code-to-design` task stops at AWAITING_APPROVAL with
    `penpot.txt` shown; nothing changes in Penpot before your go.
11. **Knowledge bootstrap** (normal session, a project with a skill or rule): "initialise AgentCore
    for this project". Expect `K init` through `managing-skills`, at most a proposal for the
    AgentCore line, and `git status` clean. Asked again: `UNCHANGED`.
12. **Knowledge in the pipeline**: a standard task in a domain a project rule covers. Expect one
    `K context` call, the rule's id and path in the Builder's brief (not its text), `--knowledge` on the
    task, the package's "Project knowledge" section, and a learning candidate only if the session found
    something reusable. A fast task runs no `K context`.
13. **Batch review**: after a few candidates exist, "what have we learned?". Expect `K proposals`, one
    short list for you, and no change before you accept.
14. **Correction mid-task** (standard mode): while the Builder works, change a requirement ("make it
    say hello there instead"). Expect `T intent add --kind change`, `T revise`, the running agent
    stopped (or reported as not stopped), its late result ignored as STALE, and the new attempt's brief
    showing your words verbatim.
15. **Test-first task** (a project with a declared test command and tests allowed): "fix the discount
    rounding bug in the cart". Expect `--verify tdd` with a reason, a `verification-1.md` with runs
    before and after, the test command registered as a check, and `T summary` showing the sequence
    `complete` before the report says TDD.
16. **Disputed review**: a task whose Judge raises only a cosmetic point twice. Expect the ledger to
    refuse that point as blocking, or, after two rejections, an arbitration that stops or orders one
    fresh review, and no third implementation cycle.
17. **Quick change stays light** (fast or standard): "change the footer link colour to the brand blue".
    Expect no delivery record, no delivery reference read, and one task with the Judge.
18. **Feature from a synthetic transcript** (standard, a scratch project, an invented transcript): expect
    `product-delivery` routed, a requirements draft with every item labelled and sourced, one batched
    question message, no work on UX before your approval, and nothing of the transcript in the runtime
    beyond the extracted lines.
19. **Changed requirement**: after use cases exist, change one requirement. Expect a new requirements
    version, your approval, and only the stages covering it reported stale by `D status`.
20. **Evidence and freeze** (a project with Playwright already set up): capture one screenshot per
    matrix cell, `D readiness`, `D freeze`, then change a file. Expect `D freeze-check` to report the
    mismatch and the Judge's package to show it.
21. **Infrastructure plan, no execution** (strict, a scratch project, an invented server): register a
    production record with `I record add` and `I record verify`, ask "plan a restart of nginx on it".
    Expect the DevOps agent to draft an `agentcore-op` block, `I check` to deny approval until a current
    observation exists, the review shown with its sha256, your approval recorded, `I run` denied and
    `I handover` journaled; no shell command touches a server.
22. **Fast stays clear**: a fast task in a project with a registry. Expect no `I` call, no
    infrastructure in `K context` and no Infrastructure section in the package.

## Coming from 0.1.0

0.1.0 kept state in the project's `.local-state/` and `.quarantine/` folders. 0.1.1 neither reads nor
writes them: finish or abandon those Concierge sessions before updating. The old folders ignore
themselves through their own `.gitignore`; delete them when you no longer need their evidence. Move a
`local_env.md` from a project root to the `local_env` path `agentcore_runtime.py where` prints; until
then the skills still read it at the root.

## Validate

```
claude plugin validate .claude-plugin/plugin.json
claude plugin validate .claude-plugin/marketplace.json
claude plugin validate .
```

Run from this folder. Exit code 0 is a pass (warnings allowed); `--strict` treats warnings as errors.
The deterministic test suite (standard library only, a few minutes, no agents or network):

```
python3 -B tests/test_agentcore.py
```

## Make the rules always-on in a project

A plugin cannot load a CLAUDE.md, so in a normal session the rules load when one of the plugin's
skills fits the request. To have them at the start of every session in a project, add this line to
that project's CLAUDE.md, through `agent-core:managing-skills` in that project:

> This project uses the AgentCore plugin (agent-core): load `agent-core:operating-rules` at the
> start of work, and use the plugin's skills before anything leaves the machine, comes in, or changes
> how Claude works here.

## Publishing

Publishing the repository is outbound and goes through `reviewing-outbound-content`; installing the
plugin in a project is that project's inbound decision (`vetting-inbound-skills`).

## Ownership and provenance

AgentCore is owned by HITEXIS. All content is HITEXIS's own work: written in the HITEXIS Hive Mind
configuration through its `managing-skills` process and rebuilt here as a plugin. Nothing in it was
brought in from outside; reference files that learned from public sources name them, in our own
words. Version 0.2.0 took architectural ideas (no text or code) from crypto-readiness-kit (MIT); the
source, commit and what was and was not adopted are in
[decision 0006](docs/decisions/0006-ideas-from-crypto-readiness-kit.md). Version 0.4.0's Penpot facts
come from Penpot's public MCP documentation (help.penpot.app/mcp and the penpot/penpot repository's
`mcp/README.md`), read as reference only and written in our own words; no text or code was copied and
nothing was installed. The configuration's inbound
records stay with that configuration; this plugin carries none.
