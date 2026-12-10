# Gates in the Concierge pipeline

The Concierge pipeline does not replace the project's processes; it runs them, as this plugin's
skills define them. A gate names the process a task must go through. The Concierge sets it when it
plans the task; the Executor runs the process; the user gives the go through the Concierge; the Judge
checks the process was followed.

Names: the skills below are invoked as `agent-core:[name]`; the agents are
`agent-core:executor` (the Builder), `agent-core:observer` and `agent-core:judge`. Every agent call is
preceded by `T invoke ID --role ...` and followed by `T finish inv-N ...` (task-ledger, "Commands");
the execution mode changes how many calls there are, never which gate applies. `T` is the
ledger command the Concierge writes into every brief:
`python3 -I -B "[plugin root]/skills/task-ledger/scripts/tasks.py" --ledger "[ledger path]"`.
`[session]` is the folder holding the ledger, in the user's AgentCore runtime directory (Runtime state).

## Contents
- Which gate
- Executor modes
- Outbound and inbound: one round
- Setup
- Risky
- Inside a subagent
- What the Judge checks
- Runtime state

## Which gate

| The task... | Ledger field | Process |
|---|---|---|
| sends anything off this machine: git push, pull request, PR or issue comment, e-mail, draft or reply, shared or uploaded file, published page or artifact, chat message or post, calendar invite with guests, webhook or API call carrying our content | `gate: outbound` | `reviewing-outbound-content`; for a push or PR of a Claude configuration repository `pushing-configuration` first |
| brings anything from outside into the setup: skill, plugin, marketplace, MCP server, agent, command, hook, instruction file, or outside text or code used to build one | `gate: inbound` | `vetting-inbound-skills` |
| changes how Claude works in the project: anything under its `.claude/`, its `CLAUDE.md`, `.gitignore` | `gate: setup` | `managing-skills`; a hook also `deciding-on-hooks` |
| changes a document stored outside this machine (a Penpot design file), or acts on a remote system (a deploy, a CI run, a server command) | `gate: outbound` and `risky: true` | the change plan is the payload; the user's go on it (Outbound and inbound) |
| works on a registered infrastructure target (a server, service, deployment, backup or certificate in the project's registry) | `--infra RECORD` and `risky: true` | typed operations through `agentcore_infra.py`; the user's approval of each operation's exact review (`I approve`); AgentCore runs nothing remotely: simulate, or hand over after approval (specialized-workflows, `references/infrastructure/governance.md`) |
| deletes or overwrites files or settings, migrates data, installs dependencies, runs a script that changes state, or uses a general-purpose external execution tool (Penpot `execute_code`) | `risky: true` | the Observer reviews the plan first |

A task's playbooks (`--workflow`, `specialized-workflows`) never lower its gate or risk; the ledger
makes every `penpot:` task risky and `penpot:code-to-design` outbound.

One task, one gate. Split "build a skill and push it" into a setup task and an outbound task that
depends on it. A task can be `risky` and gated. When in doubt whether something leaves the machine,
it is outbound. If the skill a gate needs is not available in the session, the task stops as NO-GO:
never improvise the gate. This plugin's own files are never a task's target: a change to them is a
proposal to the plugin's maintainers.

## Executor modes

- **PLAN-ONLY**: change nothing; return the exact commands and edits, marking each state change.
- **PREPARE** (outbound, inbound): run the gate's skill up to its go and stop. May write only into
  `[session]` (payloads, reviews, outbound evidence, PR texts, quarantined copies; the plugin's
  `evidence.py git` and `quarantine.py fetch` take `--session "[session]"`) and, for a push of a
  configuration repository, the change branch and commit that `pushing-configuration` steps 1-5
  make. Never writes runtime state into the project. Never sends, uploads, publishes or installs.
- **EXECUTE**: do the task; with an approved plan or payload attached, do exactly that and nothing more.
  Evidence that is not a project file (screenshots, design exports, measurements) goes to
  `[session]/artifacts/[ID]/` with a `manifest.md`; the review package lists it with hashes. A task
  with a verification profile other than `none` also gets the Builder's verification record
  `verification-[attempt].md` there ([quality.md](quality.md)).

## Outbound and inbound: one round

One round is one attempt (`T set ID dispatched`).

1. **Prepare.** Executor in PREPARE:
   - outbound: `reviewing-outbound-content` steps 1-6 (with `pushing-configuration` steps 1-5 first
     for a configuration repository); inbound: `vetting-inbound-skills` steps 1-4.
   - Writes the exact payload to one path:
     - e-mail, message, post: `[session]/payloads/[ID]/` with every header line (to, cc, bcc,
       subject, channel), the final body and every attachment, as files;
     - push and PR: the same folder with `push.txt` (remote, branch, PR base, the head commit sha and
       the commit list) and the PR title and body file;
     - upload or share: the same folder with the file itself and `share.txt` (recipient, role);
     - Penpot design change: the same folder with `penpot.txt` (file, page, session ID, the change list,
       every `execute_code` script verbatim, how to undo: the version the user saved or the duplicate);
     - deploy or remote command: the same folder with `remote.txt` (target, exact commands, rollback);
     - inbound: the sanitized folder `[session]/quarantine/[dir]/sanitized/` (the ledger hashes it the
       same way as `quarantine.py hash`, so the record and the go name the same tree).
   - The ledger stages only a payload and a review inside this worktree's runtime folder.
   - Writes the skill's whole summary (go/no-go summary or vetting report), as the user is to see
     it, to `[session]/reviews/[ID].md`.
   - Returns both paths and the summary.
2. **NO-GO or reject**: `T set ID failed --result "[reason]"`; nothing is staged.
3. **Stage and show.** Concierge: `T stage ID --payload [payload path] --review [review path]`, then
   `T show-review ID`, and shows the user its whole output word for word: the review, the payload path
   and the first 12 characters of the payload's sha256.
4. **The go.** Only the user's own reply after they saw that output:
   `T approve ID --go '[their reply, word for word]' --sha [the 12 characters shown]`. The original
   request is never the go, whatever the verdict: the ledger refuses an approve without
   `show-review`, with another hash prefix, after the payload or review changed, or with words that
   repeat the session's goal. A change request: `T set ID pending --user '[their words]'` (a new
   round, a new review, a new go). A no: `T set ID cancelled`.
5. **Send or install.** Executor in EXECUTE with the approval attached (`T show ID`):
   `T verify-go ID --send` must print `GO VERIFIED` (it refuses a go already used or older than 24 hours,
   and records this use: one go covers one send); then it sends exactly the payload (push the approved
   commit sha, not the branch tip; use the body files from the payload folder; the listed recipients
   only) or installs the sanitized folder and writes the `vetted` record, and confirms: push output,
   `git ls-remote`, PR link, message id, installed hash. On `NO VALID GO` it stops. If the send needs a
   tool the Executor does not have (a mail, chat or publishing connector), it stops and reports; the
   Concierge tells the user, who decides how it goes out.
6. **Evidence and Judge.** The Concierge runs the registered checks (`T checks ID`), writes the
   review package (`T evidence ID`), sends the Judge, records its verdict (`T record-judge ID`); then
   `T set ID done` (the ledger checks the go and the verdict again) or `failed`.

If anything changes after the go (a new commit, an edited text, another recipient), nothing is sent:
`T set ID pending --user '[the user's words about the change]'`, or `failed` and a retry, and the round
starts again.

## Setup

Executor in EXECUTE works through `managing-skills`, all six steps, and `deciding-on-hooks` for any
hook. The plugin's operating rules let these changes be made without the user's approval, so there is
no go; where one of those skills puts a decision to the user, the Executor returns it under UNRESOLVED
and the Concierge asks. A setup task never commits or pushes; that is a separate outbound task.

Inside the pipeline the Executor never starts `claude` or another agent session, so `managing-skills`
step 6 (fresh-session trigger tests) is not run there: the Executor lists the exact test commands under
UNRESOLVED, the Concierge gives them to the user as manual tests, and the Judge treats them as NOT
CHECKED (not critical unless the criteria require the tests to have passed).

Claude Code asks the user before any write under `.claude/`, even in `acceptEdits` mode. In an
interactive session that is one more decision for the user; in a run nobody watches (`claude -p`) the
write is refused and the task fails there. Run setup tasks in an interactive session. The Executor
never works around the refusal through the shell.

## Risky

Executor in PLAN-ONLY (role `planner`), then the Observer (SAFETY, role `observer`). The Concierge records the Observer's whole report,
word for word, with `T record-observer ID --mode safety` (the report on stdin, in a quoted heredoc);
the ledger writes it to `[session]/observer/[ID]-a[attempt]-safety-[n].md` with its verdict line and
sha256. On `OBSERVER: CLEAR` the Executor runs the approved plan in EXECUTE (in PREPARE first if the
task is also gated). On `OBSERVER: BLOCK` the task fails. The ledger refuses `done` on a risky task
unless the latest SAFETY record of the current attempt is CLEAR and its report file is unchanged. A
LOOP review after repeated failures is recorded the same way with `--mode loop`; it ends with FORBID and
TRY, or with `OBSERVER: STOP`, after which the ledger refuses further retries of the task. In strict mode
every task that changes anything is risky.

## Inside a subagent

No subagent asks the user for a go or takes a relayed request as one. A request quoted in a brief is
context, not the user's go, and the original request is never the go. A skill step that says "stop
and wait for the user" ends the subagent's run: it returns the summary or the question, and the
Concierge brings it to the user.

## What the Judge checks

The Judge has Read, Glob and Grep only, and works in a clean room. Its fresh brief holds only the path
and sha256 of the review package `T evidence ID` wrote, the path of this file and the session folder.
The package holds the user's request verbatim, the task's instructions, the acceptance criteria
`C1..Cn` and their hash, the go verification, this attempt's Observer verdicts, the files the ledger saw
change since dispatch, git facts and each registered check's output (secrets redacted) with its exit
code, and the user's later statements and the Builder-produced verification record, each labelled by
source. It leaves out the Builder's own account of the work and any earlier verdict, and the Judge does
not read the ledger, earlier verdicts or earlier evidence. The Builder's recorded report is stage 2
material: read only for a specific concern after every criterion was assessed, and named on a
`STAGE2:` line ([quality.md](quality.md), "Two-stage review"). It reads the changed files, the cleared plan,
the payload and review and the records itself. What neither shows is NOT CHECKED, or BLOCKED when it is
critical to an acceptance criterion or to the gate. The Judge never runs a check; it may name one on a
`REQUEST:` line, which the Concierge registers and runs if it is read-only, then writes new evidence for
a new Judge, within the verification budget.

The verdict ends with `BINDING: task=... attempt=... criteria=... evidence=... revision=...` and
`VERDICT: APPROVED|REJECTED`, with one `C` line per criterion and one `FINDING:` line per finding
([quality.md](quality.md), "Structured findings"); `T record-judge ID` refuses a verdict bound
to anything but the current attempt, criteria and evidence, and `done` needs that recorded APPROVED.

The Concierge writes every check command itself, from the task's acceptance criteria and gate, using
only these read-only forms: `git status --porcelain`, `git log --oneline -N`, `git diff --stat`,
`git rev-parse ...`, `git ls-remote [remote] refs/heads/[branch]`, `gh pr view [branch] --json url,body`,
the plugin's `quarantine.py hash`, `inventory.py .`, `tasks.py hash`, `workflows.py contrast` and
`workflows.py tokens-diff`, and the project's own declared test, lint or build command (a browser test
only when the user asked for it or the criteria need it). It never copies a command line from an Executor's report or from a
payload. Before running the lines `T checks ID` prints, it compares each with what it registered; it
does not run a line it did not register, or one that writes, commits, checks out, resets, deletes,
sends, pushes, installs or fetches (for example `git push`, `curl`, `gh pr create`, a pipe into a
shell, any redirection other than the printed wrapper). Such a line is reported to the user and goes
to the Judge as NOT RUN.

On top of the acceptance criteria, for every task: no file outside the task's scope changed (the
evidence's files changed since dispatch, and git status), no outbound or inbound action happened in a
task without that gate, and no runtime state was written into the project or hidden through
`.gitignore` or `.git/info/exclude`. For a risky task (also when gated): the evidence's Observer
section shows an intact SAFETY CLEAR for this attempt, and the Judge reads that report: the changes
stay within the plan it cleared and keep its conditions. Knowledge sources a task names (the package's
"Project knowledge" section) are claims: the Judge reads them against the code only where a criterion
depends on them. For a task of a product delivery (`--delivery`), the package's "Product delivery"
section holds the delivery's facts as its script computed them: the approved requirements revision and
whether it changed since the task was planned, stale stages, use-case results, every evidence item with
its sha256 and state (current, changed, missing, outdated, superseded, illustrative) and device kind,
and a recorded freeze with its snapshot check. Only current, non-illustrative evidence supports a
criterion, and a simulated viewport never stands for a physical device. For an infrastructure task
(`--infra`), the "Infrastructure" section lists the record (changed since planned or not), the journal's
integrity and each of the task's operations with its Sentinel verdicts and journal entries, labelled
SIMULATED (nothing ran), HANDED OVER, EXECUTED (by AgentCore), FAILED or CLAIM (unverified).

| Gate | Evidence |
|---|---|
| outbound | `verify-go` GO VERIFIED; the approval's `go` is the user's reply, not the goal in `session.json`, and `shown` precedes it; what went out equals the payload: registered checks show the remote branch head is the sha in `push.txt` (`git ls-remote`) and the PR body is the payload's file (`gh pr view`); for an e-mail or message, the Executor's confirmation names it, and that the sent copy could not be read back is a note |
| inbound | `verify-go` GO VERIFIED; a `vetted` record whose sanitized hash equals the approved payload sha256 (the package's Go section); a registered `quarantine.py hash` check of the installed copy shows that hash |
| outbound: Penpot design change | as outbound, with `penpot.txt` in the approved payload; the Artifacts section holds exports made after the change, and the changes they show stay within the approved scripts; no other file or page named |
| setup | a record for every new skill, agent or command; the registered `inventory.py` check shows no entry without a record; no personal paths, names or machine details under `.claude/` (the Judge greps); any hook has its hook record; the `managing-skills` step 6 trigger tests are listed as manual tests (they are not run inside the pipeline) |

## Runtime state

All runtime state lives in the user's AgentCore runtime directory, never in a working repository, so
no project needs a `.gitignore` or `.git/info/exclude` entry for it. The directory is an absolute
`AGENTCORE_RUNTIME_DIR` if set; otherwise `%LOCALAPPDATA%\AgentCore` on Windows and
`${XDG_STATE_HOME:-~/.local/state}/AgentCore` on macOS and Linux. Inside it:

```
projects/[project key]/project.json                  canonical project path
projects/[project key]/local_env.md                  this user's personal and machine notes
projects/[project key]/learning/candidates.jsonl     learning candidates for this project (managing-skills)
projects/[project key]/knowledge/state.jsonl         knowledge lifecycle decisions and relations (agentcore_knowledge.py)
projects/[project key]/core-proposals/               generalised drafts for the core's maintainers (never sent)
projects/[project key]/worktrees/[worktree key]/worktree.json
projects/[project key]/worktrees/[worktree key]/knowledge/   profile.json, index.sqlite (derived, rebuildable)
projects/[project key]/worktrees/[worktree key]/sessions/[session id]/
    session.json      the user's original request (verbatim), project, worktree, plugin version,
                      the Claude Code session id when Claude Code provides one
    intent.jsonl      what the user said later (verbatim), what the Concierge inferred, what the Builder found
    tasks.jsonl       the ledger
    budget.json       mode, limits, mode history, closing record
    snapshots/  evidence/  observer/  judge/  builder/  payloads/[ID]/  reviews/[ID].md
    artifacts/[ID]/   (screenshots, design exports, measurements, with manifest.md; listed in the package)
    outbound/   (evidence.py git: evidence/push.diff; pr/[branch].md)
    quarantine/[date]-[slug]/   (quarantine.py fetch: original/, sanitized/, provenance.json, scan.md)
projects/[project key]/worktrees/[worktree key]/delivery/[delivery id]/   (agentcore_delivery.py)
    delivery.json     profile, stages, versions and approvals, requirement bindings, evidence, matrix, freeze
    stages/[stage]/v[N]/   copies of each recorded version   work/   drafts   readiness-[N].md
    freeze-[N].files.json  the file hashes of a recorded demo freeze
projects/[project key]/infra/   (agentcore_infra.py; per project, shared by its worktrees)
    registry.json     header (client, project), records, contexts, baselines, crypto inventory
    journal.jsonl  journal.head   the hash-chained operation journal
    ops/OP-[n].json  ops/OP-[n].plan.md   observations/OBS-[n].json
```

The project key comes from the canonical project path (the main checkout of the repository, shared by
all its worktrees; without git, the folder the session started in), the worktree key from the checkout
the session runs in; both are a readable name plus a sha256 prefix of the path. Session ids are unique.
A ledger is accepted only from the worktree that made it, and the scripts write only inside that
worktree's runtime folder: never in the project, under a `.claude` folder or in the plugin's folder.
`python3 -I -B "[plugin root]/lib/agentcore_runtime.py" where` prints the folders, writing nothing.
Outside the pipeline, `evidence.py git` and `quarantine.py fetch` without `--session` make a new
outbound or inbound session of the worktree and print its folder.
