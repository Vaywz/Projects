# 0005: OpenAI Observer, Codex, Penpot and security readiness stay optional and outside the core

Date: 8 December 2026. Status: accepted (0.2.0); implementation deferred.

**Context.** Four integrations were evaluated: an independent Observer on an OpenAI model, Codex
interoperability, a Penpot design workflow, and a security-readiness extension inspired by
crypto-readiness-kit. Each adds dependencies, credentials, external data flows or a second
orchestration path.

**Decision.** The core stays useful without any of them. 0.2.0 ships only their designs
([optional-integrations.md](../optional-integrations.md)): a provider-neutral Observer contract whose
default is the native Claude Observer, guidance for one project used by both Claude Code and Codex, a
Penpot extension architecture with activation requirements, and the shape of a separate
security-readiness extension. Nothing is installed, connected or called; no credential is configured.
Each would be built later as a separate, opt-in extension, vetted and approved on its own.

**Consequences.** No paid external call, MCP server or API key enters 0.2.0. A future adapter must meet
the conditions in the design (explicit opt-in, bounded and sanitised requests, no fallback loops, no
private data without authorisation).

**Update, 0.4.0.** The Penpot design workflow is now implemented as an optional playbook of
`specialized-workflows`, still outside the mandatory pipeline and with no server, setting or credential
shipped ([0007](0007-specialized-workflows-as-playbooks.md),
[0008](0008-penpot-tool-access-and-role-separation.md)). The OpenAI Observer, Codex interoperability and
the security-readiness extension remain designs only; 0.4.0 does not implement them.

**Update, 0.8.0.** The security-readiness extension is implemented as the optional, explicit
`crypto-readiness` playbook and the crypto inventory of `lib/agentcore_infra.py`
([0015](0015-infrastructure-governance.md)): metadata only, nothing installed, connected or changed. The
OpenAI Observer and Codex interoperability stay out of scope.
