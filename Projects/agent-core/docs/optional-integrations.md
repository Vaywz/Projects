# Optional integrations: designs, not implementations

Sections 1, 2 and 4 are designs only, not part of AgentCore: nothing there is installed, connected,
configured or called. Section 3 (Penpot) is implemented in 0.4.0 as an optional playbook. The plugin
works fully without any of them ([decision 0005](decisions/0005-optional-integrations-outside-the-core.md)).
Each would become a separate, opt-in extension, brought in through `vetting-inbound-skills` and built
through `managing-skills`, with the user's approval for any dependency, credential or paid call.
Details below were checked against the vendors' documentation on 8 December 2026; check again before
building.

## Contents
- 1. A provider-neutral Observer (optional OpenAI implementation)
- 2. Codex interoperability
- 3. Penpot UX/UI workflow
- 4. Security-readiness extension

## 1. A provider-neutral Observer

**Default.** The native `agent-core:observer` (Claude, Haiku at low effort, read-only tools). It stays
the default and the fallback; nothing below replaces the Judge or the user's go.

**Contract.** Any Observer, native or external, takes a small request and returns one structured
verdict; the Concierge records it word for word with `T record-observer` as today.

Request (built by the Concierge, never by the external side):

```json
{
  "mode": "safety | loop",
  "task": {"id": "T1", "title": "...", "acceptance": ["..."], "gate": "outbound | inbound | setup | none", "risky": true},
  "plan_steps": ["step text, paths relative to the project, secrets removed"],
  "history": [{"attempt": 1, "error_fp": "...", "failing_criteria": ["C2"], "hypothesis": "..."}],
  "budget": {"attempts_left": 1, "invocations_left": 4}
}
```

Response (JSON Schema, valid for strict structured outputs: every field required, no extra fields):

```json
{
  "type": "object",
  "additionalProperties": false,
  "required": ["verdict", "reasons", "conditions", "forbid", "try", "not_checked"],
  "properties": {
    "verdict": {"type": "string", "enum": ["CLEAR", "BLOCK", "LOOP", "STOP"]},
    "reasons": {"type": "array", "items": {"type": "string"}},
    "conditions": {"type": "array", "items": {"type": "string"}},
    "forbid": {"type": ["string", "null"]},
    "try": {"type": ["string", "null"]},
    "not_checked": {"type": "array", "items": {"type": "string"}}
  }
}
```

The adapter renders it into the native report's verdict lines (`OBSERVER: CLEAR`, `BLOCK - ...`,
`FORBID ...` and `TRY ...`, or `STOP - ...`), so the ledger needs no change.

**OpenAI implementation (deferred).** OpenAI's Responses API supports strict structured outputs
(`text.format` with `type: json_schema`, `strict: true`); refusals arrive as a separate `refusal`
content part, and a reply cut off by `max_output_tokens` has `status: "incomplete"`. A mini-class model
is the cost-efficient choice; which ones support strict schemas must be checked in OpenAI's current
model list at build time. A Claude subagent's `model` field cannot select an OpenAI model, so this is
not an agent definition: it would be a small standard-library script the Concierge runs through Bash,
in place of the native Observer, when the user has opted in.

Conditions the adapter must meet:

- Opt-in per user in the runtime `config.json` (`observer.provider`, `observer.model`), off by default.
- The API key only from the environment or the OS credential store; never in a project, in `.claude/`,
  in the runtime folder or in git.
- The request above only: no source files, no full logs, no paths outside the project, secrets
  redacted, size-capped (for example 8 KB). Sending even that is outbound: the user approves the data
  flow once, through `reviewing-outbound-content`, before the first call.
- One request per Observer invocation, counted by `T invoke` like any other; a timeout (for example 30
  s), `max_output_tokens` and a per-session cost cap; no retry loop and no automatic fallback to another
  provider. On error, timeout, refusal or an invalid response the adapter returns
  `OBSERVER: BLOCK - external observer unavailable: [reason]` (SAFETY) or `STOP` (LOOP), and the
  Concierge may then use the native Observer within the same budget.
- No filesystem or code-writing tools on the external side; the adapter writes nothing but its stdout.

## 2. Codex interoperability

Claude Code reads `CLAUDE.md` and `.claude/skills/`; OpenAI Codex reads `AGENTS.md` (from the project
root down to the working folder, 32 KiB combined by default, `AGENTS.override.md` first in each folder)
and `.agents/skills/` (repository) or `~/.agents/skills/` (personal). Both use the `SKILL.md` format of
the Agent Skills standard: a folder with `name` and `description` frontmatter, a body and optional
`scripts/`, `references/` and `assets/`, loaded progressively.

For a project used with both:

- Shared facts in `AGENTS.md`; `CLAUDE.md` imports it with `@AGENTS.md` and adds only Claude-specific
  lines. One source, no conflicting copies.
- Shared references, playbooks and templates in one provider-neutral folder the project chooses;
  skills of either tool link to it.
- One location per skill. A skill both tools need lives in one of `.claude/skills/` or
  `.agents/skills/`, and the other side's instruction file says where; `inventory.py` reports a skill
  that exists in both.
- AgentCore's agents, ledger and gates are Claude Code features; Codex sessions follow the project's
  `AGENTS.md`. AgentCore does not orchestrate Codex and 0.2.0 installs nothing for it.

A later version may add a check that flags drift between the two instruction files; a second
orchestration platform is not planned.

## 3. Penpot UX/UI workflow (implemented in 0.4.0)

Implemented as the optional `penpot` playbook of `specialized-workflows`, together with `ux-ui` and
`visual-qa`. The 0.2.0 design here proposed separate Designer and Visual Verifier roles; 0.4.0 keeps
the four agents instead: the Builder uses the Penpot tools, and the Judge reviews exported evidence.

- Playbook: `skills/specialized-workflows/references/workflows/penpot.md`.
- Setup and authentication (the user's own, never automatic): [penpot-setup.md](penpot-setup.md).
- Tool access and role separation: [decision 0008](decisions/0008-penpot-tool-access-and-role-separation.md).

## 4. Security-readiness extension

Inspired by crypto-readiness-kit ([decision 0006](decisions/0006-ideas-from-crypto-readiness-kit.md)),
as a separate optional extension, never in the core:

- read-only inventories of technology and cryptography in the user's chosen systems, recording where
  secrets are and never their values;
- dependency readiness (versions, end-of-support, advisories against the inventory);
- provider advisory tracking, on request only (no scheduled monitoring by default);
- playbooks with triggers, steps, verification and rollback; migration and rollback documentation.

Boundaries: it never scans production systems or networks on its own, starts no scheduled monitoring,
and performs no migration; every change goes through the core pipeline, its gates and the user's
change process. Any text reused from the kit is vetted, keeps its MIT notice and is approved separately.
