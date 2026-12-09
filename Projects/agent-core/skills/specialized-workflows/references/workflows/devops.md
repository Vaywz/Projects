---
name: devops
title: DevOps
summary: containers, CI/CD pipelines, web server configuration, deployment and environments
triggers: devops, docker, dockerfile, docker compose, docker-compose, container, image, ci, cd, ci/cd, pipeline, github actions, gitlab ci, workflow file, deploy, deployment, release pipeline, nginx, apache, server config, environment variables, env file, systemd, ansible, kubernetes, k8s, helm, infrastructure, server, servers, production server, staging server, rollback, backup, backups, restore, drift, incident, uptime, health check, service status, certificate expiry
stacks: docker, nginx, linux-server, ci-cd
min_mode: standard
---

# DevOps

Use only the criteria the user's request needs. This playbook never adds scope.

## Trigger
A change to how the project is built, run, configured or deployed.

## Preconditions
- The target environment is named (local, staging, production) and its versions are read from the
  project's files (Dockerfile, compose file, CI file, runtime version files).
- Anything that acts on a remote system (a deploy, a CI run, a server command, a registry push) leaves
  this machine: `gate: outbound`, and `risky`. Production changes need the user's go on the exact plan.
- Credentials are never read, printed or written by the task.

## Tools
Read, Grep, Edit; the tools' own validation where the project has them (for example `docker compose
config`, `nginx -t` on a local copy, a CI linter the project declares).

## Steps
1. Read the current configuration and what consumes it (compose services, CI jobs, server blocks).
2. Change the smallest unit; pin image tags and action versions; keep environment-specific values
   in environment variables or the project's secret store.
3. Validate with the tool's own check, locally.
4. Write the rollback before the change: the previous image tag or commit, the command to restore.
5. A deploy or remote action is a separate outbound task with its plan and the user's go.

## Acceptance criteria (template)
- Environment compatibility: [runtime/image versions] match [the project's versions]; tags pinned.
- Deployment safety: the change validates with [tool check]; [service] restarts without downtime
  beyond [limit] (when stated).
- Rollback: the plan names the previous [tag/commit] and the restore command.
- No credential exposure: no secrets in [files], logs, build args or CI output; secrets come from
  [env/secret store].
- No production change without the user's go on the exact plan.

## Verification
- Registered checks: the project's declared validation command; `git diff --stat`.
- The Judge reads the changed configuration, greps for secret-like values (keys, tokens, passwords,
  private keys), and for an outbound task checks the go and the plan as gates.md says.

## Stop conditions
- It needs credentials, production access or a paid service the user has not provided: BLOCKED.
- No rollback path exists: stop and report before any remote change.
- A remote command fails twice: stop; never retry through another tool.

## Rollback
The rollback written in step 4: previous tag or commit redeployed, configuration reverted through git.

## Governed infrastructure (on demand)
When the task touches a registered or remote environment (a server, a deployment target, a backup, a
certificate, drift, an incident), read `../infrastructure/governance.md` and the one playbook it
needs there (`I playbook` lists them). The task then binds to a registry record (`--infra`), the
read-only DevOps agent may analyse and plan, every server action is a typed operation with the
user's approval of its exact review, and AgentCore itself runs nothing remotely: it simulates or
hands over. Repository-only changes (a Dockerfile, a CI file, a config under version control) stay
with this playbook alone.
