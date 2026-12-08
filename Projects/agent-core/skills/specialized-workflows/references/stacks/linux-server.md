# Stack note: Linux server environments

Detected by: `ansible.cfg`, a `deploy/` folder, `*.service` units at the top level or in `deploy/`,
`Procfile`, `Vagrantfile`.
A project skill or `.claude/rules/` file for these servers comes first.

- Everything that runs on a server leaves this machine: `gate: outbound`, `risky`, with the exact
  commands in the plan and the user's go. Prefer changing the repository's provisioning files over
  commands on a server.
- Conventions: services under systemd with restart policies; least privilege (no root for app
  processes); configuration in files under version control; secrets outside the repository.
- Rollback: the previous release directory or tag, a config backup made by the plan.
- Pitfalls: interactive commands in plans, `rm -rf` with variables, firewall changes that lock out
  access, package upgrades bundled into an unrelated task.
