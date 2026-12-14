# Verification: profiles, the Builder's loop and its record

How much a Builder verifies its own work before the Judge sees it. The Concierge reads the profiles
before planning a changing task; the Builder reads the loop and the record for a profile other than
`none`. `T` is the ledger command (task-ledger, "Commands"). Moved here from quality.md in 1.0.0-rc.4,
unchanged, so each role reads only what it uses.

## Verification profiles (adaptive TDD)

Choose per task with `add-task --verify`; default `targeted` with a check, otherwise `none`. Choose the
lightest profile that gives real evidence: TDD is for behaviour that can be wrong in a way a test shows,
never a ritual.

| Profile | When | Builder does |
|---|---|---|
| `none` | read-only questions, typos, documentation, simple styling, disposable helpers, trivial non-functional changes | no test work |
| `targeted` | small changes with an existing focused check | runs that check after the change |
| `tdd` | new behaviour, business logic, API endpoints, authentication and authorization, payments, data transformations, calculations, state transitions, important bug fixes | requirements-first tests (below) |
| `strict` | critical behaviour needing stronger evidence | `tdd` plus the broader suite the check names |

`tdd` and `strict` need `--verify-reason` (the user's words, or the project rule that has tests run
here) and a registered `--check` (the targeted test command the Concierge re-runs for the Judge), and a
mode above fast. Running the project's tests needs that authority: never choose them where the
project's instructions forbid running tests, where tests need dependencies that are not installed, or
where nothing authorizes them; that is `targeted` with what exists, or `none` with NOT RUN reported.
Disposable helpers, documentation and trivial non-functional changes never need TDD; a disposable
script still follows every safety rule, and one that can touch an external system is a risky task.

## The Builder's verification loop and record

Inside its one invocation the Builder runs a bounded cycle: implement, verify, find the concrete
failure, correct, verify again. Corrective cycles per attempt: fast 0, standard 2, strict 3
(`max_verify_cycles`, at most 3; `T brief ID` prints it). They never add an attempt or invocation and
end earlier on a repeated failure, no measurable progress, a refused operation, missing information,
work beyond the task's scope, or a needed approval. The Judge is not used to find routine failures
the Builder's own checks can find.

The limit is the Builder's instruction, not a live interruption: nothing stops a running Builder when
it reaches it, and the only live stop is its `maxTurns`. The ledger checks it afterwards, from the
record, when `T evidence` reads it: a record with more `CYCLE:` lines than the budget is shown as
OVER BUDGET to the Judge and in `T summary`. A Builder that leaves its cycles out of the record is not
caught by this check; the Judge sees its runs and the registered checks either way.

For `tdd` and `strict`, requirements first:

1. Read the user's statements (`T brief ID`) and the criteria.
2. Define the test cases and what each verifies, before implementing. A behaviour test checks the
   missing or incorrect behaviour the task is about; a regression test (marked `regression`) checks
   that existing behaviour or compatibility still holds.
3. Run them against the existing code. A meaningful RED is a behaviour test that fails because the
   behaviour is missing or wrong, with the failure recorded (the assertion, the wrong value). An
   environment, import or dependency error is not RED. Not every test has to fail: a regression test
   is expected to pass, and a behaviour test that already passes means existing behaviour, a weak
   test or a wrong assumption: investigate and say which; never force a failure.
4. Implement, run the tests again, correct within the budget, refactor only where useful and in scope.
5. Never change a test to make a wrong implementation pass; a justified test change is recorded.

Every profile other than `none` writes `[session]/artifacts/[ID]/verification-[attempt].md`:

```
PROFILE: tdd
TEST: V1 | C1 | tests/test_cart.py::test_discount_over_100 | 10% off totals over 100, none at 100
TEST: V2 | C2 | tests/test_cart.py::test_totals_unchanged | totals without a discount stay as they are | regression
RUN: V1 | before | fail | exit=1 | AssertionError: 0 != 10
RUN: V2 | before | pass | exit=0 | 1 passed
RUN: V1 | after | pass | exit=0 | 1 passed
RUN: V2 | after | pass | exit=0 | 1 passed
CYCLE: 1 | V1 failed at exactly 100 | changed >= to >
TEST-CHANGE: V1 | the fixture's currency was wrong; the assertion is unchanged
LIMITATION: the payment sandbox was not reachable; C3 is NOT VERIFIED
STATUS: READY
```

`STATUS:` is `READY` (applicable checks pass), `INCOMPLETE` (budget used, work remains) or `BLOCKED`
(missing information, refusal, approval). Results are `pass`, `fail`, `error` or `not-run`; never
write a run that did not happen. `T evidence ID` checks the record's order and completeness and lists
it in the package as Builder-produced evidence, apart from the registered checks the Concierge ran
independently. The test-first sequence is `complete` when at least one behaviour test failed before
the change with its failure recorded, and every test passes after it; a test that passed or errored
before is a note, not a gap. It is reported as done only when the ledger shows it `complete`
(`T summary`, "verification").
