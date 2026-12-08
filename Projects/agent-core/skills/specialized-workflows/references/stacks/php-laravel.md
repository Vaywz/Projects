# Stack note: PHP and Laravel

Detected by: `composer.json` (PHP), `artisan` or `laravel/framework` in `composer.json` (Laravel).
A project skill or `.claude/rules/` file for this code base comes first.

- Read first: `composer.json` (PHP and package versions), `routes/`, the controller and its Form
  Request, `config/` only for the key the task needs. Never read or print `.env`.
- Conventions: validation in Form Requests; authorization in Policies or Gates; Eloquent and query
  builder bindings (no string-built SQL); jobs for slow work; config through `config()`, not `env()`
  outside config files.
- Migrations in `database/migrations/` with `up` and `down`; factories and seeders for test data.
- Tests: Pest or PHPUnit under `tests/`; run the affected file with the project's declared command.
- Frontend: Blade, or Inertia with Vue or React (see `vue-inertia.md`, `react.md`).
- Pitfalls: `dd()`/`dump()` left in code, mass assignment (`$fillable`/`$guarded`), N+1 without
  eager loading, `APP_DEBUG` in production configuration.
