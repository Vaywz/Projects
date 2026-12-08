# Stack note: Node.js

Detected by: `package.json` without a frontend framework, or a server framework in it (Express,
Fastify, NestJS, Koa, Hono).
A project skill or `.claude/rules/` file for this code base comes first.

- Read first: `package.json` (scripts, engines, type module or commonjs), the route or handler and its
  test; the lock file only to know the package manager.
- Conventions: the project's package manager (npm, pnpm, yarn) only; its validation library (zod, joi,
  class-validator); async errors handled, not swallowed.
- Tests: the declared `test` script, the affected file only.
- Pitfalls: adding dependencies for one function, secrets in committed config, unhandled promise
  rejections, `npm install` changing the lock file outside the task.
