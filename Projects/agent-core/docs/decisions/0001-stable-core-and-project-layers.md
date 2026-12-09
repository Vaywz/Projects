# 0001: A stable core, project extensions and an isolated runtime

Date: 8 December 2026. Status: accepted (0.2.0); extended by [0009](0009-knowledge-evolution-engine.md)
(0.5.0: verified project knowledge as its own layer, and a derived knowledge index in the runtime).

**Context.** AgentCore is installed from one central repository into many projects. Projects keep
learning things (their workflows, their bugs, their clients' rules) that are worth keeping, but that
knowledge must not leak into the shared plugin, into other projects or into the plugin's public
history, and a plugin update must never wipe it.

**Decision.** Three layers plus the runtime:

1. **Core**: this plugin, versioned, changed only through the maintenance workflow in
   [CONTRIBUTING.md](../../CONTRIBUTING.md) and released with a new version.
2. **Installed plugin**: Claude Code's cached copy of a release. Project sessions read it and never
   write to it (the operating rules forbid it; the runtime module refuses runtime state inside it).
3. **Project extensions**: the project's `CLAUDE.md`, `.claude/rules/`, `.claude/skills/`,
   `.claude/agents/`, and any references, playbooks, templates or decision records it keeps. They
   change only through `managing-skills`.
4. **Runtime**: the user's AgentCore runtime directory, per project, worktree and session: ledgers,
   evidence, logs and learning candidates.

Sessions record **learning candidates** in the runtime; `managing-skills` reviews them in batches and
turns the accepted ones into project extensions. A generalised improvement reaches the core only as a
proposal that passed `reviewing-outbound-content` and the user's go, and only maintainers change the
core.

**Consequences.** Updates replace only the core. Nothing a project learns is promoted automatically.
Two projects never share learning. The core stays a reusable baseline without client knowledge.
