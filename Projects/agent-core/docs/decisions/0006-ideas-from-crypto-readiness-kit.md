# 0006: What 0.2.0 learned from crypto-readiness-kit

Date: 8 December 2026. Status: accepted (0.2.0).

**Source.** https://github.com/MDGrey33/crypto-readiness-kit, commit
`054afeb662fcba706e206998d8f8625a53680185`, MIT licence (copyright 2026 MDGrey33 and the
crypto-readiness-kit contributors). Fetched into quarantine with `quarantine.py` (tree sha256
`f19f4fdee2fdbcb3bfd068335ca1d1b1587dcd0006ef1afcea118062c324ed32`), scanned with `scan.py`, and read
as reference material; nothing in it was run. Files read: README, AGENTS.md, CONTRIBUTING.md,
SECURITY.md, LICENSE, CODEOWNERS, the four decision records, the threat model, the security review,
the playbooks index and the `contribute` and `crypto-inventory` skills.

**Taken as ideas, in our own words** (no text or code was copied, so no licence notice is required;
the source is named here for provenance):

- Instructions first, with progressive disclosure: a short top-level instruction file, skills loaded on
  demand, and detail in references, playbooks and templates (here: `project-extensions.md`).
- Short decision records with context, decision and consequences (this folder).
- A threat model and a security review of the instructions themselves, kept beside them (the
  hard-versus-advisory statements in 0002 and the README follow that habit).
- Separating collecting evidence from interpreting it (the ledger's review package; the Judge
  interprets).
- A controlled contribution path in which the contributor's environment is stripped out before
  anything is proposed upstream (CONTRIBUTING.md, `project-extensions.md`).
- Playbooks with triggers, steps, verification and rollback, as a shape a project may use.

**Not adopted.**

- Its rule that the user's request is the approval for sending or changing things outside the
  workspace: AgentCore's go is the user's reply after they saw the review, never the request.
- Its cryptography and post-quantum content, scheduled news watch and Codex-first stance: domain- and
  tool-specific, not universal rules. They are at most the subject of a separate optional extension
  (0005).
- Its claims about other assistants: not relevant to this plugin.

**Consequences.** No `vetted` record is needed because no outside content entered the plugin; this
record is the provenance. A future security-readiness extension that reuses any of its text goes
through `vetting-inbound-skills` with its own record and keeps the MIT notice.
