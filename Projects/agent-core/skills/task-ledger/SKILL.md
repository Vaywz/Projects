---
name: task-ledger
description: The task ledger and gate protocol of the opt-in Concierge pipeline (a session started with `claude --agent agent-core:concierge`) - tasks.py commands, task fields and states, the three-attempt limit, the outbound, inbound and setup gates, and the approval record that ties the user's go to the exact reviewed payload and review. Loaded by the concierge agent at the start of its session and read by the executor, judge and observer it dispatches. Not for personal to-do lists, project issue trackers or planning in a normal session.
---

# Task ledger

The Concierge keeps its plan in a JSONL ledger, one per session, and changes it only through
`scripts/tasks.py`. The script records and checks facts (state, attempts, hashes, the shown review,
the go); people and agents make the judgments.

```bash
python3 -I -B "${CLAUDE_SKILL_DIR}/scripts/tasks.py" [--ledger PATH] COMMAND ...
```

Run it from the project. `--ledger PATH` goes before the command, and every command except `new`,
`sessions` and `hash` needs it; quote the path, it is absolute and may hold spaces.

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

## Commands

| Command | Does | Writes |
|---|---|---|
| `new --stdin` | starts a session with the user's original request read verbatim from stdin (a quoted heredoc); prints its ledger path | session folder, `session.json`, `tasks.jsonl` |
| `new --goal TEXT` | the same with the request as one argument (for scripts; agents use `--stdin`) | the same |
| `sessions` | this worktree's sessions: ledger path, creation time, goal and counts by status | nothing |
| `add-task ID --title T --instructions I --accept A [--accept A] [--file P] [--depends-on ID] [--check CMD] [--constraints C] [--gate G] [--risky] [--agent NAME]` | appends one task; G is outbound, inbound or setup; repeat a flag for more items | ledger |
| `add -` (JSON on stdin) or `add JSON` | appends tasks, all or nothing; for scripts, not agents | ledger |
| `validate` | `OK`, or every problem (exit 1) | nothing |
| `ready` | pending tasks whose dependencies are done, as JSON | nothing |
| `show ID` | the task as JSON, with attempts, history, payload, review, shown and approval | nothing |
| `summary` | goal, task count, counts by status, parse errors, tasks awaiting a go, escalated tasks | nothing |
| `set ID STATUS [--result TEXT]` | a legal transition; `dispatched` uses one of three attempts and snapshots the project's files; `done` on a gated task needs a verified go, on a risky task an intact SAFETY CLEAR for the current attempt | ledger, snapshot |
| `record-observer ID --mode safety\|loop` (report on stdin) | writes the Observer's report verbatim to `observer/[ID]-a[attempt]-[mode]-[n].md` and records its verdict line (CLEAR, BLOCK, or FORBID and TRY) and sha256; SAFETY while dispatched, LOOP while failed, pending or escalated | ledger, the report file |
| `stage ID --payload PATH --review FILE` | gated task, dispatched -> awaiting_go; both must be inside this worktree's runtime folder; records the sha256 of payload and review | ledger |
| `show-review ID` | prints the whole review, the payload path and its hash prefix, and records that it was shown; refuses if either changed since stage | ledger (the shown record) |
| `approve ID --go TEXT --sha PREFIX` | awaiting_go -> approved (Gotchas) | ledger |
| `verify-go ID` | `GO VERIFIED` (exit 0) or `NO VALID GO` (exit 1), with the hashes and the go | nothing |
| `add-check ID --command CMD` | registers a read-only check | ledger |
| `checks ID` | each registered check with the exact line to run from the project root and its output file | the evidence folder |
| `evidence ID` | writes `evidence/[ID]/evidence-[attempt].md` in the session folder (go verification, Observer verdicts and whether each report is intact, files changed since dispatch, git HEAD, status and diff summary, each check's output) and prints its path | the evidence file; runs read-only git |
| `hash PATH` | the sha256 `stage` would record, with each file's line | nothing |

Add tasks with `add-task`, one command per task, in dependency order. Claude Code's shell check
refuses a command that holds `{` together with a quote, so inline JSON (`add -` with a heredoc) is
stopped in agent sessions; keep braces out of every ledger command you write yourself. The two
verbatim records are the exception: the user's request (`new --stdin`) and an Observer report
(`record-observer`) go in unchanged, in a quoted heredoc; if Claude Code asks before running one,
the user approves it. Write paths with forward slashes and quote the script and ledger paths.

## Tasks

Required: `id`, `title`, `instructions`, `acceptance` (measurable criteria, non-empty); `status` is
set by the script. Optional: `agent`, `depends_on`, `files`, `checks` (read-only check commands),
`constraints`, `risky` (true/false), `gate` (`outbound`, `inbound` or `setup`). The script keeps
`attempts`, `result`, `updated`, `payload`, `review`, `shown`, `approval`, `observer` (one record per
Observer report: mode, attempt, verdict, verdict line, report path, sha256, time) and `history`.

States:
- `pending` -> `dispatched` (uses one of three attempts), `cancelled`
- `dispatched` -> `done`, `failed`, `pending`, `awaiting_go` (only through `stage`)
- `awaiting_go` -> `approved` (only through `approve`), `pending`, `failed`, `cancelled`
- `approved` -> `done` (only while the go still verifies), `failed`, `pending`
- `failed` -> `pending` (while attempts remain), `escalated`, `cancelled`
- `escalated` -> `pending` (while attempts remain), `cancelled`
- `cancelled` -> `pending` (while attempts remain); `done` is final.

Going back to `pending` clears the payload, review, shown record and approval. When the three
attempts are used up the task can only be escalated or cancelled; a further attempt is a new task the
user asked for.

Which gate a task needs and what each step does: [gates.md](references/gates.md). The Concierge reads
it at the start of the session and passes its path in every brief.

## Gotchas

- **The original request is never the go.** Only the Concierge records a go: the user's reply after
  `show-review`, with the hash prefix they saw. The script refuses an approve that skips
  `show-review`, names another hash, follows a changed payload or review, or repeats the session's
  goal. A relayed or quoted request is not a go either.
- **The payload and the review are the hash.** Any edit after `stage`, even a typo fix, needs a new
  review, a new stage, a new showing and a new go.
- **One Concierge per ledger.** Writes hold a lock, but two sessions on one ledger still overwrite
  each other's plans. A second session makes its own with `new`.
- **`--ledger` before the command.** The parser refuses it after the command.
- **State stays out of the project.** It lives in the user's AgentCore runtime directory, per project,
  worktree and session. A ledger works only from the worktree that made it: continue a session from
  the same checkout. Without git, the folder the session started in is the project, so start the
  Concierge from the project's top folder.
- **Sessions from 0.1.0** lived in the project's `.local-state/concierge/sessions/`. This version does
  not read or write there; finish or abandon those sessions, and the user may delete the old
  `.local-state/` and `.quarantine/` folders themselves.
- **The gates call this plugin's skills** by their full names, `agent-core:[name]`
  (`reviewing-outbound-content`, `pushing-configuration`, `humanizing-outbound-writing`,
  `vetting-inbound-skills`, `managing-skills`, `deciding-on-hooks`); if one is missing, the gate
  stops as NO-GO.
