#!/usr/bin/env python3
"""Deterministic timing of AgentCore's own scripts on a disposable synthetic project: no agent, model or network.

Measures wall-clock time of the script commands that do file-system work (knowledge index build and refresh,
technology detection, ledger writes under the lock, a delivery snapshot), so two plugin folders can be compared on the
same machine. It says nothing about API tokens or agent behaviour: those need the live protocol in
docs/benchmark-protocol.md.

    python3 -B tests/benchmark_deterministic.py [--plugin DIR] [--files N] [--repeat R] [--json]

--plugin defaults to this plugin folder; point it at another copy (for example an earlier version) to compare.
Everything is created in a temporary folder with its own AGENTCORE_RUNTIME_DIR and removed afterwards.
"""
import argparse
import json
import os
import shutil
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path


def make_project(root, files):
    """A small monorepo: a Laravel backend, a Vue frontend, docs, a skill and `files` plain source files."""
    def w(rel, text):
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")
    w("backend/composer.json", json.dumps({"require": {"laravel/framework": "^11.0", "filament/filament": "^3.2"}}))
    w("backend/artisan", "#!/usr/bin/env php\n")
    w("frontend/package.json", json.dumps({"dependencies": {"vue": "^3.4", "@inertiajs/vue3": "^1"},
                                           "devDependencies": {"vite": "^5", "typescript": "^5"}}))
    w(".claude/skills/orders/SKILL.md", "---\nname: orders\ndescription: Orders API conventions.\n---\nUse DTOs.\n")
    w("docs/decisions/0001-orders.md", "# Orders\n\nOrders are immutable once paid.\n")
    w("CLAUDE.md", "# Project\n\nRun `composer test` in backend.\n")
    for i in range(files):
        w("backend/app/Module%02d/File%04d.php" % (i % 40, i), "<?php\n// file %d\n" % i + "x" * 400)


def run(plugin, script, args, cwd, env):
    t = time.perf_counter()
    r = subprocess.run([sys.executable, "-I", "-B", str(plugin / script)] + args, cwd=str(cwd), env=env,
                       capture_output=True, timeout=600)
    dt = time.perf_counter() - t
    if r.returncode != 0:
        raise SystemExit("%s %s failed: %s" % (script, args, r.stderr.decode("utf-8", "replace")[-500:]))
    return dt, r.stdout.decode("utf-8", "replace")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--plugin", default=str(Path(__file__).resolve().parents[1]))
    ap.add_argument("--files", type=int, default=2000)
    ap.add_argument("--repeat", type=int, default=3)
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    plugin = Path(a.plugin).resolve()
    tmp = Path(tempfile.mkdtemp(prefix="agentcore-bench-"))
    results = {}
    try:
        project = tmp / "project"
        project.mkdir()
        make_project(project, a.files)
        env = dict(os.environ, AGENTCORE_RUNTIME_DIR=str(tmp / "runtime"), PYTHONIOENCODING="utf-8")

        def measure(name, script, args, setup=None):
            times = []
            for _ in range(a.repeat):
                if setup:
                    setup()
                times.append(run(plugin, script, args, project, env)[0])
            results[name] = {"median_s": round(statistics.median(times), 3), "min_s": round(min(times), 3),
                             "runs": len(times)}

        know, wf = "lib/agentcore_knowledge.py", "skills/specialized-workflows/scripts/workflows.py"
        measure("knowledge rebuild (full build)", know, ["rebuild"])
        measure("knowledge init (nothing changed)", know, ["init"])
        measure("workflows detect", wf, ["detect", "--root", str(project)])
        ledger = run(plugin, "skills/task-ledger/scripts/tasks.py", ["new", "--goal", "benchmark"], project, env)[1]
        ledger = ledger.strip().splitlines()[-1]
        tasks = "skills/task-ledger/scripts/tasks.py"
        run(plugin, tasks, ["--ledger", ledger, "mode", "standard", "--reason", "benchmark"], project, env)
        counter = iter(range(10 ** 6))
        times = []
        for _ in range(3):  # the standard mode's task budget: three tasks per session
            n = next(counter)
            times.append(run(plugin, tasks, ["--ledger", ledger, "add-task", "B%d" % n, "--title", "task %d" % n,
                                             "--instructions", "edit file %d" % n, "--accept", "file %d edited" % n], project, env)[0])
        results["ledger add-task (locked write)"] = {"median_s": round(statistics.median(times), 3),
                                                      "min_s": round(min(times), 3), "runs": len(times)}
        dl = "lib/agentcore_delivery.py"
        out = run(plugin, dl, ["new", "--title", "Bench", "--profile", "quick"], project, env)[1]
        did = next((w for w in out.split() if len(w) == 24 and w[8] == "-" and w[15] == "-"), None)
        where = json.loads(run(plugin, dl, ["where", did], project, env)[1]) if did else {}
        evidence = Path(where.get("work", tmp)) / "t.txt"
        evidence.write_text("5 passed\n", encoding="utf-8")
        for args in (["record", did, "implementation"],
                     ["evidence", "add", did, "--file", str(evidence), "--kind", "test-output", "--status", "passed",
                      "--source", "project-tests", "--qa", "functional", "--requirement", "R1"],
                     ["record", did, "functional-qa"]):
            subprocess.run([sys.executable, "-I", "-B", str(plugin / dl)] + args, cwd=str(project), env=env,
                           capture_output=True)
        r = subprocess.run([sys.executable, "-I", "-B", str(plugin / dl), "freeze", did or "-", "--scope", "bench",
                            "--user", "freeze it for the benchmark"], cwd=str(project), env=env, capture_output=True)
        if did and r.returncode == 0:
            measure("delivery freeze-check (snapshot)", dl, ["freeze-check", did])
        else:
            results["delivery freeze-check (snapshot)"] = {"unavailable": "freeze refused in this layout"}
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    meta = {"plugin": plugin.as_posix(), "files": a.files, "repeat": a.repeat, "python": sys.version.split()[0],
            "platform": sys.platform}
    if a.json:
        print(json.dumps({"meta": meta, "results": results}, indent=2))
    else:
        print("plugin %(plugin)s | %(files)d synthetic files | %(repeat)d runs | Python %(python)s on %(platform)s"
              % meta)
        for k, v in results.items():
            if "unavailable" in v:
                print("  %-36s unavailable: %s" % (k, v["unavailable"]))
            else:
                print("  %-36s median %6.3f s   min %6.3f s   (%d runs)" % (k, v["median_s"], v["min_s"], v["runs"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
