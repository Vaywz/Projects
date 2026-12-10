---
name: humanizing-outbound-writing
description: In a project using the agent-core plugin, the skill for every "make this sound less like AI", "humanize/humanise this", "sound more human", "less robotic", "remove the AI tells" request, and the last edit on finished text other people will read under someone's name - an e-mail or reply to a customer or colleague, a chat message, a PR description, issue or review comment, release notes, a README, a proposal or report. Removes the patterns readers recognise as machine writing, fits the text to its channel, its reader and the sender's own voice, and never changes locked content (facts, numbers, names, dates, links, code, quotes, commitments). Runs inside reviewing-outbound-content, after the leak check and before the go/no-go. Not for notes to self, skills, CLAUDE.md or code.
argument-hint: "[the text or file] [channel and reader, e.g. 'e-mail to a customer']"
---

# Humanizing outbound writing

Skills named here are this plugin's: with the Skill tool, use `agent-core:[name]`.

Text sent under a person's name should read as if they wrote it for that reader. This skill removes
the habits readers now spot as machine writing and fits the text to the channel, keeping every fact.
The aim is clear writing that respects the reader, not getting past an AI detector.

## Where this sits

1. Draft complete. 2. `reviewing-outbound-content` checked it for leaks. 3. **This skill.**
4. Back in the review: the changed text is re-checked, then go/no-go and send.

Asked to send something not yet reviewed? Start with `reviewing-outbound-content`; it calls this
skill. Never send anything from here.

```
Humanizing: [what] -> [channel], reader [who], sender [who]
- [ ] 1. Channel, reader, sender named; voice sample found or noted missing
- [ ] 2. Locked content listed
- [ ] 3. Read as the reader; tells and fit problems found
- [ ] 4. Rewritten in the sender's voice and the channel's form
- [ ] 5. Compared: locked content unchanged, nothing added, the ask intact
- [ ] 6. Final text and change list returned
```

## 1. Channel, reader, sender

Name the channel, the reader and the sender; each changes length, register and format
([channels.md](references/channels.md)). The sender's voice comes from their own writing: look in the
user's `local_env.md` for voice notes and samples (it is per person and never shared; it sits in
this project's folder of the AgentCore runtime directory, the `local_env` path that
`python3 -I -B "${CLAUDE_PLUGIN_ROOT}/lib/agentcore_runtime.py" where` prints), then in this
conversation and earlier messages they wrote to the same reader. Text an AI wrote for them is not a
sample. Without a sample, keep the draft's voice, change less, and say "no voice sample". If the user
gives you a sample worth keeping, offer to add a short voice note to their `local_env.md`; never to
`.claude/`.

Keep the language of the draft and that language's conventions (in Russian, for example, the dash is
grammar, not a tell, and formal or informal address must match the relationship).

## 2. Lock the content

List what must not change: facts, numbers, dates, names, prices, links, code, commands, file names,
quotes, commitments and the ask, and every wording, punctuation mark or format the user explicitly asked
for or already approved (a phrase, a colon, a heading): it stays as they decided, is not listed under
"Needs you" and is not asked about again. Work only on the prose around them. Never add a claim, an example,
an experience or an inference the draft does not contain ("it saves you an hour"), and never a greeting, sign-off or name the
draft does not have: who signs comes from the draft or the sender's voice notes. If a specific would
help, put it under "Needs you" as a suggestion.

## 3. Read it as the reader

Read the whole text once as the recipient, then look for the patterns in
[tells.md](references/tells.md): inflated words, formula sentences, chat leftovers, padding, uniform
shape, vague praise. One tell proves nothing; people write "robust" too. Judge the whole: does it sound
like this sender talking to this reader?

## 4. Rewrite

Start with the point or the ask. Plain, specific words; "is" and "has". Vary sentence length with the
content. Format for the channel: prose for messages, lists only for real steps, headings only in
documents. Keep real courtesy and real uncertainty; remove the reflexive kind. Keep the sender's own
habits. Change as little as needed; if it already reads well, say so and leave it. If the user wrote
the draft themselves, propose changes and explain them instead of rewriting their voice.

## 5. Compare

Put the original and the rewrite side by side: every locked item unchanged, nothing added, the ask
still there, the tone not shifted (a firm no is still firm, a request has not become curt), the
length right for the channel.

## 6. Return

```
Final text:
[ready to paste or send]

Changed: [3-6 short lines: what and why]
Left as is: [anything deliberately kept]
Needs you: [a fact, missing detail or tone choice only the sender can settle]
Voice sample: [what you used, or "none"]
```

When the final text lives in a file (an e-mail body, a PR body file), write it into that file so the
reviewed and the sent payload are the same.

## Gotchas

- **Humanize before the go/no-go.** The go covers the reviewed payload; an edit after it needs the
  review and the go again.
- **Do not touch** quoted earlier messages, code and logs, legal wording, someone else's quote, or a
  commit message already pushed.
- **Over-correcting is a tell too.** Stripping every dash and list, or adding slang and typos to sound
  casual, reads oddly. Fix what a reader would notice.
- **Plain non-native English is not a defect.** Fix what could confuse; keep simple sentences simple.
- **Markdown does not render in most e-mail clients and chat apps**; use plain text there.
