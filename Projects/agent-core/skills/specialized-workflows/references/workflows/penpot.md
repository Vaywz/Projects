---
name: penpot
title: Penpot design workflow (optional)
summary: design-to-code, code-to-design and design audits on one named Penpot file through the Penpot MCP server, when the user has set it up
triggers: penpot
stacks: react, vue-inertia
min_mode: standard
variants: design-to-code, code-to-design, audit
explicit: true
---

# Penpot design workflow (optional)

**Status: experimental.** The Penpot integration has not yet been verified against live Penpot MCP tool access, and its approval gates have not been exercised end to end. Use it only on a scratch file until both are verified.

Use only the criteria the user's request needs. This playbook never adds scope. AgentCore works fully
without Penpot; this playbook applies only when the user names Penpot and a specific design file.

## Trigger
The user names Penpot and one design file, and wants one of: design-to-code (tokens, components,
layout into code), code-to-design (UI built in code recreated in the file), or an audit (design-system
consistency, responsive plan, accessibility, design review). One direction per task and per session:
the ledger records it as `penpot:design-to-code`, `penpot:code-to-design` or `penpot:audit`.

## Preconditions
- **The target is named by the user**: the file (and page or frames), and what may happen to it: read
  and export only, or changes. A file that happens to be connected is not authorised by that.
- **The server is the user's setup.** The user installed and connected the Penpot MCP server
  themselves (docs/penpot-setup.md), named `penpot`. AgentCore never installs a server, connects an
  account or stores a key.
- **Changes are outbound.** A change to the design file alters a document stored outside this machine
  and shared with others: `gate: outbound` plus `risky`, with the change plan shown to the user and
  their go (gates.md). The user saves a version in Penpot or duplicates the file before the go.

## Tools
Only the Builder has Penpot tools. The Judge and the Observer never do; they read exported artifacts.

| Tool | Does | Policy |
|---|---|---|
| `high_level_overview` | describes the connected file | read; first call of every task |
| `penpot_api_info` | Penpot Plugin API reference | read |
| `export_shape` | exports a shape or frame as an image | read; exports go to `artifacts/[ID]/` |
| `execute_code` | runs arbitrary code in the file, **read and write** | always `risky`: the Observer reads every script first; a write only with GO VERIFIED |
| `import_image` | puts a local file into the design (local mode) | not granted |
| `submit_feedback` | e-mails Penpot with the user's name and address | not granted, never used |

A script for a read never assigns a property and never calls a creating, removing, moving, renaming,
appending, inserting or importing function. A script that does is a write, whatever the task says.

## Steps
1. **Confirm the target.** `high_level_overview`, or a read-only `execute_code` returning the current
   file's name and page. Several sessions connected and none named, or a different file: stop,
   BLOCKED, and ask the user for the session ID. Never switch to another file.
2. **design-to-code** (read only): extract tokens, components and layout of the named frames as JSON
   into `artifacts/[ID]/`; export the frames as PNG references; implement through `frontend`; compare
   through `visual-qa` (`tokens-diff` against the code's tokens).
3. **code-to-design** (writes): in PREPARE write `payloads/[ID]/penpot.txt`: file, page, session ID,
   the change list, every `execute_code` script verbatim, how to undo (the saved version or the
   duplicate). After the go and `verify-go --send`, run exactly those scripts once each, then export the
   changed frames into `artifacts/[ID]/` as after-change evidence.
4. **audit** (read only): export the frames in scope; findings as EVIDENCE (location, rule or token,
   artifact) or PREFERENCE (separate, never a defect).
5. Write `artifacts/[ID]/manifest.md`: every export with its frame, viewport and the script that
   produced any JSON.

## Acceptance criteria (template)
- Only [file], [page/frames] were read or changed; no other file, page or library.
- design-to-code: tokens of [set] are in [code file] with the same names and values (`tokens-diff`
  reports no difference); [components] implement [frames] at [viewports].
- code-to-design: [frames] in [file] show [change], as the after-change exports show; nothing outside
  the approved scripts was run.
- audit: every finding has a frame, a rule or token, and an exported artifact; preferences separate.
- Accessibility: text/background pairs in [frames] meet [4.5:1] (`contrast`).

## Verification
- Registered checks: `workflows.py tokens-diff`, `workflows.py contrast`; for code-to-design the
  outbound evidence of gates.md (GO VERIFIED, `penpot.txt` in the approved payload).
- The Judge reads `manifest.md`, the exported images and JSON listed in the review package's
  Artifacts section, and the approved `penpot.txt`. It cannot see the Penpot file itself: a criterion
  about the file is judged only from exports made after the change; without them it is BLOCKED.

## Stop conditions
- Penpot tools are not available: say in one line that Penpot is not connected (setup in
  docs/penpot-setup.md) and continue with `ux-ui` or `frontend` from code, tokens and screenshots
  where the task allows; otherwise BLOCKED.
- The tab is suspended or disconnected: report it once; do not loop on retries.
- A permission prompt for a Penpot tool is denied: stop; never try the same action another way.
- The same script fails twice: stop and report.
- The reverse direction in the same session, or a second audit: the ledger refuses; it is a new
  session the user asks for.

## In a product delivery
When a delivery (product-delivery playbook) uses Penpot for its UX or UI stage, each Penpot task is
still one of the three variants above, with the same gates:
- UX maps, wireframes and UI boards, components and design tokens created or changed in the file are
  `code-to-design` work: gated outbound, the change plan shown and approved. Keep scripts small (one
  board or token set per script) and confirm each write with a read-only call; do not rely on an
  export alone.
- Design-to-code reads the approved boards and tokens; the delivery's UI version must be approved first.
- Exports of the boards in scope are evidence: `D evidence add DID --kind design-export --source
  penpot-export`; record the stage with `--origin penpot:[direction]`.
- One direction at a time: the delivery refuses a stage version whose Penpot direction reverses the
  previous one without the user's words, on top of the ledger's one-direction-per-session rule. Never
  run a design-to-code-to-design loop.
- Remote Penpot MCP cannot export to local files (official documentation): exports then come from the
  user, or the criterion is BLOCKED.
- Penpot not connected: wireframes as SVG or HTML previews, screenshots and the project's own assets,
  recorded with `--origin local`. Say in one line that Penpot was not used.

Capabilities were checked against the official Penpot MCP documentation (help.penpot.app/mcp) for
0.7.0: the same six tools, local and remote modes; tokens can be read and created through the MCP
server. Check it again before changing this playbook's tool policy.

## Rollback
Penpot's version history or the duplicate the user made before the go. AgentCore does not undo
design changes by script; the user restores the version.
