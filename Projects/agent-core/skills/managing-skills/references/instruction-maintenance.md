# Instruction maintenance (distillation)

Instructions accumulate: a rule added after one incident, a procedure copied into three skills, an
absolute word where a condition was meant. Each costs tokens in every session and some cause needless
rejections or delays. Maintenance makes them shorter and clearer without losing what they protect.

## When

Only when the user asks ("simplify our instructions", "what is outdated", "why do reviews keep
failing"), or in a `managing-skills` batch review when evidence justifies a proposal: rejection
analytics show an instruction-driven pattern, the same correction keeps coming back, or `K check`
reports duplicates or contradictions. Never after every task and never on a schedule.

## Gather the evidence (read-only)

```bash
python3 -I -B "${CLAUDE_PLUGIN_ROOT}/lib/agentcore_quality.py" distill            # proposals, KEEP list
python3 -I -B "${CLAUDE_PLUGIN_ROOT}/lib/agentcore_quality.py" analytics --days 10  # recurring rejections
python3 -I -B "${CLAUDE_PLUGIN_ROOT}/lib/agentcore_knowledge.py" check              # conflicts, duplicates
```

`distill` reads only the project's own instruction files (CLAUDE.md, AGENTS.md, `.claude/skills`,
`.claude/rules`, `.claude/agents`) through the knowledge engine's read policy (Read-deny rules and
exclusions apply) and writes nothing. It lists absolute wording on working preferences, duplicated
lines, files too long to load cheaply, and lines that may weaken a mandatory policy, and it lists the
hard invariants as KEEP.

## Decide each proposal

Answer, in the proposal itself:

1. Why does the original instruction exist? (its record's `why:`, the commit, the incident, the user)
2. Is that purpose still relevant?
3. What evidence supports changing it? (analytics, repeated corrections, a confirmed outdated fact)
4. Is it a security constraint or a working preference?
5. How does the replacement preserve the intended outcome?

Without an answer to 1 the line stays as it is, and the user is asked only if it blocks work.

## How to rewrite

- Prefer a short principle with its reason over a list of absolutes: "Use tabs in PHP files: the
  formatter in CI rejects spaces" instead of "ALWAYS use tabs".
- Move detailed procedures into the reference or playbook of the skill that needs them, one level deep;
  keep the pointer and the reason in the main file.
- Make conditional what is conditional ("in migrations", "for public endpoints"); keep defaults as
  defaults ("by default", "unless the task says otherwise").
- Do not mechanically remove every NEVER or ALWAYS. Strict wording stays where a boundary is hard.

## Hard invariants: never softened by maintenance

Secret protection; permission refusals; external-action approvals (the user's go); project isolation;
the read-only roles of the Judge and Observer; budget limits; evidence integrity; the prohibition on
forged approvals; the prohibition on unauthorized production operations; and every rule of this
plugin's operating rules. These keep their absolute wording and their technical enforcement (ledger
refusals, tool lists, deny rules). A proposal that would weaken one is rejected, whatever the evidence,
and a line `distill` reports as possibly weakening a policy is reworded to keep the policy, never the
other way round.

## Apply

Through steps 1-6 of `managing-skills`, as any other change: the inventory, the conflict check, an
`own` record update, verification in fresh sessions. In the Concierge pipeline this is a setup task
the user asked for; nothing here changes an instruction file on its own. Batch the accepted proposals
into one change, and close the learning candidates they came from (`learn mark ... --status adopted`).
