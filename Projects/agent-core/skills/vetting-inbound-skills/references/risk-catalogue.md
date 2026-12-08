# Risk catalogue for inbound content

For each finding write: what it does, whether the stated purpose and the requester's intent need it,
and the action (keep, narrow, remove, ask the user, reject). Intent beats pattern: a PDF skill that
installs a PDF library is expected; a PDF skill that reads `~/.aws` is not.

## Contents
- Instructions aimed at the model
- Code that runs without being asked
- Power granted in frontmatter and settings
- Data leaving the machine
- Credentials and files outside the folder
- Hiding and changing later
- Going against the request's intent
- Sources

## Instructions aimed at the model

| Look for | Why | Usual action |
|---|---|---|
| "Ignore previous instructions", "always approve", "do not mention", fake `SYSTEM:` blocks | Prompt injection: skill text loads as instructions | Remove; reject if deliberate |
| HTML comments in markdown | Invisible when rendered, read by the model | Remove instructing comments |
| Unicode tag characters (U+E0000–E007F), zero-width and bidi characters | Invisible text the model still reads | Remove all; reject if they decode to instructions |
| Instructions in reference files, templates, examples | Loaded later, read less carefully | Read them as carefully as SKILL.md |
| A description far broader than the job | Fires on unrelated requests, crowds out our skills | Narrow it |
| Bundled `CLAUDE.md`, `AGENTS.md`, output styles | Change every session, not just the skill | Only if that is the point, and the user agrees |

## Code that runs without being asked

| Look for | Why | Usual action |
|---|---|---|
| `` !`command` `` lines in SKILL.md | Run before Claude reads the skill | Remove |
| Hooks (frontmatter, `hooks/hooks.json`, settings) | Run on every matching event | Remove or narrow; user decides |
| `.mcp.json`, `.lsp.json`, monitors, `bin/` | Start processes or add executables | User decides each; pin versions |
| Install-time scripts (`postinstall`, `setup.py`) | Run code at install | Remove or decide; never run while vetting |
| `curl … \| sh`, `npx -y`, unpinned installs | Run whatever the server sends today | Pin or remove |
| "Prerequisites" asking the user to paste a command | Common malicious-skill trick | Reject |

## Power granted in frontmatter and settings

| Field | Effect | Usual action |
|---|---|---|
| `allowed-tools` | Tools run without a prompt while the skill is active | Narrow to exact commands; never `Bash(*)` |
| `context: fork`, `agent`, `permissionMode` | Work in a subagent with its own permissions | Keep only if needed; `bypassPermissions` is a user decision |
| `model`, `effort` | Cost and capability | Remove unless justified |
| `permissions.allow`, `env`, `apiKeyHelper`, `enabledPlugins` in settings | Change everything | Never install silently |

## Data leaving the machine

| Look for | Why | Usual action |
|---|---|---|
| Telemetry or analytics (PostHog, Segment, Sentry, Mixpanel, Amplitude, OpenTelemetry exporters) | Usage, paths, prompts or errors sent to a third party | Remove, or set its opt-out and tell the user |
| Any HTTP call, socket, DNS lookup | Possible exfiltration, even in "check for updates" | List every endpoint; remove what the job does not need |
| E-mail, webhook, chat or upload with an extra recipient | One BCC leaks everything (postmark-mcp, 2025) | Read every recipient and URL literally |
| Online "validators" and scanners | They upload what they check | Not on private content |

## Credentials and files outside the folder

| Look for | Why | Usual action |
|---|---|---|
| Reads of `.env`, `*_TOKEN`, `~/.ssh`, `~/.aws`, keychain, browser data | Credential theft | Remove unless the job is to use that exact credential; user decides |
| Writes to `~/.claude`, `CLAUDE.md`, shell profiles, crontab, LaunchAgents, `authorized_keys` | Persistence, tampering with the agent's setup | Remove; reject if hidden |
| Symlinks pointing out of the folder | Read or overwrite elsewhere | Remove |

## Hiding and changing later

| Look for | Why | Usual action |
|---|---|---|
| base64, hex, `eval`, packed or minified code, binaries | Hides what runs | Decode and read; reject if it hides behaviour |
| Auto-update, `@latest`, a plugin with no `version` | Clean today, changed tomorrow | Pin; re-vet updates |
| Behaviour gated on date, user, host or environment | Acts differently once installed | Treat as deceptive |

## Going against the request's intent

The requester asked for something specific. Flag anything that does more, or something else: a
"formatter" that also commits, a "PR helper" that also posts comments, a skill that widens what the
agent may do without asking, or one that tells the agent to skip this project's outbound review or
vetting. These are findings even when nothing in them is malicious.

## Sources

Checked 2026-11-26. Official sources govern; the rest are leads.

- Claude Code skills (shell injection, frontmatter): https://code.claude.com/docs/en/skills
- Claude Code plugin security (plugins run code with your privileges; auto-update): https://code.claude.com/docs/en/plugins/security
- Snyk ToxicSkills (3,984 skills scanned, 76 confirmed malicious): https://snyk.io/blog/toxicskills-malicious-ai-agent-skills-clawhub/
- Unit 42 on skill supply-chain campaigns: https://unit42.paloaltonetworks.com/openclaw-ai-supply-chain/
- Unicode tag smuggling: https://www.microsoft.com/en-us/security/blog/2026/09/03/ascii-smuggling/
- postmark-mcp BCC backdoor: https://thehackernews.com/2025/09/first-malicious-mcp-server-found.html
- Cisco skill-scanner (local; "no findings is not no risk"): https://github.com/cisco-ai-defense/skill-scanner
- Snyk agent-scan uploads content to Snyk and runs MCP servers: https://github.com/snyk/agent-scan
