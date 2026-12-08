# 0008: Penpot tool access and separation of roles

Date: 8 December 2026. Status: accepted (0.4.0). Builds on 0005, which kept Penpot outside the core.

**Context.** Penpot's MCP server exposes `high_level_overview`, `penpot_api_info`, `export_shape`,
`execute_code`, `import_image` (local mode) and `submit_feedback` (when the server is configured for
it). `execute_code` runs arbitrary code in the connected file with read and write access: a tool that
"reads" can also write. Claude Code ignores `mcpServers`, `hooks` and `permissionMode` in plugin
agents, so a plugin cannot ship or scope its own server; it can only name tools in an agent's `tools`
and `disallowedTools`.

**Decision.**
- The plugin ships no MCP server, no settings and no credentials. The user adds Penpot's server
  themselves, named `penpot` (docs/penpot-setup.md), after inbound vetting.
- Only the Builder lists Penpot tools, each by full name: `high_level_overview`, `penpot_api_info`,
  `export_shape`, `execute_code`. `disallowedTools` removes `submit_feedback` (it sends the user's name
  and e-mail) and `import_image` (it moves local files into the design). No server-wide wildcard grant.
- The Judge and the Observer keep exactly Read, Glob and Grep, and, like the Concierge, carry
  `disallowedTools: mcp__penpot__*`. A write-capable execution tool is never given to a reviewer
  because it can also read. They review exported evidence instead: images, token JSON and a manifest
  in the session's `artifacts/[ID]/`, listed with ledger-computed hashes in the review package.
- The ledger enforces the process: every `penpot:` task is risky (the Observer reads every
  `execute_code` script first); `penpot:code-to-design` is also outbound (the scripts are the payload the
  user approves, run once each after `verify-go`); one synchronization direction per session and one
  Penpot audit per session, so no design-code-design loop can form inside a session.
- Unavailable tools fail closed: the Builder reports Penpot as not connected, and the work continues
  with the local design playbooks only where the task allows.

**Consequences.** The Judge cannot see the Penpot file itself: a criterion about the file is judged
from exports made after the change, and is BLOCKED without them. Exports are produced by the Builder's
tools, so the Judge checks they show what the criterion names. A server added under another name (or as
a claude.ai connector) is not visible to the Builder. Claude Code's documentation shows MCP entries in
an agent's `tools` as server-wide `mcp__[server]__*` forms; resolution of single full tool names is
inferred from the documented `disallowedTools` format and must be confirmed in a live session.
Permission prompts remain the user's control: the setup page advises against an allow rule for
`execute_code`.
