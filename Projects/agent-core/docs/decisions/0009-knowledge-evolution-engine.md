# 0009: A deterministic knowledge index and graph per project, in the runtime

Date: 9 December 2026. Status: accepted (0.5.0). Extends [0001](0001-stable-core-and-project-layers.md).

**Context.** Projects keep relearning the same things: which skill or rule covers a task, how a recurring
error was fixed, which decision is current. 0.2.0 added learning candidates, but nothing connected them
to the project's own skills, rules and decision records, nothing told a session which few of them a task
needs, and nothing noticed when they went out of date. The fix must keep the core stable and small, add
no permanent agent, and must not grow every task's context.

**Decision.**
- **Four layers.** The core (read-only plugin); the project's instructions (`CLAUDE.md`, `.claude/`);
  verified reusable project knowledge (the project's own Markdown: skill references and playbooks,
  rules, decision records; and verified learning candidates); runtime observations (candidates,
  lifecycle decisions, the profile and the index). Nothing flows between projects or into the core
  automatically.
- **Sources stay where they are; the index is derived.** The project's Markdown files and two
  append-only runtime files (`learning/candidates.jsonl`, `knowledge/state.jsonl`) are the sources. A
  SQLite file per worktree (`records`, `edges`, `meta`) is built from them and can be deleted and rebuilt
  at any time. Standard library only: no server, vector store, embeddings or paid API.
- **A fixed list of places, not a repository walk.** Top-level instruction files, `.claude/skills`
  (with references, playbooks, templates), `.claude/rules`, `.claude/agents`, the usual decision-record
  folders and top-level README and ARCHITECTURE files; at most 400 files and 256 KB each. Technology
  detection is `workflows.py detect`, unchanged.
- **A small evidence-backed graph.** Nodes are records (skills, rules, references, decisions, candidates,
  technologies, playbooks, files a record names, components). Edges carry a status: `verified` only
  when the sources show it (a link, a named path, a rule's `paths`, "Supersedes 0003", detection, an
  adopted candidate, or a relation recorded with evidence), otherwise `proposed`. Traversal is
  breadth-first with a depth of at most 3 and at most 50 results; there is no recursion and no
  source-code graph.
- **Incremental.** A fingerprint of the indexed files, the detection files, both sources, the plugin
  version and the schema decides whether to rebuild; an unchanged project is not re-indexed.
- **One script, no new skill or agent.** `lib/agentcore_knowledge.py` beside the runtime module; its
  workflow is a reference of `managing-skills` (loaded only when asked) and a few lines in the
  Concierge, Builder, Judge and Observer. The ledger gains one optional task field, `knowledge`.
- **Isolation and integrity.** Reuses the runtime's project and worktree identity: candidates and
  lifecycle decisions per project, the index per worktree. Retrieval refuses an index whose project key
  is not this project's. Writes are single appended lines or a temporary file swapped in atomically,
  with one build per worktree at a time; paths a user names must stay inside the project.

**Consequences.** One more file in the plugin and no new description in every session's context. The
index can be wrong only in the way its sources are; deleting it loses nothing. Keyword scoring misses
synonyms and the reference checks can report a path that is only an example; both are visible and
cheap to correct. SQLite holds summaries, never whole documents, so a reader still opens the source.
