# Functional QA, visual QA, evidence and readiness

Stages 9 to 11 of [product-delivery](../workflows/product-delivery.md); the `qa` and `visual-qa`
playbooks keep their steps. Purpose: real results per use case, with evidence that still describes the
current build.

## Results
Each result is one of `passed`, `failed`, `blocked`, `not-run`, `not-applicable`, from a check that
actually ran. Never record `passed` because the code looks right: no evidence, no result (`not-run`).

## Functional QA
- Check the use case's expected results and its failure cases, from the use-case file, not from the
  implementation.
- Prefer targeted, deterministic project tests (named after the use case) over an AI-driven browser
  session. Run tests only within the task's authority (the ledger's verification profile, the user's
  words, the project's rules), and only with tools the project already has: never install a browser,
  test runner or dependency.
- Use the project's Playwright or browser tools only when they exist and the user or the approved task
  allows them.

## Visual QA and the compatibility matrix
- Agree the smallest matrix that covers the approved requirements: `D matrix DID --cell
  chromium/1440x900/real-browser --cell chromium/390x844/simulated`. Cells are
  browser/viewport/device kind[/role]; more than 8 needs the user's words (`--user`), 24 at most. Never
  every combination.
- Check layout, responsive behaviour, typography, spacing, colours, component consistency, alignment,
  overflow, clipping, visible interaction states, design-system compliance and accessibility, against
  the approved UI and brand rules (visual-qa playbook: measurable differences only).
- `simulated` (a resized desktop browser or device emulation) is not a `real-device` check; say which
  one ran. One review per evidence state; never a loop of re-captures.

## Evidence
Captured files go to the session's `artifacts/[task]/` folder or the delivery's work folder, never into
the project and never committed by AgentCore. Register each one:

```
D evidence add DID --file [path] --kind screenshot --status passed --source playwright --qa visual \
  --use-case UC-1 --browser chromium --viewport 390x844 --device simulated --cell chromium/390x844/simulated \
  --env "Chromium 131, Windows 11, local dev server" --captured-at "[time, only when known]" --redaction not-needed
```

| Field | Rule |
|---|---|
| kind | screenshot, comparison (before and after), recording, test-output, build-output, design-export, log, or illustrative (a mockup: proves nothing, status not-applicable) |
| use case / requirement | required for passed and failed |
| environment, browser, viewport, device | what actually ran; a real device names its device and system |
| captured-at | only when known; never guessed |
| sha256 | computed by the script; the file must exist |
| verification | `unverified` until the Judge or the user checked it (`D evidence verify DID E3 --by "T4 APPROVED by the Judge"`) |
| limitations, redaction | what it does not show; sensitive data redacted or excluded before capture |

The script marks evidence `changed` or `missing` when its file changed, `outdated` when the project
changed after the capture (screenshots, recordings, test and build output), `superseded` when its use
case changed. Only `current` evidence counts. A recording tool that is not available is a limitation:
use the evidence types that are. Never fabricate a screenshot or recording, and never present a mockup
as a capture. Customer screenshots and recordings leave the machine only through
`reviewing-outbound-content` and the user's go.

Record the QA stages when their evidence is in: `D record DID functional-qa`, `D record DID visual-qa`.

## Delivery readiness
`D readiness DID` prints the report: approved requirements and scope, stages, use-case results
(functional and visual), evidence with hashes and states, known defects, untested scenarios, blocking
issues, optional recommendations, and the freeze state. It keeps development completion, customer
acceptance (not recorded by AgentCore) and production release (not assessed) apart; passing tests never
make a product production-ready. `D record DID evidence` keeps the report as the evidence stage.

When the delivery needs an independent assessment, a ledger task with `--delivery DID:evidence` gives
the Judge the same facts in its review package; no other reviewer is added.

## Stop conditions
- No authorised way to run a check: `not-run` with the reason; continue.
- The same capture or test fails twice with no change: stop and report.
