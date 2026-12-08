# 0007: Specialized workflows are on-demand playbooks, not agents

Date: 8 December 2026. Status: accepted (0.4.0).

**Context.** Projects need domain-specific guidance (architecture, backend, frontend, UX/UI, database,
QA, DevOps, security, performance, technical SEO) and stack awareness (Laravel, WordPress, React, Vue
and Inertia, Django, Node.js, SQL, Docker, Nginx, Linux servers, CI/CD). An agent per specialization
would multiply prompts, tool grants, invocations and budgets, and load instructions that most tasks
never need.

**Decision.**
- One skill, `specialized-workflows`: a short router `SKILL.md`, one playbook per domain
  (`references/workflows/`) and one short note per stack (`references/stacks/`), loaded only on demand.
  Every playbook has the same sections: trigger, preconditions, tools, steps, an acceptance-criteria
  template, verification, stop conditions and rollback.
- Routing is deterministic: `workflows.py detect` reads a fixed list of configuration files at the
  project's top level (no repository walk); `suggest` returns at most two playbooks (three on request)
  and only the stack notes they use. A playbook for a tool the user names (Penpot) is kept whenever it
  matched. Project skills and rules come first.
- The existing agents adopt the playbook: the Concierge chooses criteria from the template and records
  the playbook on the task (`--workflow`); the Builder follows it; the Judge reads only its
  Verification section. No new agent, role, invocation type or budget.
- Templates never widen a task: the Concierge takes only the criteria the request needs, and
  criteria stay immutable once recorded.
- The ledger validates playbook names and caps them at three per task.
- No technology is hard-wired into the core: stack notes are references loaded only when detected.

**Consequences.** One more skill description in every session's context; everything else loads only
when routed. Routing by keywords can miss or over-match; `workflows.py list` and the Concierge's
judgement cover the gaps, and the cap keeps an over-match cheap. Project-specific workflows stay in the
project as project skills (`--workflow project:[skill]`).
