# Project extensions, initialisation and contributing to the core

## Contents
- Layers
- Where project knowledge goes
- Initialising a project
- Keeping knowledge current
- Proposing a change to the core
- Claude Code and Codex in one project

## Layers

| Layer | Where | Changes through |
|---|---|---|
| Core (this plugin) | Claude's plugin cache, read-only | the core's maintenance workflow and a versioned release (the plugin's CONTRIBUTING.md) |
| Project extensions | the project's `CLAUDE.md` and `.claude/` | `managing-skills` in that project |
| Runtime | the user's AgentCore runtime directory: learning candidates, the knowledge index and profile, session state | the plugin's scripts |

A plugin update replaces only the core. Project extensions and runtime state are never touched by it
(a new plugin version rebuilds the derived knowledge index on its next use; candidates and lifecycle
decisions are kept). The knowledge layers in detail: [knowledge-engine.md](knowledge-engine.md).

## Where project knowledge goes

Use Claude Code's own locations and create only what is needed:

- `CLAUDE.md`: a few lines every session needs (the AgentCore line below, the project's build and test
  commands, its hard rules). Keep it short: it loads every time.
- `.claude/rules/[topic].md`: a rule for part of the code base; `paths` frontmatter loads it only when
  Claude works on matching files.
- `.claude/skills/[name]/SKILL.md`: a repeatable workflow with its own trigger. Its detail goes in
  files beside it that the skill links to: `references/` (facts, conventions), `playbooks/` (ordered
  steps with triggers, checks and a way back), `templates/` (a document to fill in). They load only
  when the skill needs them.
- `.claude/agents/[name].md`: isolated work with its own tools. Rarely needed: the core's agents cover
  most work.
- A project workflow (how this project does backend, deploys, SEO...): a project skill with its
  playbook beside it, never a copy of a core playbook and never in the plugin's folder. The core's
  `specialized-workflows` router lists project skills and rules and the Concierge uses them first; a
  ledger task names one as `--workflow project:[skill]`.
- Decision records (`docs/decisions/NNNN-[slug].md`, or wherever the project already keeps them): why
  a lasting choice was made, its context and consequences. Only when the project wants them.

Every new skill, agent or command gets its `own` record in `.claude/inbound-records/` with provenance.
Nothing personal goes into the project (that is `local_env.md` in the runtime directory), and nothing
from another client or project goes in at all.

## Initialising a project

1. Install the plugin (README, "Install") and start Claude in the project.
2. Ask: "initialise AgentCore for this project". Through `managing-skills`:
   - run `K init` ([knowledge-engine.md](knowledge-engine.md), "Initialising a project"): a profile and
     index in the runtime directory, nothing in the project; then `inventory.py` when a change follows;
   - propose the AgentCore line for `CLAUDE.md` (README, "Make the rules always-on in a project"), and
     the project's own build and test commands if they are missing; the index does not need a
     `CLAUDE.md`, so add or create it only with the user's go;
   - create nothing else yet. Skills, rules and references come when real work shows they are needed.
3. Commit the change as the project usually does (outbound review before any push).

## Keeping knowledge current

- During work, sessions record learning candidates; they never edit skills on the side.
- Now and then (or when the user asks "what have we learned?"), review the candidates in one batch
  (SKILL.md, "Learning candidates"; `K proposals`).
- When a skill misfires, overlaps another or is outdated, fix that skill rather than adding a new one.
  `K stale` and `K check` find outdated references, duplicates and possible contradictions.
- Retire what is no longer used: delete the folder and its record together, and `K mark` it archived.

## Proposing a change to the core

A project never edits the installed plugin and never pushes to its repository. When a project-level
improvement would help every project:

1. Write the idea in general terms: no client, project, host or person names, no paths, no secrets, no
   code or text owned by the client. `K core-draft --slug [name]` checks it for those and keeps it in
   the runtime directory (`[runtime]/projects/[key]/core-proposals/[date]-[slug].md`), never in the
   project.
2. Run `reviewing-outbound-content` on it (audience: the plugin's maintainers) and get the user's go.
3. Send it the way the maintainers asked (an issue or a pull request to the core repository, the
   plugin's CONTRIBUTING.md). The project's own extension stays as it is until a released core version
   covers it; then retire it through `managing-skills`.

## Claude Code and Codex in one project

Claude Code reads `CLAUDE.md` and `.claude/skills/`; OpenAI Codex reads `AGENTS.md` (root down to the
working folder) and `.agents/skills/`. Both use the same `SKILL.md` format (name, description, body,
supporting files). To avoid two diverging copies:

- Keep shared project facts in `AGENTS.md` and import it from `CLAUDE.md` with a line `@AGENTS.md`,
  keeping only Claude-specific lines (the AgentCore line) in `CLAUDE.md`.
- Keep detailed shared knowledge (references, playbooks, templates) in one provider-neutral place the
  project chooses, and let each tool's skill link to it instead of copying it.
- Do not maintain the same skill in both `.claude/skills/` and `.agents/skills/`. If both tools need
  it, choose one as the source and say in the other place where it lives.

Check each tool's current documentation before relying on these details; both change often.
