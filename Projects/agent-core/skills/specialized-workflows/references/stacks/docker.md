# Stack note: Docker

Detected by: `Dockerfile`, `docker-compose.yml`, `docker-compose.yaml`, `compose.yml`, `compose.yaml`.
A project skill or `.claude/rules/` file for this setup comes first.

- Read first: the Dockerfile and the compose file; the `.env.example` names only, never `.env` values.
- Conventions: pinned base image tags (a digest where the project uses them), multi-stage builds,
  non-root user, `.dockerignore` keeps secrets and `node_modules` out of the context.
- Validate with `docker compose config` (read-only) when Docker is installed.
- Secrets through environment or secret mounts, never build args or image layers.
- Pitfalls: `latest` tags, `docker system prune` or volume removal as part of a task (risky), ports
  published wider than needed.
