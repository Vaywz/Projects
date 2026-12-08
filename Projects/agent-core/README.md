# AgentCore

AgentCore (`agent-core`, version 0.1.1) is HITEXIS's Claude Code plugin for any project: a review
before anything leaves the machine, vetting before anything comes in, one process for changing skills
and instructions, instructions instead of hooks, pull requests only for Claude configuration
repositories, and the opt-in Concierge pipeline, in which every task is planned in a ledger, done by
an Executor and checked by a Judge.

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
.claude-plugin/plugin.json          plugin manifest (name: agent-core, version 0.1.1)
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
skills/task-ledger/                 the Concierge's ledger and gates (references/gates.md, scripts/tasks.py)
```

No hooks, MCP servers, settings, output styles or CLAUDE.md are shipped. The scripts use the Python
standard library only.

## Agents

| Agent | Tools | Role |
|---|---|---|
| `agent-core:concierge` | the three agents below only, Skill, Read, Glob, Grep, Bash (ledger script and registered read-only checks), AskUserQuestion | main session only: plans, dispatches, records the user's request, the Observer's verdicts and the user's go |
| `agent-core:executor` | Read, Glob, Grep, Edit, Write, Bash, PowerShell, Skill, WebFetch, WebSearch | does one task; no agents, MCP connectors, publishing or messaging tools |
| `agent-core:judge` | Read, Glob, Grep | checks a finished task from the files, the ledger's evidence and the recorded Observer verdicts |
| `agent-core:observer` | Read, Glob, Grep | reviews risky plans and breaks retry loops; its reports are recorded word for word |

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
# $source = "D:\path\to\Projects"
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

Then restart Claude Code (running sessions keep the old version). For a local-clone marketplace,
run `git pull` in the clone first. Runtime state in the AgentCore runtime
directory is kept across updates.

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
$plugin = "D:\path\to\Projects\Projects\agent-core"
claude --plugin-dir $plugin --add-dir $state --agent agent-core:concierge
```

```bash
plugin="$HOME/path/to/Projects/Projects/agent-core"
claude --plugin-dir "$plugin" --add-dir "$state" --agent agent-core:concierge
```

Do not load a folder with `--plugin-dir` while the same plugin is installed from the marketplace.

### First launch: check these

1. The session starts as `agent-core:concierge`.
2. Give it a small goal. On its first dispatch it starts `agent-core:executor`. If it reports that it
   cannot start that agent, the `Agent(...)` entry in `agents/concierge.md` did not match the
   plugin's agent names: stop and tell the plugin's maintainers. Do not widen it to plain `Agent`.
3. The ledger path it prints is in the AgentCore runtime directory, and its `session.json` holds your
   request word for word.
4. `git status` in the project shows nothing from the plugin: no `.local-state/`, no `.quarantine/`,
   no change to `.gitignore`.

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
words. The configuration's inbound records stay with that configuration; this plugin carries none.
