# 0011: Bounded component discovery and application knowledge

Date: 2026-12-09
Status: accepted

## Context

A live smoke test of the knowledge engine (0009, 0010) in a working repository showed persistence,
project and worktree identity and the runtime location all correct, but an index of four metadata
records and two relations: no useful knowledge. The repository's Laravel application lives in a
subfolder, and technology detection read only a fixed list of files at the top of the repository, so it
found only the CI configuration and missed Laravel, PHP, Vue, Inertia and Filament. The repository had no
`CLAUDE.md`, skills, rules or decision records, which the index otherwise draws on. Every empty search
result then read like an empty database.

Asking users to write a `CLAUDE.md` in every repository would hide the defect, not fix it.

## Decision

- **Bounded discovery, not a repository walk.** `workflows.py detect` finds component folders by a
  breadth-first walk of folder listings, shallow first, stopping at the first limit reached (depth,
  folders, entries, components; defaults and ceilings in the code, overrides in the runtime only). It
  never enters dependency, build, cache, hidden, virtual-environment or symlinked folders, paths the
  project's Claude Code settings deny with `Read(...)`, or paths the user excludes. It reports where it
  stopped and what it skipped. In each component it reads the same fixed list of configuration files as
  at the top.
- **Facts from configuration files only.** For key packages the index records what a manifest declares
  (constraint and section), and what a lock file resolves (called "locked"), with source path and
  sha256; never the installed version, never a business rule or an architecture decision. Such records
  are `extracted`; only a person makes them `verified`.
- **Components in the graph.** Project contains component, component uses technology and depends_on
  dependency, dependency and technology declared_in file, workflow applies_to component. Retrieval can be
  kept to one component. The index stays per worktree and per project.
- **Incremental and respectful of decisions.** The fingerprint covers the discovered components'
  files; a changed manifest refreshes the index, and the build reports which records changed. Verification
  of an extracted record binds to its facts, so formatting changes keep it and a changed declaration makes
  it stale with the verified value shown. Lifecycle decisions stay in the append-only sources.
- **One read policy, enforced by the scripts.** Claude Code's permission rules do not reach a Python
  process. The scripts read the project's `Read(...)` deny rules and the user's exclusions (kept per
  project in the runtime with `K exclude`) and apply them to every listing, read, hash, fingerprint,
  build and result. A bare `Read` deny means nothing in the project is read. Records indexed before an
  exclusion are filtered at read time, so they never surface while the index waits for its refresh.
  `.gitignore` limits component discovery. Prose restrictions in instructions stay instructions; the
  documentation says which is which.
- **No discovery in fast mode.** Routine fast work routes without detection and retrieves from the
  index as it is; standard and strict sessions discover once and pass the stack on.
- **Diagnostics.** Retrieval names its outcome (no index, empty, metadata only, excluded, no match);
  read-only `status` and `inspect` explain the index without building or writing it.
- **Auto-memory is a source of candidates, not of knowledge.** Claude Code's per-project memory is read,
  filtered (secrets, transcripts, personal and reference memories, e-mail addresses, paths outside the
  project, text aimed at agents) and offered; an entry becomes an unverified candidate with provenance
  only when the user adopts it. Memory files are never changed.

## Consequences

- Monorepositories and nested applications produce useful records without any file in the project.
- Discovery costs a bounded number of folder listings on every refresh check; the limits keep it small,
  and a very large or deep repository may need a higher limit or an exclusion, which `K status` shows.
- Lock files other than `composer.lock` and `package-lock.json` (yarn, pnpm, poetry) are not parsed; the
  locked version is then reported as not determined.
- Only `Read(...)` deny rules of the project's own settings files are read; user and managed Claude Code
  settings are not, and restrictions written in prose in a `CLAUDE.md` are instructions, not enforced.
  `.gitignore` support is a subset of git's (no `core.excludesFile`) and applies to component discovery
  only.
