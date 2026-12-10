---
name: reviewing-outbound-content
description: Use before anything leaves this machine, however casually it is asked - git push, pull requests and PR or issue comments, emails, replies and drafts, files shared or uploaded, published pages and artifacts, messages or posts to a channel, calendar invites with guests, webhooks and API calls that carry our content ("send it", "reply to her", "share the doc", "post the summary to the team channel", "sync it", "upload this"). Checks the exact payload for leaks (secrets, personal data, client or company information, internal paths and hostnames, document metadata, git history) and for fit to the audience - customers get something formatted and worded for customers, engineers get what is right to send engineers - so what goes out reflects well on the sender, and gets a go/no-go before sending. Also for "is this ready to send?". Outbound only; content coming in is vetting-inbound-skills.
argument-hint: "[what is going out] [to whom]"
---

# Reviewing outbound content

Skills named here are this plugin's: with the Skill tool, use `agent-core:[name]`.

Everything that leaves the machine is checked once, in its exact final form, before it goes. Two
questions: **could anything here leak**, and **is this right for the people who will read it**? You
judge both; scripts only gather evidence and record the user's go. Nothing goes out that does not
reflect well on the person sending it.

No hook enforces this: the review runs because this instruction says so. Run it before every
outbound action, including one hidden in a script (a deploy, release or sync script sends whatever it
sends), and never look for a route around it.

```
Outbound: [what] -> [destination], audience [who]
- [ ] 1. Destination and audience named
- [ ] 2. Exact payload gathered (evidence.py run)
- [ ] 3. Leaks checked
- [ ] 4. Audience fit checked
- [ ] 5. Fixed what is clearly wrong; flagged what needs the user
- [ ] 6. Prose humanized (or not applicable), changes re-checked
- [ ] 7. Go/no-go shown; the user decided
- [ ] 8. Sent exactly what was reviewed; result confirmed
```

## 1. Destination and audience

Name who will see it and how widely: a public repository (anyone, forever, scraped in minutes), a
private repository (its collaborators and forks), a customer, the team, engineers at a partner, a
mailing list, a link anyone can open. Check the recipient is the intended one: address, repository and
branch, channel, Drive folder. Pick the audience profile in [audiences.md](references/audiences.md).

## 2. Gather the exact payload

Review what will be sent, not what you remember writing.

```bash
python3 -I -B "${CLAUDE_SKILL_DIR}/scripts/evidence.py" git [repo dir] [--session "[session folder]"]  # what a push sends
python3 -I -B "${CLAUDE_SKILL_DIR}/scripts/evidence.py" files [file ...]      # attachments, documents
python3 -I -B "${CLAUDE_SKILL_DIR}/scripts/evidence.py" text [file or -]      # e-mail or message body
```

Run it from the project root. `git` writes the full diff to `[session folder]/outbound/evidence/push.diff`
in the user's AgentCore runtime directory, outside the repository, and prints the session folder: the
one given with `--session` (in the Concierge pipeline, the session folder of the brief), or else a new
outbound session; use that folder for the rest of this review. It prints the commits a push would send (with authors and e-mails), the full diff, file metadata,
gitleaks findings when gitleaks is installed, and pointers (home paths, e-mail addresses, private IPs,
placeholder words). Then **read the whole payload yourself**; the pointers are places to look.

| Action | Payload |
|---|---|
| Push / PR | every commit the remote lacks: diffs, messages, author names and e-mails, binaries; the PR title and body. For a push of a Claude configuration repository (`pushing-configuration` says how to tell), run `pushing-configuration` first; it gathers this payload and returns here at step 3 |
| E-mail / draft / reply | to, cc, bcc, subject, body, every attachment, the quoted thread below |
| Shared or uploaded file | the file, its metadata, comments, tracked changes, hidden sheets and notes; who gets access with what role |
| Page, post, chat message, artifact | the full text and everything it links to or embeds |

## 3. Leaks

Work through [checklist.md](references/checklist.md), "Leaks": credentials (also in earlier commits),
personal data of anyone, client and company information not meant for this audience, internal paths,
usernames, hostnames and IPs, private links, document metadata, files that should never be committed.
A secret that was ever pushed must be rotated; deleting it later leaves it in history. Never put a
secret into your summary; name its location and type.

## 4. Audience fit

Read it as the recipient, using the profile from step 1 ([audiences.md](references/audiences.md)):

- **Is it right for this audience at all?** Internal reasoning, other customers' names, prices, blame,
  or engineering detail a customer should not get. Something fine for engineers may not be fine for a
  customer, and the reverse.
- **Is it in the form they need?** A customer gets the outcome, the impact on them and the next step,
  in their language, without internal ticket numbers or jargon. Engineers get precise, reproducible
  detail. The team gets the short version and the ask.
- **Does it reflect well on the sender?** Tone, typos, placeholders and TODOs, notes to self, claims
  that cannot be backed, a promised attachment that is missing, Markdown that will not render there.

## 5. Fix or flag

Fix what has one right answer (a typo, a stray path, a leftover TODO, metadata you can strip) and show
each fix. Flag for the user what is a judgment about their relationships or business: may this client
be named, is this tone right for this person, should this file go at all. What the user already decided
explicitly (their words in this conversation, a recorded requirement or decision: a wording, a
punctuation mark, a format, a recipient) is kept as they decided and not flagged again; mention it as
"kept as you asked" only where it matters, and flag it only when it creates a leak or a risk they could
not have known. That never replaces the go on the final payload. For git, fix unpushed
history by new commits or by rewriting only unpushed commits; never force-push shared history without
the user. After any fix, gather the evidence again.

## 6. Humanize

When the payload has prose written for people (e-mail, message, post, PR or issue text, document),
run `humanizing-outbound-writing` on the leak-checked text now, put its final text into the payload
itself, and read the changed sentences once more for leaks. Not applicable: code-only pushes, binary
files, text the user wrote and asked to send unchanged, quoted earlier messages, legal wording.

## 7. Go/no-go

Show the user the summary:

```
Outbound review: [what] -> [destination]
Audience: [who, and the profile used]
Verdict: GO | GO AFTER YOUR DECISIONS | NO-GO
Checked: [commits, files, attachments counted]
Fixed: [list or none]
Audience fit: [what was adapted, or why it already fits]
Humanized: [done: main changes | not applicable: reason]
Needs your decision: [numbered, or none]
Not checked: [what you could not inspect]
```

The go is the user's own reply after they have seen this summary and the final payload, whatever
the verdict. Their request to send it, made before they saw the review, is never the go: show the
final payload with the summary, answer what needs their decision, and wait for their reply. If
anything changes after it, show the change and ask again. NO-GO stops here. A push of a
configuration repository waits for the go on the `pushing-configuration` summary.

**In a subagent** (an Executor in the Concierge pipeline) you cannot get the go: a request quoted in
your brief is not one. Stop after step 6, write the exact payload and this summary to the paths the
brief names, and return both. The Concierge shows the review to the user, records their go against
the hashes of the payload and the review, and sends you back for step 8 with the approval attached (`task-ledger`, gates.md).

## 8. Send, confirm

Send exactly the payload that was reviewed and approved: the same recipients, text, attachments and
commits. If anything changes after the go (a new commit, an edited attachment, another recipient),
review the change and ask again. In the Concierge pipeline, the ledger's `verify-go --send` must print
GO VERIFIED before you send. Afterwards confirm what happened (push output, message id, share link
and its permission) and tell the user.

## Gotchas

- **History, not just the diff.** A first push sends every commit the remote lacks, including ones
  where a secret was added and later removed. Author e-mails go with every commit.
- **Office files and PDFs keep more than you see**: tracked changes, comments, hidden text, author
  fields. Images keep EXIF and whatever was on screen.
- **Replies carry the thread.** A reply or forward includes earlier messages that may be internal.
- **Links open more than intended**: a private repository, an internal dashboard, a whole folder.
- **Running a script that publishes is outbound.** Read what a deploy, release or sync script sends
  before running it, and review that payload.
- **Less obvious routes are outbound too**: a web fetch whose URL or body carries our content, a
  browser form or upload, a message to a remote agent, a notification to a device. Review them the
  same way.
