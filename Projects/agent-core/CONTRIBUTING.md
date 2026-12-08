# Maintaining and contributing to AgentCore

AgentCore is the stable core shared by every project that installs it
([decision 0001](docs/decisions/0001-stable-core-and-project-layers.md)). It changes only here, through
this workflow, and reaches projects only as a new version.

## From a project: proposing a change

Projects never edit the installed plugin and never push to this repository from project work. When a
project finds an improvement that would help every project:

1. Write it in general terms: what goes wrong or could be better, the proposed change, and how it was
   seen. No client, project, host or person names, no paths, no secrets, nothing the client owns.
2. Run `agent-core:reviewing-outbound-content` on it with the maintainers as the audience, and send it
   only after the user's go, as an issue or pull request to this repository.
3. Keep using the project's own extension until a release covers it; then retire the extension through
   `agent-core:managing-skills`.

The details are in `skills/managing-skills/references/project-extensions.md`.

## In this repository: making a change

1. Work in a clone of this repository, on a branch. Never edit the copy in Claude's plugin cache.
2. Change the smallest thing that does the job. Keep the security policies, approval gates, runtime
   isolation and read-only agents intact; a change that relaxes one needs its own decision record.
3. Content from outside goes through `vetting-inbound-skills` first; ideas from outside are written in
   our own words, with the source named in a decision record.
4. Add or update a decision record in `docs/decisions/` for any lasting design choice.
5. Run the checks from the repository root:

   ```
   python3 -B tests/test_agentcore.py
   claude plugin validate .
   ```

6. Load the changed plugin in a scratch project (`claude --plugin-dir [this folder]`, with the installed
   copy disabled) and run the manual checks in the README that the change touches.

## Releasing

1. Set the same new version in `.claude-plugin/plugin.json` and in the `agent-core` entry of the
   repository root's `.claude-plugin/marketplace.json`; mention it in the README's first paragraph and layout.
2. Add a section at the top of `CHANGELOG.md`: what changed, what users must do, migration limits.
3. `python3 -B tests/test_agentcore.py` checks that the versions agree.
4. Open a pull request (outbound review first); after the merge, tag the release (`v0.2.0`).
5. Users update with `claude plugin marketplace update agent-core` and
   `claude plugin update agent-core@agent-core`. Their project extensions and runtime state are kept.
