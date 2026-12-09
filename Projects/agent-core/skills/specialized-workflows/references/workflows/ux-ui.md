---
name: ux-ui
title: UX/UI design
summary: user flows, layout plans, design tokens, design-system consistency, accessibility review and design audits, with or without Penpot
triggers: ux, ui design, user experience, user flow, wireframe, mockup, prototype, layout plan, design tokens, design audit, design review, design system, style guide, typography scale, colour palette, color palette, usability, information architecture
stacks: react, vue-inertia, wordpress
min_mode: standard
---

# UX/UI design

Use only the criteria the user's request needs. This playbook never adds scope.

## Trigger
Design work: a flow, a layout plan, tokens, a component spec, an accessibility review or an audit.
Penpot is optional: when the user names a Penpot file, add `penpot` (penpot.md); otherwise this
playbook works from the code, its tokens and screenshots the user supplies.

## Preconditions
- The target is named: screens, components or the token set, and the breakpoints that matter.
- The source of truth is named: existing code and tokens, a Penpot file, or screenshots.

## Tools
Read, Grep; Write for a spec or HTML/CSS prototype in the place the user asks for; `workflows.py
contrast` and `tokens`/`tokens-diff`; Penpot only through penpot.md.

## Steps
1. Inventory what exists: tokens (colour, spacing, type, radius), the components the target uses,
   breakpoints. Use `workflows.py tokens FILE` on the token source.
2. Flows and states: for each screen, the happy path and the empty, loading and error states.
3. Layout plan per breakpoint: what stacks, hides or reflows; minimum target sizes (24x24 px CSS,
   WCAG 2.2 AA).
4. Accessibility: contrast of every text/background token pair used (`workflows.py contrast`), focus
   order, labels, motion that can be reduced.
5. Audit or review: each finding names the screen or component, the rule or reference it breaks, and
   the evidence. Preferences are listed separately and never as defects.

## Acceptance criteria (template)
- The flow covers [goal] including the empty, loading and error states of [screens].
- The layout plan defines [components] at [breakpoints].
- Tokens: the spec uses existing token names; new tokens only where [the request] asks, named in
  the project's scheme.
- Accessibility: every text/background pair in [scope] meets [4.5:1 / 3:1 large text]; focus order
  and labels are specified.
- Design-system consistency: [screens] use [existing components]; deviations are listed with reasons.
- Audit: every finding has a location, a rule or reference, and evidence; preferences are separate.

## Verification
- Registered checks: `workflows.py contrast FG BG --min 4.5` per named pair; `workflows.py
  tokens-diff A B` between the spec's tokens and the code's.
- The Judge reads the spec or prototype and the audit; it checks findings against their evidence and
  ignores preferences.

## In a product delivery
For a delivery's UX or UI stage, also read only the stage's reference: `../delivery/ux-mapping.md`
(UX), `../delivery/brand-system.md` (UI), and the approval rules in `product-delivery.md`.

## Stop conditions
- No source of truth and no target named: ASK_USER.
- Penpot named but unavailable: say so in one line and continue from code and screenshots.

## Rollback
Specs and prototypes are new files; delete or revert them. No design file is changed here.
