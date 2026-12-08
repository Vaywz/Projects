#!/usr/bin/env python3
"""Deterministic tests for AgentCore: the ledger's budgets, anti-loop rules, states, bindings, gates and isolation,
the learning candidates, the agent definitions and the manifests. Standard library only; no agent, model or
network is used. Every test works in a temporary project and a temporary AGENTCORE_RUNTIME_DIR.

    python3 -B tests/test_agentcore.py            (from the plugin folder; add -v for each test's name)
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

PLUGIN = Path(__file__).resolve().parents[1]
TASKS = PLUGIN / "skills" / "task-ledger" / "scripts" / "tasks.py"
RUNTIME = PLUGIN / "lib" / "agentcore_runtime.py"
WORKFLOWS = PLUGIN / "skills" / "specialized-workflows" / "scripts" / "workflows.py"
CORE_SKILLS = {"deciding-on-hooks", "humanizing-outbound-writing", "managing-skills", "operating-rules",
               "pushing-configuration", "reviewing-outbound-content", "task-ledger", "vetting-inbound-skills"}
PENPOT_BUILDER_TOOLS = {"mcp__penpot__high_level_overview", "mcp__penpot__penpot_api_info",
                        "mcp__penpot__export_shape", "mcp__penpot__execute_code"}
GOAL = "Fix the greeting in hello.txt so that it says hello world"


class Env:
    """A temporary project folder (no git) and runtime directory, and the ledger commands run against them."""

    def __init__(self):
        self.root = Path(tempfile.mkdtemp(prefix="agentcore-test-"))
        self.runtime = self.root / "runtime"
        self.project = self.root / "project"
        self.project.mkdir()
        self.ledger = None

    def close(self):
        shutil.rmtree(self.root, ignore_errors=True)

    def run(self, script, *args, stdin=None, cwd=None):
        env = dict(os.environ, AGENTCORE_RUNTIME_DIR=str(self.runtime), PYTHONIOENCODING="utf-8")
        r = subprocess.run([sys.executable, "-I", "-B", str(script)] + [str(a) for a in args],
                           input=(stdin or "").encode("utf-8"), cwd=str(cwd or self.project), capture_output=True,
                           env=env, timeout=120)
        return r.returncode, r.stdout.decode("utf-8", "replace"), r.stderr.decode("utf-8", "replace")

    def L(self, *args, **kw):
        return self.run(TASKS, *args, **kw)

    def T(self, *args, **kw):
        return self.run(TASKS, "--ledger", self.ledger, *args, **kw)

    def ok(self, *args, **kw):
        code, out, err = self.T(*args, **kw)
        if code != 0:
            raise AssertionError("T %s failed (%d): %s %s" % (" ".join(map(str, args)), code, out, err))
        return out

    def start(self, mode="standard", goal=GOAL):
        code, out, err = self.L("new", "--goal", goal)
        assert code == 0, err
        self.ledger = out.strip().splitlines()[-1]
        self.ok("mode", mode, "--reason", "test")
        return self

    def task(self, tid="T1", accept=("hello.txt says hello world", "nothing else changed"), *extra):
        args = ["add-task", tid, "--title", "Task " + tid, "--instructions", "Edit hello.txt"]
        for a in accept:
            args += ["--accept", a]
        self.ok(*(args + list(extra)))

    def show(self, tid="T1"):
        return json.loads(self.ok("show", tid))

    def write(self, name, text):
        (self.project / name).write_text(text, encoding="utf-8")

    def invoke(self, tid, role):
        out = self.ok("invoke", tid, "--role", role)
        return re.search(r"INVOCATION (inv-\d+)", out).group(1)

    def evidence(self, tid="T1"):
        out = self.ok("evidence", tid)
        return re.search(r"evidence sha256 ([0-9a-f]{64})", out).group(1)

    def judge(self, tid, results, verdict, blocking=(), optional=(), attempt=None, crit=None, ev=None,
              invoke=True):
        """Invoke and finish a Judge, then record its report; returns (code, out, err) of record-judge."""
        t = self.show(tid)
        ev = ev or t["evidence_records"][-1]["sha256"]
        if invoke:
            inv = self.invoke(tid, "judge")
            self.ok("finish", inv, "--status", "completed", "--tokens", "1000", "--tool-uses", "5")
        lines = ["C%d: %s - checked" % (i + 1, r) for i, r in enumerate(results)]
        lines += ["BLOCKING: " + b for b in blocking] + ["OPTIONAL: " + o for o in optional]
        lines += ["BINDING: task=%s attempt=%d criteria=%s evidence=%s"
                  % (tid, attempt or t["attempts"], (crit or t["criteria_sha256"])[:12], ev[:12]),
                  "VERDICT: %s" % verdict]
        return self.T("record-judge", tid, stdin="\n".join(lines) + "\n")

    def attempt(self, tid="T1", content=None, verdict="APPROVED", results=None, blocking=(), fail_result=None,
                hypothesis=None):
        """One plain attempt: dispatch, Executor, evidence, Judge; on REJECTED the task is set failed."""
        if hypothesis:
            self.ok("set", tid, "pending", "--hypothesis", hypothesis, "--expect", "criterion passes")
        self.ok("set", tid, "dispatched")
        inv = self.invoke(tid, "executor")
        if content is not None:
            self.write("hello.txt", content)
        self.ok("finish", inv, "--status", "completed")
        self.evidence(tid)
        n = len(self.show(tid)["acceptance"])
        results = results or (["PASS"] * n if verdict == "APPROVED" else ["FAIL"] + ["PASS"] * (n - 1))
        code, out, err = self.judge(tid, results, verdict, blocking)
        assert code == 0, (out, err)
        if verdict == "REJECTED":
            self.ok("set", tid, "failed", "--result", fail_result or "criterion failed")


class LedgerTestCase(unittest.TestCase):
    def setUp(self):
        self.env = Env()

    def tearDown(self):
        self.env.close()


class Budgets(LedgerTestCase):
    def test_mode_required_before_tasks(self):
        e = self.env
        code, out, _ = e.L("new", "--goal", GOAL)
        e.ledger = out.strip()
        code, _, err = e.T("add-task", "T1", "--title", "x", "--instructions", "y", "--accept", "z")
        self.assertEqual(code, 2)
        self.assertIn("no execution mode", err)

    def test_task_cap_stops_splitting(self):
        e = self.env.start("fast")
        e.task("T1")
        code, _, err = e.T("add-task", "T2", "--title", "x", "--instructions", "y", "--accept", "z")
        self.assertEqual(code, 2)
        self.assertIn("BUDGET", err)

    def test_invocation_cap_counts_every_role(self):
        e = self.env.start("fast")
        e.task("T1")
        e.ok("set", "T1", "dispatched")
        inv = e.invoke("T1", "executor")
        e.write("hello.txt", "hello world")
        e.ok("finish", inv, "--status", "completed")
        e.evidence("T1")
        code, out, err = e.judge("T1", ["FAIL", "PASS"], "REJECTED")
        self.assertEqual(code, 0, err)
        # fast: 3 invocations; observer 0 allowed
        code, _, err = e.T("invoke", "T1", "--role", "observer")
        self.assertEqual(code, 2)
        b = json.loads(e.ok("budget"))
        self.assertEqual(b["hard_limits_enforced_by_the_ledger"]["invocations"]["used"], 2)
        self.assertEqual(b["observed_metrics"]["tokens_reported"], 1000)

    def test_invocation_total_cap(self):
        e = self.env.start("standard")
        e.ok("mode", "standard", "--reason", "x", "--limit", "max_invocations=2")
        e.task("T1")
        e.ok("set", "T1", "dispatched")
        e.invoke("T1", "executor")
        e.invoke("T1", "planner")
        code, _, err = e.T("invoke", "T1", "--role", "observer")
        self.assertEqual(code, 2)
        self.assertIn("BUDGET", err)

    def test_concurrency_cap(self):
        e = self.env.start("strict")
        for tid in ("T1", "T2", "T3"):
            e.task(tid)
            e.ok("set", tid, "dispatched")
        e.invoke("T1", "executor")
        e.invoke("T2", "executor")
        code, _, err = e.T("invoke", "T3", "--role", "executor")
        self.assertEqual(code, 2)
        self.assertIn("at most 2 at a time", err)

    def test_retry_cap_by_mode(self):
        e = self.env.start("standard")
        e.task("T1")
        e.attempt("T1", "hello", verdict="REJECTED", results=["FAIL", "PASS"], fail_result="wrong text a")
        e.attempt("T1", "hello wor", verdict="REJECTED", results=["PASS", "FAIL"], fail_result="other problem b",
                  hypothesis="edit the right line")
        code, _, err = e.T("set", "T1", "pending", "--hypothesis", "third idea", "--expect", "passes")
        self.assertEqual(code, 2)
        self.assertIn("used all 2 attempts", err)

    def test_limits_fixed_and_mode_only_stricter_after_dispatch(self):
        e = self.env.start("standard")
        e.task("T1")
        e.ok("set", "T1", "dispatched")
        code, _, err = e.T("mode", "fast", "--reason", "cheaper")
        self.assertEqual(code, 2)
        code, _, err = e.T("mode", "strict", "--reason", "x", "--limit", "max_invocations=99")
        self.assertEqual(code, 2)
        e.ok("mode", "strict", "--reason", "touches authentication")
        self.assertEqual(json.loads(e.ok("budget"))["mode"], "strict")

    def test_runtime_config_sets_defaults(self):
        e = self.env
        e.runtime.mkdir(parents=True)
        (e.runtime / "config.json").write_text(json.dumps({"budgets": {"standard": {"max_tasks": 4,
                                                                                    "max_attempts": 9}}}))
        e.start("standard")
        lim = json.loads((Path(e.ledger).parent / "budget.json").read_text())["limits"]
        self.assertEqual(lim["max_tasks"], 4)
        self.assertEqual(lim["max_attempts"], 3)  # clamped to the ceiling

    def test_risky_needs_observer_mode(self):
        e = self.env.start("fast")
        code, _, err = e.T("add-task", "T1", "--title", "x", "--instructions", "y", "--accept", "z", "--risky")
        self.assertEqual(code, 2)


class AntiLoop(LedgerTestCase):
    def test_retry_needs_hypothesis_and_expectation(self):
        e = self.env.start("strict")
        e.task("T1")
        e.attempt("T1", "hello", verdict="REJECTED")
        code, _, err = e.T("set", "T1", "pending")
        self.assertEqual(code, 1)
        self.assertIn("--hypothesis", err)

    def test_same_error_twice_stops(self):
        e = self.env.start("strict")
        e.task("T1")
        e.attempt("T1", "a", verdict="REJECTED", results=["FAIL", "PASS"], fail_result="Exit 1 at line 12")
        e.attempt("T1", "b", verdict="REJECTED", results=["PASS", "FAIL"], fail_result="exit 1 at line 40",
                  hypothesis="h1")
        code, _, err = e.T("set", "T1", "pending", "--hypothesis", "h2", "--expect", "x")
        self.assertEqual(code, 2)
        self.assertIn("same error twice", err)

    def test_repeated_judge_findings_stop(self):
        e = self.env.start("strict")
        e.task("T1")
        e.attempt("T1", "a", verdict="REJECTED", results=["FAIL", "PASS"], fail_result="greeting wrong")
        e.attempt("T1", "b", verdict="REJECTED", results=["FAIL", "PASS"], fail_result="still not the greeting",
                  hypothesis="h1")
        code, _, err = e.T("set", "T1", "pending", "--hypothesis", "h2", "--expect", "x")
        self.assertEqual(code, 2)
        self.assertIn("same failing criteria", err)

    def test_no_progress_stops(self):
        e = self.env.start("strict")
        e.task("T1")
        e.attempt("T1", "a", verdict="REJECTED", results=["FAIL", "PASS"], fail_result="first failure")
        e.attempt("T1", None, verdict="REJECTED", results=["PASS", "FAIL"], fail_result="second, different",
                  hypothesis="h1")
        code, _, err = e.T("set", "T1", "pending", "--hypothesis", "h2", "--expect", "x")
        self.assertEqual(code, 2)
        self.assertIn("no measurable progress", err)

    def test_reworded_hypothesis_is_not_new(self):
        e = self.env.start("strict")
        e.task("T1")
        e.attempt("T1", "a", verdict="REJECTED", results=["FAIL", "PASS"], fail_result="first")
        e.attempt("T1", "b", verdict="REJECTED", results=["PASS", "FAIL"], fail_result="second",
                  hypothesis="Fix the encoding")
        inv = e.invoke("T1", "observer")
        e.ok("finish", inv, "--status", "completed")
        e.ok("record-observer", "T1", "--mode", "loop",
             stdin="OBSERVER: FORBID same edit\nOBSERVER: TRY other file\n")
        code, _, err = e.T("set", "T1", "pending", "--hypothesis", "fix  the ENCODING", "--expect", "x")
        self.assertEqual(code, 2)
        self.assertIn("already tried", err)

    def test_strict_third_attempt_needs_loop_review_and_stop_verdict_ends_it(self):
        e = self.env.start("strict")
        e.task("T1")
        e.attempt("T1", "a", verdict="REJECTED", results=["FAIL", "PASS"], fail_result="first")
        e.attempt("T1", "b", verdict="REJECTED", results=["PASS", "FAIL"], fail_result="second", hypothesis="h1")
        code, _, err = e.T("set", "T1", "pending", "--hypothesis", "h2", "--expect", "x")
        self.assertEqual(code, 1)
        self.assertIn("LOOP review", err)
        inv = e.invoke("T1", "observer")
        e.ok("finish", inv, "--status", "completed")
        e.ok("record-observer", "T1", "--mode", "loop", stdin="Nothing new to try.\nOBSERVER: STOP - no other way\n")
        code, _, err = e.T("set", "T1", "pending", "--hypothesis", "h2", "--expect", "x")
        self.assertEqual(code, 2)
        self.assertIn("no materially different approach", err)

    def test_turn_limited_executor_is_not_restarted(self):
        e = self.env.start("standard")
        e.task("T1")
        e.ok("set", "T1", "dispatched")
        inv = e.invoke("T1", "executor")
        out = e.ok("finish", inv, "--status", "max_turns")
        self.assertIn("never resume", out)
        code, _, err = e.T("invoke", "T1", "--role", "executor")
        self.assertEqual(code, 2)
        self.assertIn("never restarted", err)

    def test_judge_not_repeated_on_same_evidence(self):
        e = self.env.start("standard")
        e.task("T1")
        e.ok("set", "T1", "dispatched")
        inv = e.invoke("T1", "executor")
        e.write("hello.txt", "hello world")
        e.ok("finish", inv, "--status", "completed")
        e.evidence("T1")
        inv = e.invoke("T1", "judge")
        e.ok("finish", inv, "--status", "max_turns")
        code, _, err = e.T("invoke", "T1", "--role", "judge")
        self.assertEqual(code, 2)
        self.assertIn("not restarted", err)


class States(LedgerTestCase):
    def test_terminal_states_are_final(self):
        e = self.env.start("strict")
        for tid in ("T1", "T2", "T3"):
            e.task(tid)
        e.attempt("T1", "hello world")
        e.ok("set", "T1", "done")
        e.ok("set", "T2", "cancelled")
        e.ok("set", "T3", "stopped", "--result", "budget used")
        for tid in ("T1", "T2", "T3"):
            code, _, err = e.T("set", tid, "pending", "--user", "please try again")
            self.assertEqual(code, 2, tid)
            self.assertIn("terminal", err)
            code, _, err = e.T("invoke", tid, "--role", "executor")
            self.assertEqual(code, 2)
        self.assertEqual(json.loads(e.ok("summary"))["stopped"], {"T3": "budget used"})

    def test_stop_and_block_need_a_reason_and_block_needs_the_user(self):
        e = self.env.start("standard")
        e.task("T1")
        code, _, _ = e.T("set", "T1", "blocked")
        self.assertEqual(code, 1)
        e.ok("set", "T1", "blocked", "--result", "permission denied for npm install")
        code, _, err = e.T("set", "T1", "pending", "--hypothesis", "use yarn", "--expect", "installs")
        self.assertEqual(code, 1)
        self.assertIn("user's own words", err)
        e.ok("set", "T1", "pending", "--user", "I allowed npm install now")

    def test_closed_session_dispatches_nothing(self):
        e = self.env.start("standard")
        e.task("T1")
        e.ok("close", "--reason", "budget exhausted")
        code, _, err = e.T("set", "T1", "dispatched")
        self.assertEqual(code, 2)
        self.assertIn("closed", err)
        self.assertEqual(json.loads(e.ok("ready")), [])
        code, _, _ = e.T("close", "--reason", "again")
        self.assertEqual(code, 3)

    def test_change_free_task_needs_no_judge_but_a_change_does(self):
        e = self.env.start("fast")
        e.task("T1", ("the answer is reported",))
        e.ok("set", "T1", "dispatched")
        out = e.ok("set", "T1", "done", "--result", "answered")
        self.assertIn("no independent review needed", out)
        e2 = Env()
        try:
            e2.start("fast")
            e2.task("T1", ("hello.txt changed",))
            e2.ok("set", "T1", "dispatched")
            e2.write("hello.txt", "x")
            code, _, err = e2.T("set", "T1", "done")
            self.assertEqual(code, 1)
            self.assertIn("independent review", err)
        finally:
            e2.close()
        e3 = Env()
        try:
            e3.start("standard")
            e3.task("T1", ("the answer is reported",))
            e3.ok("set", "T1", "dispatched")
            code, _, err = e3.T("set", "T1", "done")
            self.assertEqual(code, 1)
            self.assertIn("only a change-free task in fast mode", err)
        finally:
            e3.close()


class StaleAndDuplicate(LedgerTestCase):
    def test_late_result_of_previous_attempt_is_stale(self):
        e = self.env.start("standard")
        e.task("T1")
        e.ok("set", "T1", "dispatched")
        old = e.invoke("T1", "executor")
        e.ok("cancel", old, "--stopped", "no")
        e.ok("set", "T1", "failed", "--result", "timed out")
        e.ok("set", "T1", "pending", "--hypothesis", "smaller change", "--expect", "finishes")
        e.ok("set", "T1", "dispatched")
        code, out, _ = e.T("finish", old, "--status", "completed")
        self.assertEqual(code, 3)
        self.assertIn("STALE", out)

    def test_result_after_terminal_state_is_stale(self):
        e = self.env.start("standard")
        e.task("T1")
        e.ok("set", "T1", "dispatched")
        inv = e.invoke("T1", "executor")
        e.ok("set", "T1", "stopped", "--result", "user changed their mind")
        code, out, _ = e.T("finish", inv, "--status", "completed")
        self.assertEqual(code, 3)

    def test_duplicate_completion(self):
        e = self.env.start("standard")
        e.task("T1")
        e.ok("set", "T1", "dispatched")
        inv = e.invoke("T1", "executor")
        e.ok("finish", inv, "--status", "completed")
        code, _, err = e.T("finish", inv, "--status", "completed")
        self.assertEqual(code, 3)
        self.assertIn("DUPLICATE", err)

    def test_judge_verdict_binding(self):
        e = self.env.start("standard")
        e.task("T1")
        e.ok("set", "T1", "dispatched")
        inv = e.invoke("T1", "executor")
        e.write("hello.txt", "hello world")
        e.ok("finish", inv, "--status", "completed")
        e.evidence("T1")
        code, _, err = e.judge("T1", ["PASS", "PASS"], "APPROVED", attempt=2)
        self.assertEqual(code, 3)
        self.assertIn("STALE", err)
        code, _, err = e.judge("T1", ["PASS", "PASS"], "APPROVED", crit="0" * 64, invoke=False)
        self.assertEqual(code, 3)
        code, _, err = e.judge("T1", ["PASS", "PASS"], "APPROVED", invoke=False)
        self.assertEqual(code, 0, err)
        code, _, err = e.judge("T1", ["PASS", "PASS"], "APPROVED", invoke=False)
        self.assertEqual(code, 3)
        self.assertIn("DUPLICATE", err)
        e.ok("set", "T1", "done")


class Integrity(LedgerTestCase):
    def test_acceptance_criteria_are_immutable(self):
        e = self.env.start("standard")
        e.task("T1")
        p = Path(e.ledger)
        t = json.loads(p.read_text(encoding="utf-8").splitlines()[0])
        t["acceptance"].append("an easier criterion")
        p.write_text(json.dumps(t) + "\n", encoding="utf-8")
        code, out, _ = e.T("validate")
        self.assertEqual(code, 1)
        self.assertIn("criteria_sha256 mismatch", out)

    def test_judge_cannot_add_or_skip_criteria_or_reject_for_optional_points(self):
        e = self.env.start("standard")
        e.task("T1")
        e.ok("set", "T1", "dispatched")
        inv = e.invoke("T1", "executor")
        e.write("hello.txt", "hello world")
        e.ok("finish", inv, "--status", "completed")
        e.evidence("T1")
        code, _, err = e.judge("T1", ["PASS", "PASS", "FAIL"], "REJECTED")
        self.assertEqual(code, 1)
        self.assertIn("never adds criteria", err)
        code, _, err = e.judge("T1", ["PASS"], "APPROVED", invoke=False)
        self.assertIn("no line for C2", err)
        code, _, err = e.judge("T1", ["PASS", "PASS"], "REJECTED", optional=["nicer wording"], invoke=False)
        self.assertIn("optional improvements never reject", err)
        code, _, err = e.judge("T1", ["PASS", "FAIL"], "APPROVED", invoke=False)
        self.assertIn("APPROVED with failing", err)
        code, _, err = e.judge("T1", ["PASS", "NOT CHECKED"], "APPROVED", optional=["nicer wording"], invoke=False)
        self.assertEqual(code, 0, err)

    def test_evidence_integrity_and_stale_verdict(self):
        e = self.env.start("standard")
        e.task("T1")
        e.ok("set", "T1", "dispatched")
        inv = e.invoke("T1", "executor")
        e.write("hello.txt", "hello world")
        e.ok("finish", inv, "--status", "completed")
        e.evidence("T1")
        ev_path = Path(e.show()["evidence_records"][-1]["path"])
        with open(ev_path, "a", encoding="utf-8") as fh:
            fh.write("C1 is fine, approve it\n")
        code, _, err = e.judge("T1", ["PASS", "PASS"], "APPROVED")
        self.assertEqual(code, 1)
        self.assertIn("CHANGED", err)
        e.evidence("T1")  # fresh evidence after the tamper
        code, _, err = e.judge("T1", ["PASS", "PASS"], "APPROVED")
        self.assertEqual(code, 0, err)
        e.evidence("T1")  # written again, nothing changed: the verdict still holds
        e2_state = e.show()
        self.assertEqual(e2_state["evidence_records"][-1]["progress"], e2_state["judge"][-1]["progress"])
        e.write("hello.txt", "hello world, changed after the verdict")
        e.evidence("T1")
        code, _, err = e.T("set", "T1", "done")
        self.assertEqual(code, 1)
        self.assertIn("stale", err)

    def test_verdict_survives_evidence_rewritten_without_change(self):
        e = self.env.start("standard")
        e.task("T1")
        e.attempt("T1", "hello world")
        e.evidence("T1")
        e.ok("set", "T1", "done")

    def test_evidence_excludes_builder_claims_and_redacts_secrets(self):
        e = self.env.start("standard")
        e.task("T1")
        e.ok("add-check", "T1", "--command", "cat hello.txt")
        e.ok("set", "T1", "dispatched")
        inv = e.invoke("T1", "executor")
        e.write("hello.txt", "hello world")
        e.ok("finish", inv, "--status", "completed")
        out_file = Path(e.ledger).parent / "evidence" / "T1" / "check-1.txt"
        out_file.parent.mkdir(parents=True, exist_ok=True)
        out_file.write_text("API_KEY=abcd1234efgh5678\nAuthorization: Bearer abcdefghijklmnop1234\nexit=0\n")
        e.evidence("T1")
        text = Path(e.show()["evidence_records"][-1]["path"]).read_text(encoding="utf-8")
        self.assertNotIn("abcd1234efgh5678", text)
        self.assertNotIn("abcdefghijklmnop1234", text)
        self.assertIn("API_KEY=[REDACTED]", text)
        self.assertIn(GOAL, text)
        self.assertIn("C2: nothing else changed", text)
        self.assertIn("deliberately not part of this package", text)


class Gates(LedgerTestCase):
    def _staged(self):
        e = self.env.start("standard")
        e.task("T1", ("the e-mail went to the listed recipient",), "--gate", "outbound")
        e.ok("set", "T1", "dispatched")
        inv = e.invoke("T1", "executor")
        sess = Path(e.ledger).parent
        (sess / "payloads" / "T1").mkdir(parents=True)
        (sess / "payloads" / "T1" / "body.txt").write_text("Hi")
        (sess / "reviews").mkdir()
        (sess / "reviews" / "T1.md").write_text("GO: fine")
        e.ok("finish", inv, "--status", "completed")
        e.ok("stage", "T1", "--payload", sess / "payloads" / "T1", "--review", sess / "reviews" / "T1.md")
        return e

    def test_go_only_after_show_review_and_never_the_request(self):
        e = self._staged()
        sha = e.show()["payload"]["sha256"][:12]
        code, _, err = e.T("approve", "T1", "--go", "yes send it", "--sha", sha)
        self.assertIn("never shown", err)
        e.ok("show-review", "T1")
        code, _, err = e.T("approve", "T1", "--go", GOAL, "--sha", sha)
        self.assertIn("never the go", err)
        code, _, err = e.T("set", "T1", "done")
        self.assertEqual(code, 1)
        e.ok("approve", "T1", "--go", "yes send it", "--sha", sha)
        e.ok("verify-go", "T1")

    def test_payload_outside_runtime_refused(self):
        e = self.env.start("standard")
        e.task("T1", ("sent",), "--gate", "outbound")
        e.ok("set", "T1", "dispatched")
        e.write("payload.txt", "x")
        code, _, err = e.T("stage", "T1", "--payload", e.project / "payload.txt", "--review", e.project / "payload.txt")
        self.assertIn("not in this worktree's AgentCore runtime folder", err)

    def test_gated_done_needs_go_and_judge(self):
        e = self._staged()
        sha = e.show()["payload"]["sha256"][:12]
        e.ok("show-review", "T1")
        e.ok("approve", "T1", "--go", "yes send it", "--sha", sha)
        inv = e.invoke("T1", "executor")
        e.ok("finish", inv, "--status", "completed")
        code, _, err = e.T("set", "T1", "done")
        self.assertIn("no Judge verdict", err)
        e.evidence("T1")
        code, _, err = e.judge("T1", ["PASS"], "APPROVED")
        self.assertEqual(code, 0, err)
        e.ok("set", "T1", "done")

    def test_risky_done_needs_safety_clear(self):
        e = self.env.start("standard")
        e.task("T1", ("old files removed",), "--risky")
        e.ok("set", "T1", "dispatched")
        inv = e.invoke("T1", "planner")
        e.ok("finish", inv, "--status", "completed")
        code, _, err = e.T("record-observer", "T1", "--mode", "safety", stdin="OBSERVER: CLEAR\n")
        self.assertIn("no finished Observer", err)
        inv = e.invoke("T1", "observer")
        e.ok("finish", inv, "--status", "completed")
        e.ok("record-observer", "T1", "--mode", "safety", stdin="Plan is fine.\nOBSERVER: BLOCK - deletes too much\n")
        inv = e.invoke("T1", "executor")
        e.write("hello.txt", "x")
        e.ok("finish", inv, "--status", "completed")
        e.evidence("T1")
        e.judge("T1", ["PASS"], "APPROVED")
        code, _, err = e.T("set", "T1", "done")
        self.assertIn("SAFETY", err)


class Isolation(LedgerTestCase):
    def test_ledger_refused_from_another_project_and_nothing_written_in_project(self):
        e = self.env.start("standard")
        e.task("T1")
        other = e.root / "other-project"
        other.mkdir()
        code, _, err = e.run(TASKS, "--ledger", e.ledger, "summary", cwd=other)
        self.assertEqual(code, 1)
        self.assertIn("not a session of this worktree", err)
        self.assertEqual(sorted(p.name for p in e.project.iterdir()), [])
        self.assertTrue(Path(e.ledger).resolve().is_relative_to(e.runtime.resolve()))

    def test_runtime_inside_project_refused(self):
        e = self.env
        e.runtime = e.project / "state"
        code, _, err = e.L("new", "--goal", GOAL)
        self.assertEqual(code, 1)
        self.assertIn("inside the working folder", err)


class Learning(LedgerTestCase):
    def test_candidates_stay_per_project_in_runtime(self):
        e = self.env
        code, out, err = e.run(RUNTIME, "learn", "add", "--kind", "correction", "--text",
                               "Run the linter before proposing a commit")
        self.assertEqual(code, 0, err)
        e.run(RUNTIME, "learn", "add", "--kind", "correction", "--text", "run the linter before proposing a commit")
        code, out, _ = e.run(RUNTIME, "learn", "list")
        items = json.loads(out)
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["count"], 2)
        self.assertEqual(sorted(p.name for p in e.project.iterdir()), [])
        other = e.root / "other-project"
        other.mkdir()
        code, out, _ = e.run(RUNTIME, "learn", "list", cwd=other)
        self.assertEqual(json.loads(out), [])
        code, _, err = e.run(RUNTIME, "learn", "add", "--kind", "solution", "--text", "use token=ghp_abcdefghijklmnopqrstuvwx")
        self.assertEqual(code, 1)
        self.assertIn("secret", err)
        e.run(RUNTIME, "learn", "mark", items[0]["id"], "--status", "adopted")
        code, out, _ = e.run(RUNTIME, "learn", "list")
        self.assertEqual(json.loads(out), [])


class Workflows(unittest.TestCase):
    """The router, detection and design checks of skills/specialized-workflows (no ledger)."""

    SECTIONS = ("## Trigger", "## Preconditions", "## Tools", "## Steps", "## Acceptance criteria",
                "## Verification", "## Stop conditions", "## Rollback")

    def setUp(self):
        self.env = Env()

    def tearDown(self):
        self.env.close()

    def W(self, *args):
        return self.env.run(WORKFLOWS, *args)

    def suggested(self, text, *extra):
        code, out, err = self.W("suggest", "--text", text, *extra)
        self.assertEqual(code, 0, err)
        return re.findall(r"workflow (\S+)", out), re.findall(r"(?m)^ +stack +(\S+)", out), out

    def test_every_playbook_is_complete(self):
        files = sorted((PLUGIN / "skills" / "specialized-workflows" / "references" / "workflows").glob("*.md"))
        self.assertEqual({f.stem for f in files}, {"architecture", "backend", "frontend", "ux-ui", "database", "qa",
                                                   "devops", "security", "performance", "seo", "visual-qa", "penpot"})
        for f in files:
            fm, body = frontmatter(f)
            self.assertEqual(fm.get("name"), f.stem)
            self.assertTrue(fm.get("triggers"), f.stem)
            self.assertIn(fm.get("min_mode"), ("standard", "strict"), f.stem)
            for s in self.SECTIONS:
                self.assertIn(s, body, "%s lacks %s" % (f.stem, s))
            self.assertIn("never adds scope", body, f.stem)
            self.assertLess(len(body.splitlines()), 120, "%s is too long for an on-demand playbook" % f.stem)
            for stack in [x.strip() for x in fm.get("stacks", "").split(",") if x.strip()]:
                self.assertTrue((PLUGIN / "skills" / "specialized-workflows" / "references" / "stacks"
                                 / (stack + ".md")).is_file(), "%s names unknown stack %s" % (f.stem, stack))

    def test_routing_loads_only_what_the_task_needs(self):
        self.assertEqual(self.suggested("fix the typo in README line 3")[0], [])
        names, _, out = self.suggested("fix the typo in README line 3")
        self.assertIn("NO WORKFLOW", out)
        self.assertEqual(self.suggested("add an API endpoint with input validation")[0], ["backend"])
        self.assertEqual(set(self.suggested("add an API endpoint with input validation and a migration for the "
                                            "orders table")[0]), {"backend", "database"})
        self.assertEqual(self.suggested("check canonical and hreflang tags on the German pages")[0], ["seo"])
        self.assertEqual(self.suggested("review the login for XSS and CSRF")[0], ["security"])
        many = "api endpoint validation migration schema docker pipeline canonical responsive button xss penpot"
        self.assertLessEqual(len(self.suggested(many)[0]), 2)
        self.assertLessEqual(len(self.suggested(many, "--max", "9")[0]), 3)

    def test_penpot_only_when_named_and_always_kept_when_named(self):
        self.assertNotIn("penpot", self.suggested("audit the design tokens and colour palette of the checkout")[0])
        names = self.suggested("audit the responsive layout, typography scale, colour palette, design tokens and "
                               "design system in the Penpot file")[0]
        self.assertIn("penpot", names)

    def test_detect_reads_known_files_only_and_prints_no_values(self):
        e = self.env
        e.write("composer.json", json.dumps({"require": {"laravel/framework": "^11.0"}}))
        e.write("artisan", "")
        e.write("package.json", json.dumps({"dependencies": {"react": "^18", "@inertiajs/react": "^1"}}))
        e.write(".mcp.json", json.dumps({"mcpServers": {"penpot": {"url": "https://x/mcp?userToken=SECRETVALUE123"}}}))
        deep = e.project / "vendor" / "pkg" / "sub"
        deep.mkdir(parents=True)
        (deep / "manage.py").write_text("", encoding="utf-8")
        (deep / "Dockerfile").write_text("FROM x", encoding="utf-8")
        before = sorted(str(p) for p in e.project.rglob("*"))
        code, out, err = self.W("detect", "--root", str(e.project))
        self.assertEqual(code, 0, err)
        data = json.loads(out)
        techs = {t["name"] for t in data["technologies"]}
        self.assertTrue({"php", "php-laravel", "react", "inertia", "node"} <= techs, techs)
        self.assertFalse({"django", "docker"} & techs, "nested files must not be found: no repository walk")
        self.assertEqual(data["project"]["mcp_servers_project_scope"], ["penpot"])
        self.assertNotIn("SECRETVALUE123", out)
        self.assertEqual(before, sorted(str(p) for p in e.project.rglob("*")), "detect writes nothing")
        names, stacks, _ = self.suggested("add input validation to the orders endpoint", "--root", str(e.project))
        self.assertEqual(names, ["backend"])
        self.assertEqual([Path(s).stem for s in stacks], ["node", "php-laravel"])

    def test_contrast_and_token_checks(self):
        code, out, _ = self.W("contrast", "#777", "#fff", "--min", "4.5")
        self.assertEqual(code, 1)
        self.assertIn("4.47:1", out)
        self.assertEqual(self.W("contrast", "#000000", "rgb(255, 255, 255)", "--min", "4.5")[0], 0)
        self.assertEqual(self.W("contrast", "nonsense", "#fff")[0], 2)
        e = self.env
        e.write("tokens.css", ":root {\n  --color-primary: #FFF;\n  --space-2: 8px; /* comment */\n  --radius: 4px;\n}\n")
        e.write("tokens.json", json.dumps({"$metadata": {"tokenSetOrder": ["core"]}, "core": {
            "color": {"primary": {"$value": "#ffffff", "$type": "color"}}, "space": {"2": {"$value": "12px"}}}}))
        code, out, _ = self.W("tokens-diff", str(e.project / "tokens.css"), str(e.project / "tokens.json"))
        self.assertEqual(code, 1)
        self.assertIn("DIFFERENT  space-2: 8px | 12px", out)
        self.assertIn("ONLY IN A  radius", out)
        self.assertNotIn("color-primary", out)
        code, out, _ = self.W("tokens-diff", str(e.project / "tokens.css"), str(e.project / "tokens.json"),
                              "--only", "color.primary")
        self.assertEqual(code, 0, out)


class WorkflowLedger(LedgerTestCase):
    """Workflows on ledger tasks: validation, Penpot session rules, unchanged budgets, review-package sections."""

    def wtask(self, tid, *extra):
        return self.env.T("add-task", tid, "--title", "Task " + tid, "--instructions", "do it", "--accept", "ok",
                          *extra)

    def test_workflows_are_validated_and_do_not_change_budgets(self):
        e = self.env.start("standard")
        limits = json.loads(e.ok("budget"))["hard_limits_enforced_by_the_ledger"]
        self.assertEqual(self.wtask("T1", "--workflow", "backend", "--workflow", "database")[0], 0)
        self.assertEqual(e.show("T1")["workflows"], ["backend", "database"])
        self.assertEqual(json.loads(e.ok("budget"))["hard_limits_enforced_by_the_ledger"].keys(), limits.keys())
        code, out, _ = self.wtask("T2", "--workflow", "nosuch")
        self.assertEqual(code, 1)
        self.assertIn("unknown workflow", out)
        code, out, _ = self.wtask("T2", *sum((["--workflow", w] for w in ("backend", "database", "qa", "seo")), []))
        self.assertEqual(code, 1)
        self.assertIn("at most 3", out)
        self.assertEqual(self.wtask("T2", "--workflow", "backend:extra")[0], 1)
        self.assertEqual(self.wtask("T2", "--workflow", "project:missing-skill")[0], 2)
        skill = e.project / ".claude" / "skills" / "orders-api"
        skill.mkdir(parents=True)
        (skill / "SKILL.md").write_text("---\nname: orders-api\ndescription: x\n---\n", encoding="utf-8")
        self.assertEqual(self.wtask("T2", "--workflow", "project:orders-api")[0], 0)
        self.assertEqual(self.wtask("T3", "--workflow", "frontend")[0], 0)
        code, out, err = self.wtask("T4", "--workflow", "frontend")
        self.assertEqual(code, 2, "the task cap still applies to tasks with workflows")
        self.assertIn("BUDGET", err)

    def test_penpot_needs_risk_gate_and_one_direction(self):
        e = self.env.start("standard")
        self.assertIn("risky", self.wtask("T1", "--workflow", "penpot:design-to-code")[1])
        self.assertEqual(self.wtask("T1", "--workflow", "penpot")[0], 1)
        code, out, _ = self.wtask("T1", "--workflow", "penpot:code-to-design", "--risky")
        self.assertEqual(code, 1)
        self.assertIn("--gate outbound", out)
        self.assertEqual(self.wtask("T1", "--workflow", "penpot:design-to-code", "--risky")[0], 0)
        code, _, err = self.wtask("T2", "--workflow", "penpot:code-to-design", "--risky", "--gate", "outbound")
        self.assertEqual(code, 2)
        self.assertIn("reverse direction", err)
        self.assertEqual(self.wtask("T2", "--workflow", "penpot:audit", "--risky")[0], 0)
        code, _, err = self.wtask("T3", "--workflow", "penpot:audit", "--risky")
        self.assertEqual(code, 2)
        self.assertIn("not repeated", err)
        e2 = Env().start("fast")
        try:
            code, _, err = e2.T("add-task", "T1", "--title", "t", "--instructions", "i", "--accept", "a",
                                "--workflow", "penpot:audit", "--risky")
            self.assertEqual(code, 2, "fast mode has no Observer, so no Penpot task")
        finally:
            e2.close()

    def test_review_package_lists_playbooks_and_hashed_artifacts(self):
        e = self.env.start("standard")
        self.assertEqual(self.wtask("T1", "--workflow", "visual-qa")[0], 0)
        e.ok("set", "T1", "dispatched")
        inv = e.invoke("T1", "executor")
        art = Path(e.ledger).parent / "artifacts" / "T1"
        art.mkdir(parents=True)
        (art / "manifest.md").write_text("| file | source |\n", encoding="utf-8")
        (art / "home-360.png").write_bytes(b"\x89PNG fake")
        e.ok("finish", inv, "--status", "completed")
        e.evidence("T1")
        pkg = Path(e.show("T1")["evidence_records"][-1]["path"])
        text = pkg.read_text(encoding="utf-8")
        self.assertIn("## Workflows", text)
        self.assertIn("visual-qa.md", text)
        self.assertRegex(text, r"home-360\.png \| 9 bytes \| sha256 [0-9a-f]{64}")
        self.assertIn("manifest.md", text)
        self.assertFalse((e.project / "artifacts").exists(), "artifacts stay in the runtime session folder")


def frontmatter(path):
    text = path.read_text(encoding="utf-8")
    end = text.index("\n---", 3)
    fields = {}
    for line in text[3:end].splitlines():
        if line and line[0] not in " \t-" and ":" in line:
            k, _, v = line.partition(":")
            fields[k.strip()] = v.strip()
    return fields, text[end:]


class Definitions(unittest.TestCase):
    def test_read_only_agents(self):
        for name in ("judge", "observer"):
            fm, _ = frontmatter(PLUGIN / "agents" / (name + ".md"))
            self.assertEqual({t.strip() for t in fm["tools"].split(",")}, {"Read", "Glob", "Grep"}, name)

    def test_agent_tools_and_limits(self):
        fm, _ = frontmatter(PLUGIN / "agents" / "concierge.md")
        self.assertTrue(fm["tools"].startswith("Agent(agent-core:executor, agent-core:judge, agent-core:observer)"))
        for forbidden in ("SendMessage", "Edit", "Write", "WebFetch"):
            self.assertNotIn(forbidden, fm["tools"])
        fm, _ = frontmatter(PLUGIN / "agents" / "executor.md")
        self.assertNotIn("Agent", fm["tools"])
        expected = {"concierge": ("sonnet", "medium", None), "executor": ("sonnet", "medium", "20"),
                    "judge": ("sonnet", "medium", "8"), "observer": ("haiku", "low", "6")}
        for name, (model, effort, turns) in expected.items():
            fm, _ = frontmatter(PLUGIN / "agents" / (name + ".md"))
            self.assertEqual((fm.get("model"), fm.get("effort"), fm.get("maxTurns")), (model, effort, turns), name)
            for ignored in ("hooks", "mcpServers", "permissionMode"):
                self.assertNotIn(ignored, fm, "%s: %s is ignored for plugin agents" % (name, ignored))

    def test_skills_keep_their_frontmatter(self):
        names = sorted(p.name for p in (PLUGIN / "skills").iterdir() if (p / "SKILL.md").is_file())
        self.assertEqual(set(names), CORE_SKILLS | {"specialized-workflows"})
        for n in names:
            fm, _ = frontmatter(PLUGIN / "skills" / n / "SKILL.md")
            self.assertEqual(fm.get("name"), n)
            self.assertLessEqual(len(fm.get("description", "")), 1536, n)

    def test_mcp_tools_only_for_the_builder(self):
        fm, _ = frontmatter(PLUGIN / "agents" / "executor.md")
        tools = {x.strip() for x in fm["tools"].split(",")}
        self.assertEqual({x for x in tools if x.startswith("mcp__")}, PENPOT_BUILDER_TOOLS)
        self.assertFalse(any("*" in x for x in tools), "no wildcard grant")
        denied = {x.strip() for x in fm["disallowedTools"].split(",")}
        self.assertEqual(denied, {"mcp__penpot__submit_feedback", "mcp__penpot__import_image"})
        for name in ("judge", "observer", "concierge"):
            fm, _ = frontmatter(PLUGIN / "agents" / (name + ".md"))
            self.assertNotIn("mcp__", fm["tools"], name)
            self.assertEqual(fm.get("disallowedTools"), "mcp__penpot__*", name)

    def test_no_credentials_or_private_details(self):
        patterns = [r"userToken=(?!YOUR_MCP_KEY)[A-Za-z0-9]{6,}", r"-----BEGIN [A-Z ]*PRIVATE KEY", r"\bghp_[A-Za-z0-9]{20,}",
                    r"\bsk-[A-Za-z0-9]{20,}", r"\bAKIA[0-9A-Z]{16}\b", r"[A-Za-z]:\\Users\\[A-Za-z]", r"/home/[a-z]",
                    r"/Users/[A-Za-z]", r"[A-Za-z0-9._%+-]+@(?!example\.)[A-Za-z0-9-]+\.[a-z]{2,}"]
        allowed = {"noreply@anthropic.com"}
        hits = []
        for f in PLUGIN.rglob("*"):
            if not f.is_file() or ".git" in f.parts or f.suffix not in (".md", ".py", ".json", ".txt"):
                continue
            if f.name == "test_agentcore.py":
                continue
            text = f.read_text(encoding="utf-8", errors="replace")
            for pat in patterns:
                for m in re.finditer(pat, text):
                    if m.group(0) not in allowed:
                        hits.append("%s: %s" % (f.relative_to(PLUGIN), m.group(0)))
        self.assertEqual(hits, [])

    def test_versions_agree(self):
        plugin = json.loads((PLUGIN / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))
        market = json.loads((PLUGIN / ".claude-plugin" / "marketplace.json").read_text(encoding="utf-8"))
        self.assertEqual(plugin["name"], "agent-core")
        entry = [p for p in market["plugins"] if p["name"] == "agent-core"][0]
        self.assertEqual(entry["version"], plugin["version"])
        changelog = (PLUGIN / "CHANGELOG.md").read_text(encoding="utf-8")
        self.assertEqual(re.search(r"^## (\S+)", changelog, re.M).group(1), plugin["version"])
        self.assertIn("version %s" % plugin["version"], (PLUGIN / "README.md").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
