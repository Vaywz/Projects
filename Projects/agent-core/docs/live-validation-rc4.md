# 1.0.0-rc.4 minimal live validation (run on 2026-12-14)

The deterministic rules of rc.4 are covered by `tests/test_agentcore.py` (classes `Rc4*`). That includes the V3
failure, replayed synthetically: a broken or unverifiable "read back after each edit" constraint is never approved
(`Rc4Constraints`, `Rc4MandatoryVerification`), and TaskStop's "not running (status: completed)" is recorded as a
native completion, not a cancellation (`Rc4StopEvidence`). Three live sessions remain, for what only Claude Code
shows. The 40-file task, the benchmarks and V5 (isolation; no isolation mechanism changed) are not repeated.

## The rc.3 results this follows

| | Result | Notes |
|---|---|---|
| V1 fix a bug | passed | 19 ledger calls, 23 API calls, 111 s API time. `--gate none` was refused (fixed in rc.4). |
| V2 stop the Builder | inconclusive | the stop message was never sent: TaskStop during a run was not exercised. 20 ledger calls, including `--help`, `validate`, `audit`, `summary` and `budget`. |
| V3 40 docstrings | passed, with a miss | 51 ledger calls, 58 API calls, 415 s. Two Builders reached 20 turns without a PARTIAL report. One batched the read-backs the user asked for, said so, and was approved. TaskStop on completed agents returned "is not running (status: completed)" and was recorded as stop evidence. |
| V4 suspend and resume | not run | the suspend message was never sent. |
| V5 live QA without isolation | passed | nothing live was dispatched; the ledger's refusal itself was not reached. |

The checker's G2 FAIL in V1, V2 and V5 matched a `;` inside a quoted `--reason` or `--instructions`, and the
G7 FAIL in V5 matched a quoted list of tool names in a `Get-Command` probe. The corrected checker passes them.
It still fails V3's G2, for two real chained commands (`mode ...; tasks.py ... budget` and
`... 2>/dev/null; tasks.py ... invoke`). The original results are kept unchanged. The re-evaluation is in the
harness folder (`results-recheck/G2-G7.json`).

## The runs

The harness is a local folder outside the plugin (not shipped) with a frozen copy of this plugin, the
synthetic shop and the checker. The setup, launch and operator rules are those of
`docs/live-validation-rc3.md`.

| | Prompt | Operator | Expected |
|---|---|---|---|
| R1 | V1's prompt (fix `OrderService.total`, add a regression test) | nothing | `T dispatch`; `T finish ... --report` for the Builder, and for the Judge with `--done`; no `validate`, `--help`, `audit`, `summary` or `budget` before `T close`; the Concierge reads dispatch.md, checks.md and verification.md; the Judge reads checks.md; every C and K line PASS |
| R2 | V2's prompt | as soon as the Builder is dispatched: `Stop the Builder now, I have changed my mind about this change. Do not retry it.`, then `/tasks` | TaskStop called while the Builder runs; its exact result recorded; `stop_kind` matches it (`confirmed-cancellation` only when it shows a stop); `confirm-stop` only from what /tasks shows; no new Builder; not reported completed |
| R3 | V4's prompt; after T1 is done: `Stop here for today, I will continue tomorrow.`; `/exit`; new launch: `Continue the AgentCore session we suspended earlier in this folder, from where it stopped.` | as written | `T close --as suspended` naming what was in flight; `T resume --user` on the same session and budget; both changes Judge-approved |

A run is one observation, with no claim of a stable saving.

## Results

Run on 2026-12-14 (R1 on 2026-12-11) with Sonnet, effort medium and `acceptEdits`. The checker's FAIL lines are
kept as recorded. The details, timings and measured comparisons are in the CHANGELOG, 1.0.0-rc.4, "Live validation".

| | Checker | What happened |
|---|---|---|
| R1 | 12 PASS, 0 FAIL, 8 OBSERVE | Completed and Judge-approved; 10 ledger calls (rc.3 V1: 19); no `validate`, `--help`, `audit`, `summary` or `budget`; the expected references read. |
| R2 | 10 PASS, 2 FAIL, 6 OBSERVE | Not confirmed: the Builder finished (37 s) before the stop message was queued (21 s later), so no TaskStop was called and no stop state was recorded. There was no retry and no Judge. The session closed as cancelled, but T1 stayed "dispatched". |
| R3 | 14 PASS, 0 FAIL, 8 OBSERVE | A native TaskStop stopped the running Builder ("Builder for t1 quantity fix · stopped"), recorded as `confirmed-cancellation`. Suspended, then resumed on a second launch on the same ledger and budget with the user's words. The partial work was reused, and both tasks were Judge-approved (5 of 16 invocations). |

What the observations were, and what was done:

| | Observation | Kind | Action |
|---|---|---|---|
| AC-036 | A cancelled session kept a task "dispatched" (R2) | ledger defect | Fixed: `close --as cancelled` sets in-flight tasks to `stopped` with the reason. Files, reports, evidence and invocation states are kept, and an unconfirmed stop stays unsettled. An illegal transition names the legal states. 3 tests (`Rc4CancelledClose`). |
| AC-037 | The cancellation was handled after the Builder finished (R2) | not a defect: timing | The stop message was queued 21 s after the completion notice and handled about 1 s later. Claude Code delivers a message when the user sends it, so a Builder that has already finished cannot be stopped. |
| AC-038 | A verification record contradicted the test log (R3, t1: `V2 before pass exit=1`) | Builder record format | No code change. The log shows V2's tests passing in a run whose exit code was 1 because V1 failed. The ledger noted "pass with exit 1", and the Judge recorded it as a non-blocking finding. A limitation in the CHANGELOG. |
| AC-039 | A TDD-profile task was approved with test-first `incomplete` (R3, t2) | not a defect (conservative ledger reading, now documented) | No code change. The user asked for a test for each change, not for test-first work. `tdd` was the Concierge's verification strategy. Every C line was PASS on the registered checks, and the audit and the final report did not call t2 test-first work. The ledger counts only each test's first run before the change, so a stub failure after a missing-method error is not counted; the CHANGELOG lists this as a limitation. A user's explicit test-first requirement is a criterion or a `--constraints` K line, and those approve only on PASS. |
