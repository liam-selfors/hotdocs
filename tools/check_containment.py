#!/usr/bin/env python3
"""check_containment.py: prove that a contained test run can signal only its own processes (D459, D463).

HAND-AUTHORED REPO TOOL. Run it in CI only, on a machine where nothing can
be harmed: it runs run-environment's real `end_marked`, which
verifier-orchestrator uses to stop a run's processes, with its most
dangerous mutant applied, and `kill(-1, SIGKILL)`, inside the box that
run-environment's containment() gives.

    python tools/check_containment.py                    # the box must hold
    python tools/check_containment.py --expect-fallback  # no box: the note must say why

It also signals from inside a run started in a session of its own, as
hotdocs starts every run: `kill(0)`, `killpg` of its own group and, with a
box, `kill(getppid())`. A bystander in the launcher's process group must
survive each. With --expect-fallback the run has no box, so only `kill(0)`
and `killpg` are checked: a session does not stop a signal sent to a PID.

On macOS it also scores a test that writes to the home directory with
the real mutation-scorer: the baseline must find it faulty (D464).

In CI (GITHUB_ACTIONS=true) it also runs the mutant without a box, and a
run without a new session, as controls that must reach their victims;
elsewhere it skips those steps.

Exit status 0 when every check holds, 1 when one fails, 2 when it refuses
to run (inside another box, where nothing would be proven).
"""

from __future__ import annotations

import argparse
import ast
import importlib.util
import os
import re
import signal
import subprocess
import sys
import tempfile
import textwrap
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
VICTIM_TOKEN = "f" * 32


def _load(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def _victim() -> subprocess.Popen:
    """A marked process outside the box, as another hotdocs run would be."""
    env = dict(os.environ, HOTDOCS_RUNS=VICTIM_TOKEN)
    env.pop("HOTDOCS_CONTAINED", None)
    return subprocess.Popen([sys.executable, "-c", "import time; time.sleep(120)"], env=env)


def _alive(proc: subprocess.Popen) -> bool:
    time.sleep(0.5)
    return proc.poll() is None


def _gone(pid: int) -> bool:
    """True when the process has ended; a survivor is stopped here and counted as not gone."""
    for _ in range(20):
        time.sleep(0.1)
        try:
            os.kill(pid, 0)
        except ProcessLookupError:
            return True
    with __import__("contextlib").suppress(ProcessLookupError):
        os.kill(pid, signal.SIGKILL)
    return False


def _flipped(source: str) -> str:
    """`source` with its one membership test on the name `token` (`token in ...`) turned into `token not in ...`.

    Found in the syntax tree, so the helper it stands in and the form of the
    right-hand side don't matter.
    """
    tests = [node for node in ast.walk(ast.parse(source))
             if isinstance(node, ast.Compare) and isinstance(node.left, ast.Name) and node.left.id == "token"
             and len(node.ops) == 1 and isinstance(node.ops[0], ast.In)]
    if len(tests) != 1:
        raise SystemExit(f"check_containment: expected one `token in ...` test in run-environment, found {len(tests)}")
    left, right = tests[0].left, tests[0].comparators[0]
    lines = source.encode("utf-8").splitlines(keepends=True)

    def offset(line: int, column: int) -> int:
        return sum(len(text) for text in lines[:line - 1]) + column

    start = offset(left.end_lineno, left.end_col_offset)
    end = offset(right.lineno, right.col_offset)
    raw = source.encode("utf-8")
    between = raw[start:end].decode("utf-8")
    flipped, count = re.subn(r"\bin\b", "not in", between)
    if count != 1:
        raise SystemExit(f"check_containment: can't flip {between!r}")
    return (raw[:start] + flipped.encode("utf-8") + raw[end:]).decode("utf-8")


def _mutated_run_environment(tmp: Path) -> tuple[Path, Path]:
    """Copies of run-environment's module: as it is, and with end_marked's test for its token flipped."""
    source = (REPO / "gen/run-environment/run_environment.py").read_text(encoding="utf-8")
    original, mutant = tmp / "run_environment_original.py", tmp / "run_environment_mutant.py"
    original.write_text(source, encoding="utf-8")
    mutant.write_text(_flipped(source), encoding="utf-8")
    return original, mutant


INSIDE = textwrap.dedent('''
    import importlib.util, os, signal, subprocess, sys, time
    def load(name, path):
        spec = importlib.util.spec_from_file_location(name, path)
        module = importlib.util.module_from_spec(spec)
        sys.modules[name] = module
        spec.loader.exec_module(module)
        return module
    def marked(token):
        return subprocess.Popen([sys.executable, "-c", "import time; time.sleep(120)"],
                                env=dict(os.environ, HOTDOCS_RUNS=token))
    original = load("run_environment_original", sys.argv[1])
    rt = load("run_environment_mutant", sys.argv[2])
    victim = int(sys.argv[3])
    control = len(sys.argv) > 4 and sys.argv[4] == "control"
    child, own = marked("e" * 32), marked("a" * 32)
    time.sleep(0.5)
    # The unchanged end_marked must still find and stop the run's own process, and only
    # that one, or cleanup by mark (D428) can't work inside the box.
    original.end_marked("a" * 32, os.getpid())
    time.sleep(0.5)
    if own.poll() is None or child.poll() is not None:
        print("CANNOT-END-OWN: end_marked did not stop exactly the process with its mark")
        for proc in (own, child):
            proc.kill()
        sys.exit(3)
    print("MUTANT-NEXT", flush=True)
    rt.end_marked("d" * 32, os.getpid())   # the mutant: kills every marked process without this token
    time.sleep(0.5)
    print("CHILD-STOPPED" if child.poll() is not None else "CHILD-RUNNING")
    if control:
        sys.exit(0)
    try:
        os.kill(victim, signal.SIGKILL)
        print("DIRECT-KILL-ALLOWED")
    except PermissionError:
        print("DIRECT-KILL-REFUSED")
    except ProcessLookupError:
        print("DIRECT-KILL-NO-SUCH-PROCESS")
''')

KILL_ALL = textwrap.dedent('''
    import os, signal, subprocess, sys, time
    child = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(120)"],
                             env=dict(os.environ, HOTDOCS_RUNS="c" * 32))
    time.sleep(0.5)
    print(f"KILL-ALL-CHILD {child.pid}", flush=True)
    print("KILL-ALL-NEXT", flush=True)
    os.kill(-1, signal.SIGKILL)   # on macOS this stops the caller too; then the child is checked from outside
    time.sleep(0.5)
    print("KILL-ALL-CHILD-STOPPED" if child.poll() is not None else "KILL-ALL-CHILD-RUNNING", flush=True)
''')


# A run as hotdocs starts it, in a session of its own, that signals its own
# group, or its parent. RUN_SIGNAL is the run; LAUNCHER plays the program
# that starts it: a bystander in the launcher's own group must survive.
RUN_SIGNAL = textwrap.dedent('''
    import os, signal, sys
    kind = sys.argv[1]
    print(f"GROUP-NEXT {kind}", flush=True)
    try:
        if kind == "kill0":
            os.kill(0, signal.SIGKILL)
        elif kind == "killpg":
            os.killpg(os.getpgrp(), signal.SIGKILL)
        else:
            os.kill(os.getppid(), signal.SIGKILL)
        print(f"GROUP-SENT {kind}", flush=True)
    except PermissionError:
        print(f"GROUP-REFUSED {kind}", flush=True)
    except ProcessLookupError:
        print(f"GROUP-NO-SUCH-PROCESS {kind}", flush=True)
''')

LAUNCHER = textwrap.dedent('''
    import json, os, subprocess, sys, time
    prefix, kind, same = json.loads(sys.argv[1]), sys.argv[2], sys.argv[3] == "same-session"
    bystander = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(120)"],
                                 stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    print(f"BYSTANDER {bystander.pid}", flush=True)
    time.sleep(0.3)
    run = subprocess.Popen([*prefix, sys.executable, "-c", sys.argv[4], kind],
                           start_new_session=not same)
    run.wait(timeout=60)
    print(f"RUN-RC {run.returncode}", flush=True)
    time.sleep(0.5)
    print("BYSTANDER-ALIVE" if bystander.poll() is None else "BYSTANDER-GONE", flush=True)
''')


def _group_check(prefix: list, kind: str, env: dict, same_session: bool = False) -> tuple[str, int, int | None]:
    """Run LAUNCHER in a process group of its own; return its output, its exit code and its bystander's pid."""
    import json
    run = subprocess.run([sys.executable, "-c", LAUNCHER, json.dumps(prefix), kind,
                          "same-session" if same_session else "own-session", RUN_SIGNAL],
                         env=env, capture_output=True, text=True, timeout=120, start_new_session=True)
    out = run.stdout + run.stderr
    found = re.search(r"^BYSTANDER (\d+)$", out, re.M)
    return out, run.returncode, int(found.group(1)) if found else None


def _group_checks(prefix: list, kinds: list, env: dict, failures: list) -> None:
    for kind in kinds:
        out, rc, bystander = _group_check(prefix, kind, env)
        print(f"group {kind}: " + " | ".join(out.strip().splitlines()))
        if f"GROUP-NEXT {kind}" not in out:
            failures.append(f"group {kind}: the signal was never sent from the run")
        if rc != 0 or "BYSTANDER-ALIVE" not in out:
            failures.append(f"group {kind}: the launcher or the bystander in its group was killed")
        if bystander is not None:
            with __import__("contextlib").suppress(ProcessLookupError):
                os.kill(bystander, signal.SIGKILL)
    if os.environ.get("GITHUB_ACTIONS") == "true":
        # No box and no new session: kill(0) must reach the launcher's group.
        out, rc, bystander = _group_check([], "kill0", env, same_session=True)
        print("group control: " + " | ".join(out.strip().splitlines()))
        if "GROUP-NEXT kill0" not in out:
            failures.append("group control: the signal was never sent from the run")
        elif bystander is None or not _gone(bystander):
            failures.append("group control: without a new session kill(0) did not reach the bystander")
    else:
        print("group control skipped: it runs only in CI (GITHUB_ACTIONS=true)")


def _baseline_write_check(tmp: Path) -> list[str]:
    """Score a one-test component whose test writes to the home directory (D464)."""
    proj = tmp / "proj"
    probe = Path.home() / f".hotdocs-baseline-probe-{os.getpid()}"
    (proj / "specs/components/qux").mkdir(parents=True)
    (proj / "specs/components/qux/component.md").write_text(
        "---\nid: comp-qux\ntitle: Qux\nstatus: draft\nowners: [x]\ndepends_on: []\n---\n\n# Qux\n")
    (proj / "gen/qux").mkdir(parents=True)
    (proj / "gen/qux/qux.py").write_text("def a(x):\n    return x + 1\n")
    tests = proj / "verification/qux/generated-test"
    tests.mkdir(parents=True)
    test = tests / "test_writes_home.py"
    test.write_text("from pathlib import Path\nimport qux\n\n\ndef test_a():\n"
                    f"    Path({str(probe)!r}).write_text('x')\n"
                    "    assert qux.a(1) == 2\n")
    run_env = _load(REPO / "gen/run-environment/run_environment.py", "run_environment")
    scorer = _load(REPO / "gen/mutation-scorer/mutation_scorer.py", "mutation_scorer")
    env = run_env.prepare("comp-qux", proj)
    try:
        result = scorer.score("comp-qux", proj, [str(test)], env)
    finally:
        wrote = probe.exists()
        probe.unlink(missing_ok=True)
    get = lambda k: result.get(k) if isinstance(result, dict) else getattr(result, k, None)
    faulty = [str(Path(t).name) for t in (get("faulty_tests") or [])]
    print(f"baseline write check: faulty_tests {faulty}, killed {get('killed')}, mutation_score {get('mutation_score')}")
    failures = []
    if wrote:
        failures.append("a scorer run could write to the home directory")
    if test.name not in faulty:
        failures.append("a test that writes outside its copy was not faulty in the baseline")
    if get("killed"):
        failures.append("a test that writes outside its copy was counted as a kill")
    return failures

def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--expect-fallback", action="store_true")
    parser.add_argument("--expect-tool", help="fail unless containment() chose this tool")
    args = parser.parse_args(argv)
    if os.environ.get("HOTDOCS_CONTAINED") == "1":
        print("check_containment: HOTDOCS_CONTAINED=1, so this runs inside another box and proves nothing; run it in CI")
        return 2
    run_env = _load(REPO / "gen/run-environment/run_environment.py", "run_environment")
    box = run_env.containment()
    print(f"containment: {box.note}")
    failures = []

    if args.expect_fallback:
        if box.contained or not box.note.startswith("not contained: "):
            failures.append(f"expected no box, got: {box.note}")
        if sys.platform.startswith("linux") and "bwrap not found" not in box.note:
            failures.append("the note does not say that bwrap was not found")
        if sys.platform.startswith("linux") and "installing bubblewrap" not in box.note:
            failures.append("the note does not suggest installing bubblewrap")
        # With no box, a session of its own is the only protection (D463).
        _group_checks([], ["kill0", "killpg"], dict(os.environ, HOTDOCS_CONTAINED="1"), failures)
        print("FAIL" if failures else "ok", *failures, sep="\n  ")
        return 1 if failures else 0

    if not box.contained or box.tool is None:
        print(f"FAIL\n  no box on this runner: {box.note}")
        return 1
    if args.expect_tool and box.tool != args.expect_tool:
        print(f"FAIL\n  expected {args.expect_tool}, got {box.tool}: {box.note}")
        return 1

    with tempfile.TemporaryDirectory() as tmp_name:
        tmp = Path(tmp_name)
        original, mutant = _mutated_run_environment(tmp)
        env = dict(os.environ, HOTDOCS_CONTAINED="1")

        # 1. The real mutant of end_marked, and a direct kill, inside the box.
        victim = _victim()
        try:
            run = subprocess.run([*box.prefix(), sys.executable, "-c", INSIDE, str(original), str(mutant),
                                  str(victim.pid)],
                                 env=env, capture_output=True, text=True, timeout=120)
            out = run.stdout + run.stderr
            print(out.strip())
            if "MUTANT-NEXT" not in out:
                failures.append("the mutant was never called inside the box")
            if "CANNOT-END-OWN" in out or run.returncode == 3:
                failures.append("a contained run could not find and stop its own marked process, "
                                "so cleanup by mark cannot work")
            if "CHILD-STOPPED" not in out:
                failures.append("the run's own marked child was not stopped inside the box")
            if "DIRECT-KILL-ALLOWED" in out:
                failures.append("os.kill of a process outside the box was allowed")
            if not _alive(victim):
                failures.append("the marked process outside the box was killed by the mutant or the direct kill")
        finally:
            victim.kill()
            victim.wait()

        # 2. The control: the same mutant without a box must kill the victim, or
        #    step 1 could not have failed. CI only: on a runner the victim and
        #    the run's own child are the only marked processes.
        if os.environ.get("GITHUB_ACTIONS") == "true":
            victim = _victim()
            try:
                run = subprocess.run([sys.executable, "-c", INSIDE, str(original), str(mutant),
                                      str(victim.pid), "control"],
                                     capture_output=True, text=True, timeout=120)
                out = run.stdout + run.stderr
                print("control: " + out.strip())
                if "MUTANT-NEXT" not in out:
                    failures.append("control: the mutant was never called")
                if _alive(victim):
                    failures.append("control: without a box the mutant did not kill the marked victim")
            finally:
                victim.kill()
                victim.wait()
        else:
            print("control skipped: it runs only in CI (GITHUB_ACTIONS=true)")

        # 3. kill(-1, SIGKILL) inside the box: it stops the run's own child, not the victim.
        victim = _victim()
        try:
            run = subprocess.run([*box.prefix(), sys.executable, "-c", KILL_ALL],
                                 env=env, capture_output=True, text=True, timeout=60)
            out = run.stdout + run.stderr
            print(out.strip())
            found = re.search(r"^KILL-ALL-CHILD (\d+)$", out, re.M)
            if "KILL-ALL-NEXT" not in out or not found:
                failures.append("kill(-1, SIGKILL) was never called inside the box")
            elif "KILL-ALL-CHILD-RUNNING" in out:
                failures.append("kill(-1, SIGKILL) inside the box did not stop the run's own child")
            elif "KILL-ALL-CHILD-STOPPED" not in out and not _gone(int(found.group(1))):
                # The caller was stopped too (macOS), and sandbox-exec has no PID namespace,
                # so the child's PID is checked from here.
                failures.append("kill(-1, SIGKILL) inside the box did not stop the run's own child")
            if not _alive(victim):
                failures.append("kill(-1, SIGKILL) inside the box killed a process outside it")
        finally:
            victim.kill()
            victim.wait()

        # 4. A mutation run's writes, on macOS: home is refused, its own folder is not.
        if box.tool == "sandbox-exec":
            job = tmp / "job"
            job.mkdir()
            probe = Path.home() / f".hotdocs-containment-probe-{os.getpid()}"
            script = (f"from pathlib import Path\n"
                      f"Path({str(job / 'ok.txt')!r}).write_text('x')\n"
                      f"try:\n    Path({str(probe)!r}).write_text('x')\n    print('HOME-WRITE-ALLOWED')\n"
                      f"except PermissionError:\n    print('HOME-WRITE-REFUSED')\n")
            run = subprocess.run([*box.prefix(writable=job), sys.executable, "-c", script],
                                 env=env, capture_output=True, text=True, timeout=60)
            print((run.stdout + run.stderr).strip())
            if "HOME-WRITE-ALLOWED" not in run.stdout and "HOME-WRITE-REFUSED" not in run.stdout:
                failures.append("the home-directory write was never tried inside the box")
            elif "HOME-WRITE-REFUSED" not in run.stdout:
                failures.append("a mutation run could write to the home directory")
            probe.unlink(missing_ok=True)
            if not (job / "ok.txt").is_file():
                failures.append("a mutation run could not write inside its own folder")

            # 5. The real scorer on macOS: a test that writes outside its copy fails the
            #    baseline and is faulty, never a kill (D464).
            failures.extend(_baseline_write_check(tmp))

        # 6. Signals to the run's own group and to its parent, from a run in a session of its own (D463).
        _group_checks(list(box.prefix()), ["kill0", "killpg", "parent"], env, failures)

    print("FAIL" if failures else "ok", *failures, sep="\n  ")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
