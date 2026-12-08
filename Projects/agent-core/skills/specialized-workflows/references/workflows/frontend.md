---
name: frontend
title: Frontend development
summary: components, pages, styling, responsive behaviour and accessibility in the user interface
triggers: frontend, front-end, component, ui component, page layout, responsive, mobile view, breakpoint, css, tailwind, scss, styling, stylesheet, button, form field, modal, navbar, accessibility, a11y, aria, keyboard navigation, focus state, design system, vue component, react component, template, blade
stacks: react, vue-inertia, wordpress, php-laravel, node
min_mode: standard
---

# Frontend development

Use only the criteria the user's request needs. This playbook never adds scope.

## Trigger
A change to what users see or interact with in the browser.

## Preconditions
- The existing design system is located before anything is written: component folder, tokens (CSS
  custom properties, Tailwind config, theme file), the breakpoints the project uses.
- For a new screen with no design or spec, the layout is a `ux-ui` question first.

## Tools
Read, Grep, Edit; the project's declared lint, build and test commands. Visual evidence only through
`visual-qa`, and only when the request is visual.

## Steps
1. Find the component or page and the nearest existing component that does something similar; reuse
   it before writing a new one.
2. Use tokens and utility classes the project has; no raw colours, sizes or font stacks where a
   token exists.
3. Semantic elements first (button, label, nav, headings in order); ARIA only where HTML has none.
   Every input has a label, every meaningful image an alt text, focus stays visible.
4. Check the layout at the project's breakpoints: no horizontal scroll, no clipped text.
5. No new dependency unless the request asks for it; adding one is `risky` and the user's decision.

## Acceptance criteria (template)
- Responsive: at [widths, e.g. 360/768/1280 px] [component] has no horizontal overflow or clipping.
- Accessibility: [controls] are keyboard reachable with a visible focus; inputs labelled; images
  have alt text; text contrast meets [WCAG 2.2 AA, 4.5:1] using the project's tokens.
- Component consistency: [new UI] reuses [existing components] instead of copies.
- Design-system compliance: colours, spacing and type come from [tokens]; no hard-coded values in
  [files] where a token exists.
- No unnecessary dependencies: package manifests and lock files unchanged.
- Builds and lints with the project's commands.

## Verification
- Registered checks: `git diff --stat` (manifests and lock files absent unless requested); the
  project's lint/build command; `workflows.py contrast FG BG --min 4.5` for named colour pairs.
- The Judge reads the changed components and greps them for hex colours and pixel values where tokens
  exist. Screenshots and exports, when the task has them, come from `visual-qa`.

## Stop conditions
- No design and no spec for a new screen: ASK_USER or a `ux-ui` task.
- The change needs a new package or a design-system change outside the request: ASK_USER.

## Rollback
Git revert of the task's files; nothing installed.
