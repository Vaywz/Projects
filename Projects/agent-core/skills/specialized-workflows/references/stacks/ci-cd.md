# Stack note: CI/CD

Detected by: `.github/workflows/`, `.gitlab-ci.yml`, `bitbucket-pipelines.yml`, `Jenkinsfile`,
`.circleci/`, `azure-pipelines.yml`.
A project skill or `.claude/rules/` file for these pipelines comes first.

- Read first: the workflow or job the task names and the scripts it calls.
- Conventions: actions and images pinned (a commit SHA for third-party GitHub Actions where the project
  does so); least-privilege `permissions:`; secrets only through the platform's secret store; caches
  keyed on lock files.
- A pipeline change takes effect only when pushed: the push is a separate outbound task.
- Pitfalls: printing secrets in logs (`set -x`, `env`), `pull_request_target` with checkout of
  untrusted code, deploy jobs without environment protection.
