# AgentCore

AgentCore (`agent-core`, version 0.4.0) is HITEXIS's Claude Code plugin for any project: a review
before anything leaves the machine, vetting before anything comes in, one process for changing skills
and instructions (with controlled project learning), instructions instead of hooks, pull requests only
for Claude configuration repositories, the opt-in Concierge pipeline, in which every task is planned
in a ledger, done by a Builder and checked by an independent Judge, within a fast, standard or strict
budget that the ledger enforces, and on-demand specialized workflows (backend, frontend, UX/UI, DevOps,
SEO and more, with optional visual QA and Penpot) that load only when a task needs them.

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
.claude-plugin/plugin.json          plugin manifest (name: agent-core, version 0.4.0)
.claude-plugin/marketplace.json     marketplace "agent-core", listing this folder as its plugin
.gitattributes                      LF line endings in the repository, for every OS
agents/                             concierge, executor, judge, observer
lib/agentcore_runtime.py            the AgentCore runtime directory: locations, isolation, sessions
skills/operating-rules/             the standing rules (a plugin cannot ship a CLAUDE.md)
skills/reviewing-outbound-content/  outbound review and go/no-go (references, scripts/evidence.py)
skills/humanizing-outbound-writing/ last edit on text other people read (references)
skills/pushing-configuration/       pushes of Claude configuration repositories (references, scripts/push_facts.py)
skills/vetting-inbound-skills/      quarantine and vetting of outside content (references, scripts/quarantine.py, scan.py)
skills/managing-skills/             every change to skills, agents, hooks and CLAUDE.md (references, scripts/inventory.py)
skills/deciding-on-hooks/           hook requests: instructions first; a hook asks, never blocks
skills/task-ledger/                 the Concierge's ledger, budgets and gates (references/gates.md, scripts/tasks.py)
skills/specialized-workflows/       router, playbooks (references/workflows/), stack notes (references/stacks/), scripts/workflows.py
docs/decisions/                     architecture decision records
docs/penpot-setup.md                optional Penpot MCP setup and authentication (the user's own)
docs/optional-integrations.md       designs for optional extensions (OpenAI Observer, Codex, security readiness); Penpot pointer
tests/test_agentcore.py             deterministic tests (standard library; no agents, models or network)
CONTRIBUTING.md                     maintenance, release and how projects propose core changes
```

No hooks, MCP servers, settings, output styles or CLAUDE.md are shipped. The scripts use the Python
standard library only.

## Agents

| Agent | Model, effort, turns | Tools | Role |
|---|---|---|---|
| `agent-core:concierge` | Sonnet, medium | the three agents below only, TaskStop, Skill, Read, Glob, Grep, Bash (ledger script and registered read-only checks), AskUserQuestion | main session only: chooses the mode, plans, dispatches, collects evidence, records the request, verdicts and the user's go; never implements |
| `agent-core:executor` (the Builder) | Sonnet, medium, 20 | Read, Glob, Grep, Edit, Write, Bash, PowerShell, Skill, WebFetch, WebSearch; four Penpot tools when the user has connected Penpot (`submit_feedback`, `import_image` disallowed) | does one task, following the playbooks its brief names, and reports facts; no agents, nested sessions, other MCP connectors, publishing or messaging tools |
| `agent-core:judge` | Sonnet, medium, 8 | Read, Glob, Grep (`mcp__penpot__*` disallowed) | clean-room review of the ledger's evidence package, including design and screenshot artifacts, against fixed criteria; bound verdict |
| `agent-core:observer` | Haiku, low, 6 | Read, Glob, Grep (`mcp__penpot__*` disallowed) | reviews risky plans (SAFETY), including every Penpot script, and failure histories (LOOP); never the final acceptance |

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
"strict"). No mode skips a gate, an approval or the Judge for a change.

| | fast | standard | strict |
|---|---|---|---|
| For | small read-only questions, one-file changes | ordinary development and bug fixes | security, architecture, complex migrations, hard-to-undo work |
| Flow | one task; Judge for any change | Builder, then Judge; Observer for risky tasks | plan, Observer SAFETY, Builder, evidence, Judge for every changing task |
| Tasks per session | 1 | 3 | 5 |
| Attempts per task | 1 | 2 | 3 (the third after an Observer LOOP review) |
| Agent invocations per session | 3 | 16 | 40 |
| Planning / Judge / Observer invocations | 0 / 1 / 0 | 6 / 6 / 4 | 15 / 15 / 20 |
| Agents at once | 2 | 2 | 2 |
| Target duration | 180 s | 600 s | 1200 s |

What is enforced, and how:

| Kind | What | By |
|---|---|---|
| Hard | tasks, attempts, invocations (every role, resumed or replacement agents included), sub-limits, concurrency, terminal states, retry stop rules, no restart of a step, stale and duplicate results, the Judge's binding, immutable criteria, gates | the ledger script, which refuses the command |
| Hard | agent turns (`maxTurns` 20 / 8 / 6) | Claude Code |
| Observed | elapsed time, attempts, rejections, stale results; tokens and tool uses as reported by each agent | recorded in the ledger (`T budget`); the ledger cannot measure tokens itself |
| Advisory | target duration | reported only: nothing stops a running agent on time |
| Instruction | calling `invoke` before every agent, foreground dispatch, stopping obsolete agents | the Concierge's instructions; verdicts from uncounted agents are refused by the ledger |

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

How a task is routed: `workflows.py detect` reads a fixed list of configuration files at the project's
top level (composer.json, package.json, manage.py, pyproject.toml, Dockerfile, compose files, CI files,
migration folders and similar; never the whole repository); `workflows.py suggest` picks at most two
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

## Projects: initialisation and learning

The plugin is the stable core; what a project learns stays in that project
([decision 0001](docs/decisions/0001-stable-core-and-project-layers.md)).

1. **Initialise**: in the project, ask "initialise AgentCore for this project". Through
   `managing-skills` this adds the AgentCore line to `CLAUDE.md` (below) and nothing else until real
   work shows a need.
2. **Work**: sessions record learning candidates (a repeated correction, a workflow that worked, a
   recurring bug, a missing or outdated instruction) in the runtime directory, never in the project:
   `python3 -I -B "[plugin folder]/lib/agentcore_runtime.py" learn list` shows them.
3. **Review in batches**: ask "what have we learned?". `managing-skills` proposes the few that are
   worth keeping, improving existing skills, rules (`.claude/rules/`) or `CLAUDE.md` before adding new
   ones, applies the ones you accept with a provenance record, and closes the rest.
4. **Core improvements**: a change that would help every project is written in general terms, reviewed
   as outbound, and proposed to the maintainers ([CONTRIBUTING.md](CONTRIBUTING.md)). Nothing is
   promoted automatically.

Details: `skills/managing-skills/references/project-extensions.md`. Penpot is an optional workflow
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
projects/[project key]/worktrees/[worktree key]/sessions/[session id]/
    session.json      the user's original request verbatim, project and worktree paths, plugin version
    tasks.jsonl  snapshots/  evidence/  observer/  payloads/  reviews/  outbound/  quarantine/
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

Keep `--add-dir` before `--agent` (it takes several values). Always use the full agent name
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
The deterministic test suite (standard library only, about a minute, no agents or network):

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
