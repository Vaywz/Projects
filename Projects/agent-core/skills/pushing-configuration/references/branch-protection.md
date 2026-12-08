# Branch protection for the remote (prepared, applied by the repository owner)

Rule: changes reach `main` only through a pull request; no direct pushes, no force pushes, no
deletion. Apply once the remote exists and `main` holds its first (empty) commit: applied earlier,
it refuses the bootstrap push. It needs admin rights on the repository, and on a private repository
a paid plan. This is a setting on the remote, not a hook: it holds for every person and every tool.

## GitHub

Replace `[owner]/[repo]`. Needs admin rights on the repository.

```bash
gh api -X PUT repos/[owner]/[repo]/branches/main/protection --input - <<'JSON'
{
  "required_status_checks": null,
  "enforce_admins": true,
  "required_pull_request_reviews": {
    "required_approving_review_count": 0,
    "dismiss_stale_reviews": false,
    "require_code_owner_reviews": false
  },
  "restrictions": null,
  "allow_force_pushes": false,
  "allow_deletions": false,
  "required_linear_history": false,
  "required_conversation_resolution": false
}
JSON
gh api repos/[owner]/[repo]/branches/main/protection   # read back and check
```

`enforce_admins: true` makes the rule hold for admins too. This default requires a pull request and
nothing more: no second approver. If the team decides each change needs a colleague's approval, set
`required_approving_review_count` to `1` (and optionally `dismiss_stale_reviews` and
`required_conversation_resolution` to `true`). Private repositories need a paid plan for branch
protection (or a ruleset).

Web route: Settings, Branches, Add branch protection rule, `main`: Require a pull request before
merging (required approvals: 0 unless the team decides otherwise), Do not allow bypassing the above
settings; leave Allow force pushes and Allow deletions off.

## GitLab

Settings, Repository, Protected branches, `main`: Allowed to merge: Maintainers; Allowed to push and
merge: No one; Allowed to force push: off.

## Plain git server (bare repository)

No pull requests exist there, and the only way to refuse a direct push is a server-side hook, which
blocks (see `deciding-on-hooks`). Prefer a host with pull requests.
