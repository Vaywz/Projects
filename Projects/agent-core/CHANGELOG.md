# Changelog

## 0.1.1

Prepared for central distribution through GitHub, and renamed AgentCore.

- **Renamed: HITEXIS Hive Mind is now AgentCore.** Display name AgentCore; plugin identifier
  `hitexis-hive-mind` -> `agent-core`; marketplace identifier `hitexis` -> `agent-core` (install id
  `agent-core@agent-core`). Agents and skills are now `agent-core:[name]`, including the Concierge's
  `Agent(agent-core:executor, agent-core:judge, agent-core:observer)` allow-list. Ownership stays with
  HITEXIS. An installed `hitexis-hive-mind@hitexis` is not updated in place: uninstall it and install
  `agent-core@agent-core` (README, "Upgrading from hitexis-hive-mind").
- **Runtime directory renamed.** `%LOCALAPPDATA%\AgentCore` on Windows,
  `${XDG_STATE_HOME:-~/.local/state}/AgentCore` on macOS and Linux; the override is now
  `AGENTCORE_RUNTIME_DIR` (`HITEXIS_RUNTIME_DIR` is no longer used as the runtime directory). The
  shared module is `lib/agentcore_runtime.py`. State left in the earlier folder
  (`%LOCALAPPDATA%\HITEXIS\hive-mind`, `${XDG_STATE_HOME:-~/.local/state}/hitexis/hive-mind` or
  `HITEXIS_RUNTIME_DIR`) is never written, moved or deleted: `where` lists it under
  `legacy_runtime_roots`, and a new session notes it once on stderr.
- **GitHub distribution.** `.gitattributes` keeps LF endings in the repository for every OS; the
  marketplace entry carries the plugin's version.
- **Runtime state outside every project.** Concierge ledgers, snapshots, evidence, payloads and
  reviews, outbound evidence and PR texts, and quarantined downloads move from the project's
  `.local-state/` and `.quarantine/` to the user's runtime directory
  (now the AgentCore runtime directory, above). The plugin no longer writes `.gitignore`
  files, and projects need no `.gitignore` or `.git/info/exclude` entry.
- **Isolation by project, worktree and session.** New shared module (now `lib/agentcore_runtime.py`) derives a
  project key from the canonical project path (the repository's main checkout, shared by its
  worktrees), a worktree key from the checkout, and a unique session id. Scripts write only inside the
  current worktree's runtime folder and accept a ledger or `--session` only from that worktree.
- **Original request kept verbatim.** `tasks.py new --stdin` stores the user's request unchanged in
  `session.json` (`request`, `request_sha256`), together with the project and worktree paths and the
  plugin version. The go check compares against it as well.
- **Observer verdicts persisted.** New `tasks.py record-observer ID --mode safety|loop` writes the
  Observer's report verbatim to `observer/` in the session folder and records its verdict line and
  sha256 in the task. `done` on a risky task needs an intact SAFETY CLEAR for the current attempt.
  `evidence` lists every verdict and whether its report is unchanged; the Judge reads the reports.
- **Staging only from the runtime folder.** `stage` refuses a payload or review outside the current
  worktree's runtime folder.
- **`evidence.py git` and `quarantine.py fetch`** take `--session` and print the session folder; without
  it they make a new outbound or inbound session. `quarantine.py` renames auto-loading files in a
  temporary copy before anything reaches the runtime folder, and sanitizes `--name`. `scan.py --out`
  writes only inside the runtime folder.
- **`local_env.md`** moves to the project's folder in the runtime directory; one left at a project root
  is still read.
- Agents, skills and gates updated for the new locations; all four agents, eight skills, tool lists,
  approval gates and read-only roles are unchanged otherwise.
- README: installation, update and launch commands for Windows, macOS and Linux; migration from 0.1.0.

## 0.1.0

First version, tested end to end in a project.
