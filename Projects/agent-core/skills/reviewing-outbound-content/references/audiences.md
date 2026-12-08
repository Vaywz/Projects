# Audience profiles

Pick the closest profile in step 1, then adjust to the actual person. The wider and more permanent
the audience, the stricter the leak check; the further from the team, the more the text must stand
on its own.

## Customer (a client, their staff, a prospect)

- **May receive:** what was done for them, what it changes for them, what they need to decide or do,
  dates and costs agreed with them, their own data.
- **Must not receive:** other customers' names or work, internal prices and margins, internal ticket
  numbers and tool names, who made a mistake, internal disagreement, unreleased plans, raw logs and
  stack traces, credentials, engineering shorthand.
- **Form:** greeting by name; the point first; plain language, a technical term explained once;
  outcome before detail; one clear next step with who does it and when; their language; formatting
  that renders in their mail client (no Markdown in e-mail). Distinguish warranty, support and
  billable change when the message touches cost.
- **Check:** would this read well if forwarded to their manager?

## Engineers (inside HITEXIS, or at a partner or customer)

- **May receive:** precise technical detail, logs with secrets and personal data removed, repository
  links they can open, reproduction steps.
- **Must not receive (partner or customer engineers):** our internal repositories, hostnames,
  credentials, other customers' details, commercial terms.
- **Form:** context, what happened, evidence, what you tried, what you ask; code and commands in code
  blocks; exact versions; no marketing tone.
- **Check:** could they act on it without a follow-up question?

## The team (HITEXIS colleagues)

- **May receive:** internal context, work in progress, honest assessments.
- **Must not receive:** credentials (use the shared secret store), personal data beyond need.
- **Form:** short, the ask first, links instead of pasted reports.

## Public (public repository, published page, post)

- Anything here is permanent, indexed and copied. Nothing internal, nothing personal, nothing about a
  customer without their agreement. Licences of included code checked. Commit history and author
  e-mails are part of the payload.
- **Form:** clear to a newcomer with no shared context.

## Unknown

If you cannot tell who will read it, ask the user before the go/no-go. A link "anyone can open" is
public.
