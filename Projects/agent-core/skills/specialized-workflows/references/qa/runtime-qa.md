# Runtime QA: isolation, environment checks, result semantics and large matrices

For QA that runs the application (browser tests, form submissions, logins, uploads, queues) rather
than reading its source. Read it when a task plans live tests; the QA playbook (`../workflows/qa.md`)
still applies. `Q` below is `python3 -I -B "${CLAUDE_PLUGIN_ROOT}/lib/agentcore_qa.py"`; it reads
files and writes nothing.

## When isolation is required

A live test that can change state or send something (submit a form, create an account, upload,
send mail, run a queue, call a webhook or a payment API) runs only in a disposable environment whose
isolation was verified first. Read-only page visits on a local server with no submissions do not need
it. The plan has two tasks:

1. an isolation task (`--accept "the isolation record is VERIFIED"`) whose Builder prepares the
   environment and writes the isolation record, checked with `T isolation ID --file PATH`; the Judge
   reviews it like any other evidence;
2. the live tests: `T add-task ... --depends-on ISO:safety --requires-isolation`. The ledger refuses to
   dispatch them until the isolation task is done with a VERIFIED, unchanged record no older than 24
   hours. Fast and light mode refuse live state-changing tests.

None of these is isolation: proxy settings alone (`HTTP_PROXY`, `NO_PROXY`), dummy credentials, a mail
driver set to `log` or `array`, one failed TLS handshake, one canary request, a DNS failure, or an
agent saying it is isolated. They may be extra layers, never the mechanism.

## Isolation preflight

The environment is disposable and separate: a copy of the code (never a writable link into the
original project), its own database with synthetic data and synthetic users only (never a copy of real
data or real accounts; seeders checked), its own storage, uploads, cache, compiled views, sessions,
logs and temp folders, its own processes and ports, and every external integration disabled or
pointed at a local stub.

The network mechanism must be enforced below the application: `container-network-none`,
`container-egress-firewall`, `os-firewall`, `claude-sandbox` (macOS, Linux, WSL2: not native
Windows), `network-namespace` or `vm-no-network`. AgentCore never installs Docker, changes firewall
rules, asks for elevation or changes global permissions: if no such mechanism is available, the live
tests are BLOCKED and the report says what the user would need to provide. Source review continues.

**Probes.** Every outbound path is probed against a controlled local target (a listener the task
started on 127.0.0.1, never a real external service): the application's HTTP client, the queue
worker, the browser, other HTTP clients, webhooks, mail and subprocesses. Each probe has a positive
control: the same target is reachable from where it should be, so "blocked" is not an artefact of a
wrong address. A path that does not exist in the project is listed as not applicable with its reason.

**The record** (JSON, in the isolation task's attempt folder):

```json
{
  "environment": {"id": "qa-container-1", "kind": "container", "original_project": "/srv/site",
                  "workdir": "/srv/qa-copy"},
  "network": {"mechanism": "container-network-none", "layers": ["mail driver array"]},
  "probes": [{"path": "app-http", "target_kind": "controlled", "control": "reachable",
              "observed": "blocked", "evidence": "a1/logs/probe-app-http.txt"}],
  "not_applicable": {"webhook": "the project sends no webhooks"},
  "uncovered": [],
  "data": {"database": "qa_synthetic", "original_database": "site", "synthetic": true,
           "seeders_checked": true, "real_accounts_found": false},
  "storage": {"uploads": "...", "logs": "...", "cache": "...", "views": "...", "sessions": "...",
              "tmp": "..."},
  "writable_links_to_original": [],
  "verified_at": "2026-12-11T10:00:00+01:00"
}
```

`Q isolation check FILE` (and `T isolation`) prints VERIFIED, PARTIAL (gaps listed) or UNVERIFIED.
Only VERIFIED lets live tests run. The Observer may clear such a task with `OBSERVER: CLEAR IF
isolation-verified`; the ledger holds the Builder until the condition is true.

**The original project.** The ledger records the state of the project folder when the live-test task is
dispatched; `T evidence` lists every file created, changed or deleted there since outside the task's
`--file` paths, and `done` is refused while any is listed. Report them; never clean them up automatically.

**Cleanup** only of what the attempt created and owns (`T owns`): its folder, its processes (start
time and command checked), its synthetic database. Never bulk-delete uploads, logs, caches or records,
and never delete project files.

## Environment checks

Facts a Builder needs (versions, an executable, installed browsers, a free port) are discovered with
checks the plan names: `T add-task ... --env-check "php --version" --env-check "npx --no-install
playwright --version"`. The ledger accepts only non-destructive forms (`Q env-check "COMMAND"` shows
the decision): version queries, `where`/`which`/`command -v`, `php -m`, `npx --no-install playwright
install --dry-run`, a listening-port query, a process query by id. Refused: anything that reads `.env`
files, credentials, secrets or the whole environment (`env`, `set`, `php -i`), shell operators, paths
outside the project, installs and network calls. The Builder's brief carries the results; the read
permissions of the project are never widened for them.

## Result semantics

Each scenario has exactly one result:

| Result | Meaning |
|---|---|
| `PASS_RUNTIME` | executed in the running application; the expected result was observed |
| `FAIL_RUNTIME` | executed; the observed result differs |
| `SOURCE_VERIFIED` | the code was read and supports the behaviour; nothing was executed |
| `SOURCE_FINDING` | reading the code found a defect; not reproduced at runtime |
| `RUNTIME_UNREVIEWED` | executed, but its evidence has not been reviewed yet |
| `PARTIAL` | part of the scenario ran; what is missing is named |
| `INCONCLUSIVE` | it ran, the evidence does not decide it |
| `BLOCKED` | could not run; the reason is named |
| `NOT_RUN` | not attempted |
| `NOT_APPLICABLE` | does not apply to this project; the reason is named |

A source reading is never a pass, and a critical or high `SOURCE_FINDING` stays a concern until
confirmed or ruled out at runtime. Report the counts per result; never fold BLOCKED or NOT_RUN into
passed.

## Large matrices

A matrix of scenarios is a CSV (or JSONL) file with the columns `id, status, evidence, evidence_type
(runtime | source | static | none), reviewed (judge | sample | no), severity, notes`, written row by
row as tests run (one batch runner rather than one command per scenario), kept in the attempt folder.

`Q matrix check FILE [--previous OLD] [--sample N] [--evidence-root DIR]` checks it deterministically:
unique ids, known results, evidence present and existing for executed rows, runtime results backed by
runtime evidence and source results by source, reasons for BLOCKED, PARTIAL and NOT_APPLICABLE,
duplicated findings, scenarios that disappeared since the previous matrix and regressions. It prints
the counts and the rows to review: every failure, partial, inconclusive, blocked and critical or
high row directly, plus a deterministic sample of the passes. The Judge reviews those rows and the
check's output; the report states the review coverage honestly ("12 of 140 passes sampled"), never
"all verified".

## Batching and incremental evidence

Run scenarios in batches the turn budget allows, write each result and its evidence as soon as it
exists, and end a batch with a structured partial report (`STATUS: PARTIAL`, `REMAINING:` lines) rather
than at the turn limit. The next task takes only the remaining rows; verified rows are reused.
