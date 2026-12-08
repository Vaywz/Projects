# Stack note: Vue and Inertia

Detected by: `vue` in `package.json`; Inertia by `@inertiajs/*` in `package.json` or
`inertiajs/inertia-laravel` in `composer.json`.
A project skill or `.claude/rules/` file for this code base comes first.

- Read first: `package.json`, the page component (`resources/js/Pages/` in Laravel projects), its
  layout and shared components.
- Conventions: the project's API style (Composition or Options API) as it is; props from the server
  controller (`Inertia::render`) instead of extra API calls; forms with the Inertia form helper and
  server-side validation errors.
- Head and SEO: Inertia's `Head` component, or server-side rendering when the project uses it.
- Tests: the project's runner (Vitest, Jest) and backend feature tests for the controller.
- Pitfalls: duplicating validation only on the client, leaking server data through shared props.
