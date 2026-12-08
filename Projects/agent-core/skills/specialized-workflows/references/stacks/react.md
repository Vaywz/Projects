# Stack note: React

Detected by: `react` in `package.json` (also Next.js, Remix, Vite projects).
A project skill or `.claude/rules/` file for this code base comes first.

- Read first: `package.json` (scripts, versions), the component, its styles and its test.
- Conventions: function components and hooks; the project's state, routing and styling choices
  (CSS modules, Tailwind, styled components) as they are; existing UI library components first.
- Accessibility: semantic elements over `div` with handlers; labels tied to inputs; focus managed in
  modals and route changes.
- Tests: the project's runner (Vitest or Jest, Testing Library); Playwright only as configured.
- Pitfalls: new dependencies for small needs, effects without dependency lists, keys from indexes in
  changing lists, client-only metadata where SEO needs a server-rendered head.
