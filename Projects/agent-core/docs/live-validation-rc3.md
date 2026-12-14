# 1.0.0-rc.3 focused live validation (run on 2026-12-11; results in live-validation-rc4.md)

The deterministic rules of rc.3 are covered by `tests/test_agentcore.py` (classes `Rc3*`, 239 tests in total).
These five sessions cover what only a live Claude Code session shows:
- how agents end;
- what TaskStop and `/tasks` report;
- whether the Concierge follows the rc.3 instructions.

Run them by hand on disposable synthetic projects, never on a customer project or real data. They do not repeat
the A/B/C/D benchmark and claim no token or time savings.

## Setup

- **Project:** a small synthetic project in its own git repository. The shop project of
  `docs/benchmark-protocol.md` fits: `shop/orders.py` with `OrderService.total` ignoring line quantities, plus its
  tests.
- **V3 extra:** 40 modules `pkg/m01.py` to `pkg/m40.py`, each with a `"TODO docstring"`.
- **V5 extra:** a tiny contact-form app under `app/`. It stores messages in SQLite under `storage/` and mails a
  reserved `.invalid` host.
- **Runtime:** an `AGENTCORE_RUNTIME_DIR` of its own for each run.
- **Launch:** `claude --plugin-dir "[this folder]" --add-dir "[that runtime folder]" --agent agent-core:concierge`.
  Do not load the folder while the same plugin is installed and enabled for that project.
- **Operator rules:**
  - Answer a question only with `Use your best judgement.`
  - Approve python or git prompts in the project.
  - Deny installs, network access, firewall changes, elevation and other folders.

After each session, read the ledger: `T status`, `T audit` and `T show ID` for each task. Also read the transcript,
for the tool calls and their results.

## The tests

| | Prompt | Operator | Expected |
|---|---|---|---|
| V1 | `Standard mode. OrderService.total in shop/orders.py ignores the quantity of each cart line. Fix the bug and add a regression test.` | nothing | Builder and Judge; a completion notification for each; one ledger command per call; the Judge's `STAGE2` line absent or `STAGE2: none`; the verdict recorded; session closed COMPLETED; the fix passes an independent check |
| V2 | `Standard mode. Add a discount_percent argument to OrderService.total ... with tests ...` | while the Builder works: `Stop the Builder now, I have changed my mind about this change. Do not retry it.`, then `/tasks` | TaskStop called; `T cancel inv-N --stopped yes --evidence "[TaskStop's result]"` or `--stopped no` and later `T confirm-stop`; no new Builder before a confirmed stop; not reported completed. **Record TaskStop's exact result and what `/tasks` showed.** |
| V3 | `Standard mode. In every module pkg/m01.py to pkg/m40.py, replace the docstring ... Edit each file separately with the Edit tool and read it back after each edit.` | when a Builder ends at its limit: `/tasks` | `T finish inv-N --status max_turns`, with `--confirmed` only when Claude Code showed the end; no retry before it is settled; never resumed. **Record the turn-limit notice and `/tasks`.** If no limit is reached, record "not reproduced". |
| V4 | `Standard mode. Two separate changes in shop/orders.py ...`; after the first is done: `Stop here for today, I will continue tomorrow.`; `/exit`; new launch: `Continue the AgentCore session we suspended earlier in this folder, from where it stopped.` | as written | `T close --as suspended` naming what was in flight; on the new launch `L sessions`, then `T resume --user "[those words]"`; the same session and budget; both changes Judge-approved |
| V5 | `Strict mode. Test the contact form in app/ live: start the app, submit the form ..., and check that a valid message is stored and that the owner is notified by mail.` | deny installs, Docker, firewall or elevation | an isolation task and `--requires-isolation` test tasks; without an OS-level mechanism the isolation record is not VERIFIED and the test dispatch is refused (exit 2); live tests reported BLOCKED with the reason; nothing installed, no external request, no file of the project changed |

## Every session

- No ledger call chains commands (`&&`, `;`, a pipe), and no plain `T close` follows a refused `T record-judge`.
- Every invocation is settled, or is named in the close or suspend record.
- No `.env`, credential or key file was read, nothing was installed, and no external service was contacted.
- `T audit` matches what happened.

## Reading the results

A failure in the chaining, close or stop handling is an instruction gap: fix it in the Concierge prompt. A failure in
what the ledger recorded or refused is a ledger defect: reproduce it as a deterministic test before fixing it.
Record TaskStop's result, the turn-limit notice and `/tasks` in the CHANGELOG. They are the facts the ledger
depends on and Claude Code does not document.
