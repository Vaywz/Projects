# Penpot setup (optional, experimental)

> **Status: experimental.** The Penpot integration has not yet been verified against live Penpot MCP tool access, and its approval gates have not been exercised end to end. Use it only on a scratch file until both are verified.

AgentCore works fully without Penpot. This page is for users who want the `penpot` playbook
(`skills/specialized-workflows/references/workflows/penpot.md`): design-to-code, code-to-design and
audits of one named Penpot file. The plugin installs nothing, connects no account and stores no key:
you set up the Penpot MCP server yourself, once, and you decide which file an agent may touch.

Facts below are from Penpot's MCP documentation (help.penpot.app/mcp and the `mcp/` folder of the
penpot/penpot repository), read on 8 December 2026. Penpot changes quickly: check them again before you
set it up.

## Contents
- Before you start
- Option A: Penpot's remote server, signing in (recommended)
- Option B: remote server with an MCP key
- Option C: local server
- Name, scope and permissions
- Connect a file and check
- What AgentCore does with it
- Troubleshooting

## Before you start

- **It is an inbound decision.** Adding an MCP server brings outside tools into your sessions. Run it
  through `agent-core:vetting-inbound-skills` in the project (for the local server: vet the exact npm
  package version), and record the decision in the project's `.claude/inbound-records/`.
- **How it works.** Three parts: the MCP server, a Penpot plugin running in your browser tab that
  connects the open file to the server, and your MCP client (Claude Code). Only files whose tab you
  connect are reachable; each connected tab is a session with a short session ID.
- **Agents can change designs.** While a tab is connected, a client can create, rename, move, delete
  and restyle in that file. AgentCore treats every change as outbound: it shows you the change plan and
  waits for your go. Before you give it, save a version in Penpot or duplicate the file.

## Option A: Penpot's remote server, signing in (recommended)

No key to copy or store. In Claude Code:

```
claude mcp add --transport http penpot https://design.penpot.app/mcp/stream
```

For a self-hosted Penpot, use `https://[your Penpot domain]/mcp/stream`. Then run `/mcp`, select
`penpot` and choose Authenticate. Penpot opens in the browser: check the client and your account and
choose Allow access. This enables MCP for your account and gives Claude Code your MCP key directly.

## Option B: remote server with an MCP key

For when signing in is not available. In Penpot: Your account, Integrations, MCP Server; enable it and
generate a key (shown once). The server URL there contains the key as `userToken`.

- The key is a password. Never put it in a project, in `.claude/`, in `.mcp.json`, in git, in a
  screenshot or in a chat. Add the server in your local or user scope (below), never project scope.
- Only one key exists per user; regenerating it disconnects every client that uses it, including
  clients that signed in.

## Option C: local server

For local file access (exports to file paths, importing images). Needs Node.js 20 or later.

```
npx -y @penpot/mcp@[version]
```

Use a pinned version that matches your Penpot version (Penpot's docs show `@stable` and `@latest`;
pinning makes the vetted version the one that runs). It serves the plugin on port 4400, MCP on
`http://localhost:4401/mcp` and the plugin connection on 4402. In Penpot, Plugins, Load from URL:
`http://localhost:4400/manifest.json`, run it and choose Connect to MCP server. Then:

```
claude mcp add --transport http penpot http://localhost:4401/mcp
```

Keep the defaults that protect you: do not set `PENPOT_MCP_ALLOWED_HOSTS` to `*` (any web page could
drive the server), do not enable the REPL, and do not set `PENPOT_MCP_BACKEND_URI` (it enables
`submit_feedback`). Chromium-based browsers ask to allow local network access; allow it for your Penpot
site only.

## Name, scope and permissions

- **Name the server `penpot`.** The Builder's tool list names `mcp__penpot__high_level_overview`,
  `mcp__penpot__penpot_api_info`, `mcp__penpot__export_shape` and `mcp__penpot__execute_code`. Under
  another name (or as a claude.ai connector, whose tools are named `mcp__claude_ai_...`) the Builder
  does not see the tools, and the workflow reports Penpot as not connected.
- **Scope.** The default local scope keeps the server private to you in this project; `--scope user`
  makes it available in all your projects. Project scope (`.mcp.json`) shares it with the team: only
  without a key, and only after the team agreed.
- **Permissions.** Do not add an allow rule for `mcp__penpot__execute_code`: let Claude Code ask you
  for each call, so you see every script. Allowing `high_level_overview`, `penpot_api_info` and
  `export_shape` is reasonable (read and export). If you want a second barrier, deny
  `mcp__penpot__submit_feedback` (it e-mails Penpot with your name and address) and
  `mcp__penpot__import_image` in your own settings. AgentCore does not change your settings.

## Connect a file and check

1. Open the design file and choose MCP, Connect in the toolbar (remote), or run the plugin and connect
   (local). Allowing access does not connect a file by itself.
2. `/mcp` in Claude Code lists `penpot` as connected.
3. In a normal session, a read-only prompt: "Use the Penpot playbook to give me a high-level overview of
   the connected file." Expect the file name and pages, and no change.
4. With several tabs connected, give the session ID (Penpot's MCP menu, Copy session ID) and the file
   name in your request.
5. Keep the Penpot tab active during long sessions (Chrome: Settings, Performance, Always keep these
   sites active). A suspended tab makes calls fail until it wakes.

## What AgentCore does with it

- Only the Builder (`agent-core:executor`) has Penpot tools, and only in a task with a `penpot:`
  workflow; the Judge, the Observer and the Concierge never do (`disallowedTools: mcp__penpot__*`).
- Every task first checks that the connected file is the one you named; a different file stops it.
- A task using `execute_code` is risky: the Observer reads every script before it runs. A change to the
  file (`penpot:code-to-design`) is outbound: the scripts are the payload you see and approve, run once
  each, followed by exports that the Judge reviews.
- One direction per session (design-to-code or code-to-design) and one audit per session; the ledger
  refuses the rest.
- Design content stays in the session's runtime folder; it never goes into learning candidates or the
  core.

## Troubleshooting

- Tools not listed: check the server name is `penpot`, `/mcp` shows it connected, and the file's tab is
  connected; restart Claude Code after adding the server.
- Calls fail after a pause: the tab was suspended; focus it and wait for it to reconnect.
- Expired key (option B): regenerate it in Penpot and update your client, or sign in again (option A).
- Local server will not connect from the browser: allow local network access for the Penpot site, or
  try another browser.
