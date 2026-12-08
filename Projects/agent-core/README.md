# AgentCore

AgentCore (`agent-core`, version 0.2.0) is HITEXIS's Claude Code plugin for any project: a review
before anything leaves the machine, vetting before anything comes in, one process for changing skills
and instructions (with controlled project learning), instructions instead of hooks, pull requests only
for Claude configuration repositories, and the opt-in Concierge pipeline, in which every task is
planned in a ledger, done by a Builder and checked by an independent Judge, within a fast, standard or
strict budget that the ledger enforces.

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
.claude-plugin/plugin.json          plugin manifest (name: agent-core, version 0.2.0)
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
docs/decisions/                     architecture decision records
docs/optional-integrations.md       designs for optional extensions (OpenAI Observer, Codex, Penpot, security readiness)
tests/test_agentcore.py             deterministic tests (standard library; no agents, models or network)
CONTRIBUTING.md                     maintenance, release and how projects propose core changes
```

No hooks, MCP servers, settings, output styles or CLAUDE.md are shipped. The scripts use the Python
standard library only.

## Agents

| Agent | Model, effort, turns | Tools | Role |
|---|---|---|---|
| `agent-core:concierge` | Sonnet, medium | the three agents below only, TaskStop, Skill, Read, Glob, Grep, Bash (ledger script and registered read-only checks), AskUserQuestion | main session only: chooses the mode, plans, dispatches, collects evidence, records the request, verdicts and the user's go; never implements |
| `agent-core:executor` (the Builder) | Sonnet, medium, 20 | Read, Glob, Grep, Edit, Write, Bash, PowerShell, Skill, WebFetch, WebSearch | does one task and reports facts; no agents, nested sessions, MCP connectors, publishing or messaging tools |
| `agent-core:judge` | Sonnet, medium, 8 | Read, Glob, Grep | clean-room review of the ledger's evidence package against fixed criteria; bound verdict |
| `agent-core:observer` | Haiku, low, 6 | Read, Glob, Grep | reviews risky plans (SAFETY) and failure histories (LOOP); never the final acceptance |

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

Details: `skills/managing-skills/references/project-extensions.md`, including Claude Code and Codex in
one project. Optional integrations (an OpenAI-model Observer, Codex, Penpot, security readiness) are
designs only in this version: [docs/optional-integrations.md](docs/optional-integrations.md).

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

AgentCore is published in the public repository
[Vaywz/Projects](https://github.com/Vaywz/Projects), in the folder `Projects/agent-core/`. The repository's
root `.claude-plugin/marketplace.json` is the marketplace `agent-core` and lists the plugin with
`"source": "./Projects/agent-core"`. `Projects/agent-core/.gitattributes` keeps every text file of the plugin with LF
endings in the repository, so the scripts and skills are byte-identical on Windows, macOS and Linux
checkouts. The plugin writes no runtime state into its own folder, so it needs no `.gitignore`.
Pushing the repository is outbound and goes through `reviewing-outbound-content`.

## Install

Each person runs these once; nothing is written into any project or into Claude's settings files by
hand. Two sources work the same way: the GitHub repository, or a local clone of the whole
repository (the marketplace file is at its root, not in `Projects/agent-core/`).

### Windows (PowerShell)

```powershell
# 1. Add the marketplace: the public GitHub repository ...
$source = "Vaywz/Projects"
#    ... or a local clone of the repository instead:
# $source = "D:\path	o\Projects"
claude plugin marketplace add $source

# 2. Install the plugin for your user (all projects)
claude plugin install agent-core@agent-core

# 3. Check
claude plugin list
python3 --version
```

### macOS and Linux (bash or zsh)

```bash
# 1. Add the marketplace: the public GitHub repository ...
source_ref="Vaywz/Projects"
#    ... or a local clone of the repository instead:
# source_ref="$HOME/path/to/Projects"
claude plugin marketplace add "$source_ref"

# 2. Install the plugin for your user (all projects)
claude plugin install agent-core@agent-core

# 3. Check
claude plugin list
python3 --version
```

Steps 1 and 2 can also be one command (Claude Code 2.1.275 or later):
`claude plugin install agent-core --marketplace Vaywz/Projects`.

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

## Coming from 0.1.0

0.1.0 kept state in the project's `.local-state/` and `.quarantine/` folders. 0.1.1 neither reads nor
writes them: finish or abandon those Concierge sessions before updating. The old folders ignore
themselves through their own `.gitignore`; delete them when you no longer need their evidence. Move a
`local_env.md` from a project root to the `local_env` path `agentcore_runtime.py where` prints; until
then the skills still read it at the root.

## Validate

```
claude plugin validate .claude-plugin/marketplace.json
claude plugin validate Projects/agent-core/.claude-plugin/plugin.json
claude plugin validate Projects/agent-core
```

Run from the repository root. Exit code 0 is a pass (warnings allowed); `--strict` treats warnings as errors.
The deterministic test suite (standard library only, about a minute, no agents or network):

```
python3 -B Projects/agent-core/tests/test_agentcore.py
```

## Known limitations and untested areas

What 0.2.0 was checked with: the deterministic test suite (41 tests), manifest validation, one live
Concierge run each in `fast` and `standard` mode, a check that the Judge sees only its clean-room
package, and synthetic (scripted, no live agents) `strict`-mode cases for anti-loop rules, repeated
errors, terminal states, stale results and Judge binding. Not covered:

- **`strict` mode has no live end-to-end run.** Its Observer LOOP review before a third attempt, the
  five-task and 40-invocation budgets and two agents at a time were checked only by scripted ledger
  calls.
- **Live runs covered one OS and one Claude Code version** (Windows, the version under Requirements).
  macOS and Linux paths for the runtime directory are covered by the deterministic tests only.
- **Migration of a running 0.1.1 Concierge session** (`T mode ...` before it continues) was not
  exercised live.
- **`TaskStop` and `cancel`** depend on Claude Code stopping the agent; the ledger records whether it
  did but cannot force it.
- **Model, effort and turn settings** in the agent definitions are applied by Claude Code; a version
  that ignores a field runs the agent with its own defaults, and the turn limits then do not hold.
- **Budgets count agent calls the Concierge registers** with `invoke`. They are followed by
  instruction, not enforced by a hook: an agent call that skips `invoke` is not counted.
- **Reported tokens and durations** come from what an agent returns; they are recorded, not measured.
- **Target durations** per mode are advisory and never stop a task.
- **Project learning** (`learn add|list|mark`) and the `managing-skills` batch review were not run
  live in a real project.
- **Optional integrations** (OpenAI Observer, Codex, Penpot, security readiness) are designs only;
  nothing in `docs/optional-integrations.md` is implemented or tested.
- **Secret redaction** in Judge evidence uses patterns; a secret in an unusual format can get through.
  Outbound review is still required before anything leaves the machine.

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
[decision 0006](docs/decisions/0006-ideas-from-crypto-readiness-kit.md). The configuration's inbound
records stay with that configuration; this plugin carries none.
