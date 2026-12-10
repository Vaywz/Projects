# Task ledger: full reference

The complete command table, the runtime layout, every task field and the notes for sessions from earlier
versions. The Concierge works from `SKILL.md`; read this file only when it does not answer a question
(a rarely used command, a field, an old session). Nothing here relaxes a rule in `SKILL.md`, gates.md
or quality.md.

## Runtime layout

All runtime state lives in the user's AgentCore runtime directory, outside every working repository, so
a project never needs a `.gitignore` or `.git/info/exclude` entry for it:

| OS | Runtime directory (override: an absolute `AGENTCORE_RUNTIME_DIR`) |
|---|---|
| Windows | `%LOCALAPPDATA%\AgentCore` |
| macOS, Linux | `${XDG_STATE_HOME:-~/.local/state}/AgentCore` |

Inside it, state is isolated by project, worktree and session:
`projects/[project key]/worktrees/[worktree key]/sessions/[session id]/`. The project key comes from
the canonical project path (the repository's main checkout, shared by all its worktrees; without
git, the folder the command runs in), the worktree key from the checkout the session runs in, and the
session id is unique (`[date]-[time]-[8 hex digits]`). `new` makes a session folder with
`session.json` (the user's original request verbatim in `request`, its sha256, the project and
worktree paths, the plugin version) and an empty `tasks.jsonl`, and prints the ledger's absolute path.
Every other command accepts only a ledger of the worktree it runs in; the script refuses to write
anywhere else: not in the project, not under a `.claude` folder, not in the plugin's folder.
`python3 -I -B "${CLAUDE_PLUGIN_ROOT}/lib/agentcore_runtime.py" where` prints the folders for the current
project and worktree, writing nothing.

## Commands (with what each writes)

| Command | Does | Writes |
|---|---|---|
| `new --stdin` | starts a session with the user's original request read verbatim from stdin (a quoted heredoc); prints its ledger path | session folder, `session.json`, `tasks.jsonl` |
| `new --goal TEXT` | the same with the request as one argument (for scripts; agents use `--stdin`) | the same |
| `sessions` | this worktree's sessions: ledger path, creation time, mode, goal and counts by status | nothing |
| `mode fast\|light\|standard\|strict [--reason R] [--user QUOTE] [--limit KEY=N]` | sets the execution mode and its limits; before the first dispatch freely, afterwards only stricter, `--limit` only before | `budget.json` |
| `budget` | hard limits with usage and what is left, observed metrics, advisory targets | nothing |
| `close --reason R` | ends the session: no further task, dispatch, retry or invocation | `budget.json` |
| `add-task ID --title T --instructions I --accept A [--accept A] [--file P] [--depends-on ID] [--check CMD] [--constraints C] [--gate G] [--risky] [--agent NAME] [--workflow W] [--knowledge PATH]` | appends one task within the mode's task cap and records the sha256 of its acceptance criteria; G is outbound, inbound or setup; W a playbook; PATH a project knowledge source (Tasks) | ledger |
| `add -` (JSON on stdin) or `add JSON` | appends tasks, all or nothing; for scripts, not agents | ledger |
| `validate` | `OK`, or every problem (exit 1), including acceptance criteria changed after they were recorded | nothing |
| `ready` | pending tasks whose dependencies are done, as JSON (none once the session is closed) | nothing |
| `show ID` | the task as JSON: attempts, history, invocations, failures, retries, evidence, verdicts, payload, approval | nothing |
| `summary` | goal, mode, counts by status, awaiting a go, blocked and stopped tasks with their reasons | nothing |
| `set ID STATUS [--result TEXT] [--hypothesis H --expect E] [--user QUOTE]` | a legal transition (States, Retries) | ledger, snapshot |
| `invoke ID --role planner\|executor\|observer\|judge\|devops` | checks budgets, state and the no-restart rules, then records an active invocation and prints its id | ledger |
| `finish INV --status completed\|max_turns\|failed [--agent-id X] [--tokens N] [--tool-uses N] [--duration-ms N]` | records the end; `STALE` or `DUPLICATE` (exit 3) means the result is ignored | ledger |
| `cancel INV --stopped yes\|no [--note T]` | marks an invocation cancelled; with `no`, its late result will be STALE | ledger |
| `record-observer ID --mode safety\|loop` (report on stdin) | writes the Observer's report verbatim to `observer/`, records its verdict (CLEAR, BLOCK; LOOP or STOP) and sha256; needs a finished Observer invocation | ledger, the report |
| `record-judge ID` (report on stdin) | checks the `BINDING` line and one line per criterion, writes the report to `judge/`, records the verdict and the failing criteria; needs a finished Judge invocation on that evidence | ledger, the report |
| `stage ID --payload PATH --review FILE` | gated task, dispatched -> awaiting_go; both must be inside this worktree's runtime folder | ledger |
| `show-review ID` | prints the whole review, the payload path and its hash prefix, and records that it was shown | ledger |
| `approve ID --go TEXT --sha PREFIX` | awaiting_go -> approved (Gotchas) | ledger |
| `verify-go ID [--send]` | `GO VERIFIED` (exit 0) or `NO VALID GO` (exit 1), with the hashes and the go; `--send` refuses a used or 24-hour-old go | `--send`: the go's use (single-use) |
| `add-check ID --command CMD` | registers a read-only check | ledger |
| `checks ID` | each registered check with the exact line to run from the project root and its output file | the evidence folder |
| `evidence ID` | writes the Judge's review package `evidence/[ID]/evidence-[attempt].md` (with the task's playbooks, the hashes of its knowledge sources and of its `artifacts/[ID]/` files) and records its sha256 and progress fingerprint; refused while the Builder is still active | the package, ledger |
| `hash PATH` | the sha256 `stage` would record, with each file's line | nothing |
| `intent add --source user\|concierge\|builder --kind K (--stdin\|--text T) [--task ID] [--message-id X] [--source-at T]` | records what the user said (verbatim), what the Concierge inferred or what the Builder discovered | `intent.jsonl` |
| `intent show [--task ID] [--json]` | the original request and those records, labelled by source | nothing |
| `brief ID` | the task's revision, criteria, verification profile and budget, and the user's statements verbatim (for the Builder and Observer) | nothing |
| `revise ID --intent U# --accept A [--accept A] [--instructions I] [--reason R]` | a new requirement revision from the user's recorded words; supersedes the attempt in flight | ledger |
| `record-builder ID` (report on stdin) | keeps the Builder's report as stage 2 material for the Judge | ledger, `builder/` |
| `arbitrate ID` (record on stdin) | the Review Arbitration after the second rejection | ledger |
| `audit` | deterministic orchestration checks; `AUDIT: CONSISTENT` (exit 0) or findings (exit 1) | nothing |

`add-task` also takes `--verify none|targeted|tdd|strict` with `--verify-reason R` (the authority for
tests), `--intent U#` (the user's words a task comes from), `--revises ID` (a follow-up of done work)
`--delivery DID:STAGE` (a product-delivery stage; not in fast mode: specialized-workflows,
`product-delivery`) and `--infra RECORD` (an infrastructure registry record; not in fast mode, strict for
staging, production and unknown environments: specialized-workflows, `references/infrastructure/governance.md`);
`invoke --role devops` starts the read-only DevOps agent for such a task (or a devops or crypto-readiness
task) while it is dispatched, once per attempt, within the planning budget;
`invoke` takes `--review orchestration` for the Observer; `record-observer` takes `--mode orchestration`.
What they mean and when to use them: [quality.md](quality.md).

## Task fields

Required: `id`, `title`, `instructions`, `acceptance` (measurable criteria, non-empty); `status` is
set by the script. Optional: `agent`, `depends_on`, `files`, `checks` (read-only check commands),
`constraints`, `risky` (true/false), `gate` (`outbound`, `inbound` or `setup`), `workflows` (at most
three playbooks of `specialized-workflows`: a core name, `penpot:design-to-code|code-to-design|audit`, or
`project:[skill]` for a skill in the project's `.claude/skills/`). Workflows change no budget. The
ledger refuses an unknown playbook, a `penpot:` task that is not risky, a `penpot:code-to-design` task
that is not gated outbound, and (exit 2, `STOP`) the reverse Penpot direction or a second Penpot audit
in the same session. `knowledge` lists at most six project knowledge sources the brief relies on (paths
relative to the project, inside it, existing when the task is added; from `agentcore_knowledge.py
context`); the review package lists each with its current sha256 or `missing`, and they change no
budget. `verify` is the task's verification profile (`none` when not given and no check is
registered, otherwise `targeted`), `verify_reason` its authority, `intent` the intent records it comes
from, `revises` the done task a follow-up changes, `delivery` (since 0.7.0) the product delivery, stage
and approved requirements revision the task was planned on (`brief` names the delivery's handoff,
`evidence` adds its facts, `audit` reports a newer revision or a mismatched freeze), `infra` (since 0.8.0)
the infrastructure record, its environment and hash (`evidence` adds an "Infrastructure" section with the
task's operations, Sentinel results and journal integrity; `audit` reports a changed record, a stale or
invalid approval or a broken journal). The script keeps
`criteria_sha256`, `attempts`, `result`, `updated`, `payload`, `review`, `shown`, `approval`,
`observer` (one record per Observer report), `invocations` (id, role, attempt, status, start and end,
agent id, reported usage, stale), `evidence_records` (path, sha256, progress fingerprint), `judge`
(verdict, bound criteria and evidence hashes, per-criterion results, failing criteria, report path and
sha256), `failures` and `retries` (fingerprints and hypotheses), `stop_reason` and `history`; since 0.6.0 also
`revision` and `revisions` (earlier criteria and instructions, kept), `bindings` (per attempt: revision,
criteria hash, the last intent record known at dispatch, profile), `superseded` (attempts a revision
cut short), `arbitrations`, `builder_reports`, `loop_stops` and `follow_up`. Judge records carry the
revision, structured findings with stable ids and any stage 2 material read.
Session-level state is in `budget.json` next to the ledger: mode, limits, mode history and the closing
record.

## States (complete)

- `pending` -> `dispatched` (uses an attempt), `cancelled`, `blocked`, `stopped`
- `dispatched` -> `done`, `failed`, `pending`, `awaiting_go` (only through `stage`), `blocked`, `stopped`
- `awaiting_go` -> `approved` (only through `approve`), `pending`, `failed`, `cancelled`, `blocked`, `stopped`
- `approved` -> `done` (only while the go still verifies), `failed`, `pending`, `stopped`
- `failed` -> `pending` (a retry), `escalated`, `cancelled`, `blocked`, `stopped`; `dispatched` only
  through `arbitrate` (REVIEW_AGAIN), which also moves it to `stopped` or `blocked`
- `escalated` -> `pending`, `cancelled`, `stopped` (kept for sessions from 0.1.x)
- `blocked` -> `pending` (only with `--user`), `cancelled`, `stopped`
- `done`, `cancelled`, `stopped`: terminal, never restarted.
- `revise` moves any other state back to `pending` (a go and an attempt in flight become void).

`failed`, `blocked` and `stopped` need `--result` (the reason). `done` needs, besides a verified go
(gated) and an intact SAFETY CLEAR (risky), the Judge's APPROVED for the current attempt bound to the
current criteria and evidence; only a fast-mode task with no gate, not risky and no file changed since
dispatch is done without one. Going back to `pending` clears the payload, review, shown record and approval.
When the attempts are used up the task can only be stopped or cancelled; a further attempt is a new
task the user asks for, within the session's task cap.

## Sessions from earlier versions

- **State stays out of the project.** It lives in the user's AgentCore runtime directory, per project,
  worktree and session. A ledger works only from the worktree that made it: continue a session from
  the same checkout. Without git, the folder the session started in is the project, so start the
  Concierge from the project's top folder.
- **Sessions from 0.6.0 and 0.7.0** continue unchanged: their tasks have no `delivery` or `infra` field
  and their review packages no "Product delivery" or "Infrastructure" section.
- **Sessions from 0.2.0, 0.4.0 and 0.5.0** continue unchanged: their tasks are on revision 1 with no
  verification profile (treated as before), they have no `intent.jsonl` (the original request in
  `session.json` is U0), and earlier Judge reports without `FINDING:` lines stay valid. Nothing is
  rewritten on upgrade; a closed session is never modified.
- **Sessions from 0.1.1** have no `budget.json`: run `T mode ...` first (any mode; limits cannot be
  set by flag once work was dispatched). Their usage counts start from what 0.2.0 records, and a
  `cancelled` task is now terminal.
- **Sessions from 0.1.0** lived in the project's `.local-state/concierge/sessions/`. This version does
  not read or write there; finish or abandon those sessions, and the user may delete the old
  `.local-state/` and `.quarantine/` folders themselves.
