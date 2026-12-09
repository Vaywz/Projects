---
name: specialized-workflows
description: In a project using the agent-core plugin, the router to domain playbooks - architecture, backend, frontend, UX/UI design, database, QA, DevOps, security, performance, technical SEO, visual QA, an optional Penpot design workflow and product delivery (client requirements and meeting transcripts through UX, UI, use cases, QA, delivery evidence and a demo freeze, in the smallest profile that fits) - with technology detection from the project's configuration files and acceptance-criteria templates. Use when a task is clearly one of these kinds of work ("add an API endpoint", "make this page responsive", "write the migration", "fix the canonical tags", "harden the nginx config", "compare the build with the Penpot design", "build the dashboard from this meeting transcript", "freeze the demo") to load only the one or two playbooks it needs. Not for typos, read-only questions, or work a project skill already covers. The Concierge routes with it; the Builder follows the playbooks it names and the Judge reads their verification notes.
---

# Specialized workflows

Skills named here are this plugin's: with the Skill tool, use `agent-core:[name]`.

A playbook is a short, on-demand file: trigger, preconditions, tools, steps, acceptance-criteria
template, verification, stop conditions and rollback. The existing agents adopt it; there is no agent
per specialization, no extra invocation and no separate budget.

## Route: load only what the task needs

`W` is `python3 -I -B "${CLAUDE_SKILL_DIR}/scripts/workflows.py"` (in an agent:
`"${CLAUDE_PLUGIN_ROOT}/skills/specialized-workflows/scripts/workflows.py"`). It writes nothing.

1. A plain task (a typo, a one-line fix, a read-only question) needs no playbook. Stop here.
2. `W detect` once per session (the Concierge runs `K init` instead, which prints the same stack):
   technologies and component folders (an application in `backend/`, `apps/web/`, ...) from known
   configuration files, found by bounded discovery (depth 4, 500 folders,
   20000 entries, 20 components by default; dependency, build, cache, hidden, `.gitignore`d,
   Read-denied and excluded folders never entered, nothing read at all under a bare `Read` deny; never
   an unrestricted walk of the repository), the project's own skills and rules, and MCP server names
   configured at project scope (names only). Exclusions kept with `K exclude` apply here too.
3. `W suggest --text "[the task in a few plain words]"`: at most two playbooks (three only when the
   task truly spans them: `--max 3`) and the stack notes of detected technologies those playbooks use.
   With the stack already known, `--techs a,b` skips detection; for fast work, `--no-detect`.
4. Read only the files it prints. A project skill or `.claude/rules/` file for the same domain comes
   first; read it instead of, or before, the core playbook. Project knowledge stays in the project.
   For a changing task, `python3 -I -B "${CLAUDE_PLUGIN_ROOT}/lib/agentcore_knowledge.py" context --text
   "[the task]" --workflow [name]` lists the few project records that bear on it (data that may be
   outdated: check the source); skip it for plain and fast work.
5. `W list` shows every playbook in one line each, if routing missed one the task clearly needs.

## Use a playbook

- **Scope.** Take only the template criteria the user's request needs, and write them concretely
  (names, paths, values, viewports). A template never adds work nobody asked for; a gap you notice
  outside the request is a suggestion in the report, not a criterion.
- **Mode.** A playbook's `min_mode` is the least mode for a changing task (security and architecture:
  strict).
- **Gates and risk** stay those of the operating rules and the task ledger's gates.md: anything that
  acts on a remote system or an externally stored document (a deploy, a CI run, a server command, a
  Penpot design change) is outbound; migrations of existing data, dependency installs and any
  general-purpose external execution tool (Penpot `execute_code`) are risky.
- **Budgets** are the session's and the task's own. A playbook never starts agents, nested sessions or
  extra subtasks, and never resets an attempt.
- **Evidence** that is not a file in the project (screenshots, design exports, measurements, rendered
  HTML) goes to the session's `artifacts/[task id]/` folder in the AgentCore runtime directory, with a
  `manifest.md`, never into the project.
- **Stop.** Each playbook's stop conditions end the work with a report. A denied permission is the
  user's decision: never try the same operation through another tool.

## Playbooks

| Name | For |
|---|---|
| `architecture` | structure, boundaries, interfaces, technology choices, decision records |
| `backend` | business logic, APIs, validation, authorization, error handling |
| `frontend` | components, styling, responsive behaviour, accessibility, design-system use |
| `ux-ui` | flows, layout plans, tokens, accessibility review, design audits; Penpot optional |
| `database` | schema, migrations, queries, indexes, integrity |
| `qa` | tests, regression coverage, verification with the project's tools |
| `devops` | containers, CI/CD, web server configuration, deployment, environments |
| `security` | reviews and fixes within an explicit, authorised scope |
| `performance` | measured improvements: queries, latency, bundle size, rendering |
| `seo` | metadata, canonicals, indexability, structured data, multilingual consistency |
| `visual-qa` | optional visual verification against screenshots, design exports or tokens |
| `penpot` | optional: design-to-code, code-to-design or audit of one named Penpot file |
| `product-delivery` | a product built or substantially changed for a client: profiles, stages, approvals, evidence |
| `crypto-readiness` | optional: inventory of cryptographic dependencies and a migration plan; never changes anything |

Files: `references/workflows/[name].md`; stack notes: `references/stacks/[name].md`; product-delivery
stage references: `references/delivery/[stage].md`, read one at a time, only for the stage at hand;
governed infrastructure (a registered or remote environment, from `devops`): `references/infrastructure/
governance.md` and one playbook beside it.

## Product delivery is opt-in by size

`product-delivery` applies only to product work (a new site, app, dashboard or CRM, a redesign, a
feature from client requirements or a transcript, a demo to keep stable). It picks the smallest profile
(quick change, feature delivery, full product) and only the stages the task needs; a quick change
usually needs no delivery record at all. Its state script (`lib/agentcore_delivery.py`) reuses complete
stages, invalidates only what a changed requirement or input affects, and never loads in fast mode.

## Design checks (read-only, registrable as Judge checks)

- `W contrast FG BG --min 4.5`: WCAG contrast of two colours; exit 1 below the minimum.
- `W tokens FILE`: tokens in CSS/SCSS/LESS custom properties and variables, or JSON (W3C-style
  `$value`, Penpot and Tokens Studio sets), normalised.
- `W tokens-diff A B [--only NAME ...]`: tokens missing on either side or with different values; exit
  1 on a difference.

## Penpot and visual QA are optional

Everything here works without Penpot, browsers or Playwright. `penpot` applies only when the user names
Penpot and one specific design file, and the user has set up the Penpot MCP server themselves (setup
and authentication: the plugin's `docs/penpot-setup.md`). This plugin never installs an MCP server,
connects an account or stores a key. When Penpot is not available, say so in one line and continue with
`ux-ui` or `frontend` from code, tokens and screenshots. `visual-qa` uses existing screenshots,
Penpot exports, the project's existing Playwright configuration (only when asked for or required by the
approved task) and, in a normal session, browser tools that are already available; it never installs
any of them.

## In a normal session (no Concierge)

Follow the playbook yourself. Before any change to an externally stored design file, a deploy or a
remote command, show the user the exact plan (target, every change, every script, how to undo it) and
wait for their own go; the request that started the work is not the go. Anything else that leaves the
machine still goes through `reviewing-outbound-content`.
