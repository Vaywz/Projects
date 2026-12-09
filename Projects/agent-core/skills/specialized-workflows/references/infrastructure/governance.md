# Infrastructure governance

Read only for work that touches a registered or remote environment: servers, services, deployments,
backups, certificates, drift, incidents. Ordinary application work, and every fast task, never loads
it. `I` is `python3 -I -B "${CLAUDE_PLUGIN_ROOT}/lib/agentcore_infra.py"`, run from the project.

## What is enforced, and what is only instruction

| Control | Kind |
|---|---|
| The DevOps agent has Read, Glob and Grep only: no shell, no edits, no MCP, no web | Claude Code tool allowlist |
| Judge and Observer stay read-only (Read, Glob, Grep) | Claude Code tool allowlist |
| Typed operations only, deny by default; parameters validated against the record; no command strings | script |
| Registry: one client and project per project, no secret values, environment needs a source | script |
| Approval bound to target, environment, parameters, payload hash, revision, record and state; any change invalidates it; it expires | script |
| Sentinel checks before approval, handover and run; it approves nothing | script |
| Hash-chained journal; proposed, simulated, handed over, executed, failed and claimed kept apart | script (local, not an independent audit system) |
| `--infra` tasks refused in fast mode, strict for staging, production and unknown | ledger |
| No remote execution: remote operations are simulated or handed over | script (there is no executor) |
| The Builder and the Concierge do not use their shell on servers | instruction only: their Bash is not restricted |
| What a person or tool reports about a server is true | instruction; observations are labelled by source |

Bash permission rules are not a security boundary (Claude Code's documentation says so), and plugin
agents inherit the session's permission mode. Real protection of servers therefore lives outside
the plugin: no production credentials reachable from the development session, read-only service
accounts for diagnostics, and, for any future execution, a separate service with its own allowlist,
credentials and audit log (section "External execution boundary").

## Roles

- **Concierge**: classifies the task, picks the registered target and environment, runs `I`,
  coordinates the user's approvals, delegates, tracks budgets and evidence. Never approves.
- **Builder**: application code and repository files (provisioning, CI, configuration under version
  control); writes infrastructure requirements. Never acts on a server and never runs `I approve`.
- **DevOps** (`agent-core:devops`, optional): inventory drafts, configuration review, operation
  plans, drift and incident analysis, as text with structured blocks. Read-only by tools.
- **Judge**: checks requirements, infrastructure evidence and policy compliance; read-only.
- **Observer**: checks risk, scope, environment and orchestration; read-only. CLEAR is not approval.
- **The user** alone approves an infrastructure operation, on its review.

## Registry

`I init --client ID --project ID --user '[words]'` once per project (the runtime keeps it outside
the repository; it never moves to another project or client). `I record add --stdin` takes JSON or
the DevOps agent's ```` ```agentcore-record ```` blocks. Fields: `id`, `environment`, `kind`,
`component` (required); `name`, `provider`, `stack`, `services`, `checks`, `certificates`,
`backups`, `mounts`, `resources`, `depends_on`, `config_refs` (project paths or `remote:/path`
labels), `deploy_method`, `owner` (only when given explicitly), `capabilities` (the typed operations
this record allows), `credential_refs` (`vault:...`, `1password:...`, `env-name:...`: where a
secret lives, never its value), `playbooks`, `env_source`, `risks`, `decisions`, `retired`, `notes`.
New records are unverified; `I record verify ID --user '[words]'` confirms identity after the user
did. Nothing is discovered automatically and no machine is scanned for credentials.

## Environments

`local`, `development`, `testing`, `staging`, `production`, `unknown`. An environment other than
unknown needs `env_source: user` (with the user's words) or `config:PATH` (a project file that names
it). Unknown is treated as production: dry runs only until identified. Each record belongs to one
environment, with its own capabilities; approval for one target or environment never covers
another. Reclassifying a record needs the user's words.

## Context hierarchy

Core policies (this plugin), then company, client, project, component, environment. Shared company
or client context is used only after `I context register --layer ... --path FILE --provenance ...
--user '[words]'`: one file, never a folder, never a secret store. `I context list --component C
--environment E` prints only what applies, with a changed-since-registration flag; read only those
files, only as far as the task needs. A later layer refines practice; it never overrides a security
policy, an access restriction, a gate or Claude Code's own instruction precedence. Parent folders,
sibling repositories and other clients' projects are never read.

## Operations

`I capabilities` lists the typed operations. Read-only: service-status, deployment-version,
health-check, disk-usage, resource-usage, log-excerpt, certificate-metadata, backup-status,
config-metadata. Changes: deploy, rollback, restart, config-apply, migrate, restore,
certificate-replace, delete. A record allows only those it lists; every parameter must name
something the record lists.

Concierge: bind the task with `T add-task ... --infra RECORD`; for the DevOps agent (role `devops`)
write `I brief RECORD --ledger L --task ID` and record its blocks with `I record add --stdin`,
`I crypto add --stdin` or `I propose`.

Lifecycle: `I propose --stdin --ledger L --task ID` (one ```` ```agentcore-op ```` block) → `I check`
(Sentinel) → Observer SAFETY on the plan (strict) → `I review OP` shown to the user word for word →
`I approve OP --go '[their reply]' --sha [12]` → `I handover OP` (the user, or their own process,
carries it out) → `I report OP --by user ...` and a new `I observe` → `I drift`. `I simulate OP` is a
dry run at any point: it validates and journals, and nothing runs. `I run OP` exists only for
`config-metadata` on the local environment. `I stop OP --reason R` ends an operation.

A change request carries: target, environment, operation, params, reason, expected_effect,
affected_services, risks, preconditions, current_state, desired_state, steps, verification,
rollback, stop_conditions, playbook. The Sentinel refuses approval when a field is missing, the
environment is unknown or mismatched, the target's identity is not verified, a staging or
production change has no current non-synthetic observation, a failed operation is retried without
observing again, the task is out of scope or fast, or the budget is used.

## Approval

The approval binds the review's sha256, which covers the target, environment, operation,
parameters, payload hash, requirement revision, record hash and observed state. A change to any of
them, a newer observation, a re-verified record, a requirement revision, a stop or the expiry
(24 hours by default) invalidates it; a used approval (handed over or executed) covers nothing more.
The original request, an Observer CLEAR and a Judge APPROVED are never an approval. A go that
repeats the original request or the operation's reason is refused.

## Journal and evidence

`journal.jsonl` is append-only and hash-chained; `I journal verify` detects an edited, removed or
reordered entry. It holds sanitized parameters and metadata, never secret values or whole
configuration files. Labels: proposed, shown, approved, simulated (nothing ran), handover, executed
(AgentCore ran it), failed, claim (someone said so: unverified), observation, stopped. Observations
are labelled by source: `user`, `agent` (from repository files) or `fixture` (synthetic: proves
nothing). A local file is not an independently controlled immutable audit system.

## Drift

`I baseline REC --observation OBS --user '[words]'` approves the expected metadata; `I drift REC`
compares the latest observation: DRIFT (confirmed), POSSIBLE DRIFT (stale or synthetic observation),
MISSING, NEW, UNCHANGED. Nothing is corrected, scanned or monitored in the background.

## Stop and report

Stop with a concise partial result when the target's identity is uncertain, a permission is
denied, an approval is missing or stale, a precondition fails, the observed state differs from the
approved assumptions, verification fails, the budget is used or the work would leave the scope.
Never retry a denied operation through another tool, and never repeat a failed consequential
operation without observing the actual state again.

## External execution boundary

This release executes nothing remotely. A future executor would be a separately vetted and approved
integration: a service outside the agent's session holding its own restricted credentials, accepting
only `I`'s typed, approved operations (verifying the approval binding and journal itself), and
keeping its own audit log. Until then the system fails safe: plan, simulate, hand over.
