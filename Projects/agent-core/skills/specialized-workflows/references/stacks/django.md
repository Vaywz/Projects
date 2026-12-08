# Stack note: Django and Python

Detected by: `manage.py`, or `django` in `pyproject.toml` / `requirements*.txt` (Python by either file).
A project skill or `.claude/rules/` file for this code base comes first.

- Read first: `pyproject.toml` or requirements (versions), the app's `urls.py`, view, form or
  serializer, model and test. Never read or print secrets from settings or `.env`.
- Conventions: validation in forms or DRF serializers; permissions in DRF permission classes or
  decorators; ORM queries (no string-built SQL); settings per environment.
- Migrations: `makemigrations` output committed per app; reversible operations; `RunPython` with a
  reverse function.
- Tests: pytest or `manage.py test`, the affected module only.
- Pitfalls: `DEBUG = True` in production settings, N+1 without `select_related`/`prefetch_related`,
  missing CSRF on forms.
