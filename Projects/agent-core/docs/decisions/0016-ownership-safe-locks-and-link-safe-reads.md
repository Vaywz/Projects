# 0016: Ownership-safe locks and link-safe reads

Date: 10 December 2026. Status: accepted (0.9.0). Builds on [0004](0004-deterministic-loop-prevention.md),
[0009](0009-knowledge-evolution-engine.md), [0014](0014-product-delivery-as-a-playbook-and-a-record.md) and
[0015](0015-infrastructure-governance.md).

**Context.** The ledger, deliveries, the infrastructure registry and the knowledge build each had their own copy of
a create-exclusive lock file that any waiter deleted once its modification time was older than 120 seconds, and that
its holder deleted on release without checking it was still its own. A writer that was slow, or whose lock merely
looked old, lost the lock while still writing, and its release then removed the next writer's lock: two writers
could hold "the" lock at once and reuse one approval or lose an update (reproduced in 0.9.0's stabilization).
Separately, the read policy (the project's `Read()` deny rules and `K exclude`) was matched against the path as
written, so `./x`, another letter case on Windows, a trailing dot, or a Windows junction inside the project reached
a hidden or outside file; folder walks, copies and snapshots followed junctions.

**Decision.**
- **One lock, held through the operating system.** `agentcore_runtime.FileLock` takes `fcntl.flock` (POSIX) or
  `msvcrt.locking` (Windows) on the lock file. It is never broken by age: the holder keeps it while it runs, and
  the operating system releases it when the holder exits or crashes, so an abandoned lock needs no timeout and an
  active writer cannot lose it. Release removes the file only in a way a waiter can detect (it re-checks that the
  file it locked is still the one at the path). All four writers use it; an abandoned 0.8.0 lock file is reused.
  Standard library only; no database or coordination service.
- **One atomic write.** `agentcore_runtime.atomic_write` flushes and fsyncs before `os.replace` and removes its
  temporary file on any failure.
- **The read policy sees the real path.** `Access.why` normalises the spelling (`./`, `a/./b`, Windows trailing dots
  and spaces) and matches case-insensitively on Windows and macOS; `Access.why_file`, used before an explicitly
  named file is read, also resolves links and junctions (metadata only, never the file's bytes) and refuses a path
  that leaves the project or reaches a hidden one. Walks (`walk_files`, discovery) never enter a symbolic link or
  junction; snapshots list such paths but never hash their targets.
- **Full hashes.** Files over 50 MB are hashed in chunks instead of being judged by size and modification time.

**Consequences.** Locks depend on advisory locking of a local file system; a runtime directory on a network share is
not supported for concurrent writers. Mixed versions: 0.9.0 marks its lock files and waits for an unmarked one
younger than 120 seconds (a running 0.8.0 writer, by 0.8.0's own rule), and 0.8.0 waits for any existing file; but
0.8.0 still takes a lock it sees older than 120 seconds, so older sessions are closed before 0.9.0 is used.
Hard links cannot be told apart from ordinary files by path and are not detected. Matching deny rules
case-insensitively on Windows and macOS may hide slightly more than Claude Code itself does; that is the safe side.
Resolving links costs about 0.2 ms per explicitly named path and is not done per directory entry.
