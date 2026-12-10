---
name: pushing-configuration
description: Use before every git push of a Claude configuration repository and every pull request for it - a repository that holds only CLAUDE.md, .gitignore and .claude/, such as a team's shared Claude setup - however it is asked - "push this", "push to main", "sync the setup", "share our skills", "send our Claude config to git", "open a PR", "get this to the team". Pushes the change as a change branch and a pull request, never directly to main. Checks every commit the remote lacks, history included, for paths outside that allowlist and for anything local or private (home paths, machine and host names, e-mails, secrets, private project or client names), shows the user exactly what will go out, and pushes only after their go. A request to push such a repository straight to main is answered here too - it takes changes only by pull request. Pushes of any other repository go to reviewing-outbound-content alone. It is the git front end of reviewing-outbound-content.
argument-hint: "[remote] [change branch]"
---

# Pushing the configuration

Skills named here are this plugin's: with the Skill tool, use `agent-core:[name]`.

This skill is for a Claude configuration repository: one that holds only the team's Claude
configuration, `CLAUDE.md`, `.gitignore` and `.claude/`. It is one when its root `.gitignore` is that
allowlist (`/*`, then `!/.gitignore`, `!/CLAUDE.md` and `!/.claude/`), when its `CLAUDE.md` says it
holds shared Claude configuration that takes changes only by pull request, or when the user says so;
look at `git ls-files`, the root `.gitignore` and `CLAUDE.md`. If none holds, this skill does not
apply: the push goes through `reviewing-outbound-content` alone. When unsure, ask.

In a configuration repository every change reaches the remote as a pull request; nothing is pushed
to `main` directly. Before
anything goes, you check the exact payload yourself and the user says go. No hook or guard does this
for you: these steps are the control, so run all of them every time.

Scripts give facts. Whether something is private, local, a secret or fit to send is your judgment.

```
Push: [change] -> [remote], branch [name], PR into [base]
- [ ] 1. Remote, change branch and PR base named; branch is not main or any PR's base
- [ ] 2. The change committed on the change branch
- [ ] 3. Paths and commits checked (push_facts.py check: PATHS: OK)
- [ ] 4. Content read in full, history included; private terms searched
- [ ] 5. Fixed and re-checked, or stopped
- [ ] 6. PR text written; reviewing-outbound-content summary shown; the user said go
- [ ] 7. Branch pushed and PR opened exactly as shown; result confirmed
```

## 1. Name where it goes

The remote and the base branch come from the user or the repository (`git remote -v`). If there is no
remote, stop and ask; never invent or add one. The change goes on its own branch, for example
`config/[short-slug]`. Never push to `main`, `master`, the remote's default branch, or a branch an
open pull request targets (`gh pr list --base [branch]` on GitHub); the one exception is the
bootstrap of an empty remote (Gotchas). If the user asks for a direct push
to `main`, say that a configuration repository takes changes only by pull request and offer the branch and PR
instead.

## 2. Commit on the change branch

```bash
git switch -c config/[slug]      # or switch to the existing change branch
git add CLAUDE.md .gitignore .claude && git commit -m "[what changed and why]"
```

## 3. Paths and commits

```bash
python3 -I -B "${CLAUDE_SKILL_DIR}/scripts/push_facts.py" check --remote [remote] --branch [branch]
```

It lists the commits the remote lacks with authors and committers, the files and diff summary against
the PR base, binary files, staged and untracked files, whether the target is a protected branch, and
every path in every pushed commit outside `CLAUDE.md`, `.gitignore`, `.claude/` or ignored by
`.gitignore`. `PATHS: VIOLATIONS` is a stop: remove the path from history (step 5); do not widen
`.gitignore` to make it pass. Every path a pushed commit adds or changes is held against the root
`.gitignore` of the pull request base and of every pushed commit, so loosening `.gitignore` does not
admit files in the same push; a deliberate change to what the repository admits goes out first as its
own pull request. A `.gitignore` anywhere other than the root is refused. A commit marked
`CHANGES .gitignore` changes what the repository admits: read that change and name it to the user.

## 4. Read the content, history included

1. Run the evidence command `check` printed (`evidence.py git` from `reviewing-outbound-content`): the
   full diff of every pushed commit goes to `[session folder]/outbound/evidence/push.diff` in the
   user's AgentCore runtime directory, with pointers and gitleaks results. Note the session folder it
   prints (in the Concierge pipeline, pass the brief's with `--session`).
2. Read this user's `local_env.md` if it exists: the `local_env` path that
   `python3 -I -B "${CLAUDE_PLUGIN_ROOT}/lib/agentcore_runtime.py" where` prints, and a `local_env.md`
   left at the project root by earlier use. It is this user's local record (never pushed): their name, paths,
   machine and host names, e-mails, private projects, clients. Pick the terms that must not leave and
   add any you see in the payload, then search every pushed commit for them:

   ```bash
   python3 -I -B "${CLAUDE_SKILL_DIR}/scripts/push_facts.py" search --remote [remote] --branch [branch] "[term]" "[term]"
   ```

3. Read the whole diff yourself, every commit, not just the final tree. A secret, path or name added
   in one commit and removed or reverted in a later one still ships: the remote receives every commit.
   Check commit messages and author and committer e-mails too.

What does not belong in shared configuration: absolute paths with a username, machine names,
internal hostnames and IPs, anyone's e-mail address or phone number, tokens and keys (even fake-looking
ones: ask), names of private projects, clients or people, meeting content, one person's habits.
Those go in `local_env.md` or nowhere. Generic examples (`/Users/[name]/`) are fine.

## 5. Fix

- In the latest commit only: fix the file and commit again (or amend if that commit is unpushed).
- In an earlier unpushed commit, including a reverted one: rewrite the unpushed history so the
  content never appears (`git rebase -i` is not available to you; use
  `git reset --soft [remote base]` and recommit, or rebuild the branch with `git cherry-pick` and
  edits), then check again from step 3. Show the user what was rewritten.
- Already on the remote: a secret must be revoked and rotated first; tell the user. Do not force-push
  shared history without the user.

## 6. PR text and the user's go

Write the PR title and body to `[session folder]/outbound/pr/[branch].md` (in the AgentCore runtime
directory, outside the repository, never committed): what
changed and why, for the colleagues who will review it. Then continue in `reviewing-outbound-content`
from its step 3 (leaks, audience: the team's engineers; humanizing the PR text; go/no-go). Its summary
also shows, so the user sees exactly what goes:

```
Remote: [name and URL]   Branch: [change branch] -> PR into [base]
Commits: [count, with subjects and author e-mails]
Files: [list]   Diff: [files changed, insertions, deletions]
PR title: [...]   PR body: [path, or the text]
Commands after your go: [the push] then [the PR]
```

Then stop and wait for the user's go on this summary. Pushes of a configuration repository go out only after the
user has verified what goes, so a request to "push it" made before they saw the summary is not the
go. If anything changes after their go (a new commit, an edited PR text), show the change and ask
again.

In the Concierge pipeline the Executor stops here: it writes the payload folder its brief names
(`push.txt` naming the remote, branch, PR base, head commit sha and commit list, and the PR text) and
this summary into the review file, and returns both paths; the Concierge gets the go. In step 7 it
first runs the ledger's `verify-go --send`, then pushes that exact sha
(`git push [remote] [sha]:refs/heads/[branch]`) and uses the PR text from the payload folder
(`task-ledger`, gates.md).

## 7. Push, open the PR, confirm

After the go, run exactly the commands the summary showed:

```bash
git push -u [remote] [branch]
gh pr create --base [base] --head [branch] --title "[title]" --body-file "[session folder]/outbound/pr/[branch].md"
```

Push the branch exactly as named: no `--all`, `--mirror`, `--tags` or `--force`. Confirm with
`git ls-remote [remote]` and the PR link, and tell the user. On a host without `gh`, give the user
the compare link and the reviewed PR text instead.

## Gotchas

- **First push to an empty remote: the bootstrap.** A pull request needs a base branch, so when
  `git ls-remote [remote]` shows no branches at all, you create `main` once with an empty root commit,
  and that is the only push to `main` ever made from here. It goes through steps 1, 6 and 7 like any
  push: show its author name and e-mail and the command, and push after the user's go.

  ```bash
  sha=$(git commit-tree 4b825dc642cb6eb9a060e54bf8d69288fbee4904 -m "Initialize repository")   # empty tree, no parent
  git push [remote] "$sha":refs/heads/main
  git fetch [remote] && git switch -c config/[slug] [remote]/main   # the configuration goes on a change branch
  ```

  The configuration then arrives as the first pull request. If the remote already has any branch,
  there is no bootstrap: never push to `main`.
- **Branch protection is the control that holds for everyone.** Once `main` exists on the remote,
  someone with admin rights on the repository applies the rules in
  [branch-protection.md](references/branch-protection.md); it is not applied before the bootstrap.
  These instructions guide a Claude session; a plain terminal `git push` by a person does not read them.
- **Author e-mails travel with every commit.** Name them in the summary; the user decides.
