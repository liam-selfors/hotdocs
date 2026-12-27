# hotdocs-criterion: sha256:bfcc70ca68ef0be957ee8785e7aa75568de53cd565504aee7bc56a69a9fb2485
import hashlib
import json
import os
import signal
import subprocess
import sys
import time
from pathlib import Path

import verifier_orchestrator


CRITERION_ID = "AC-QUX-001"

BUNDLE = {
    "component_id": "comp-qux",
    "criterion_id": CRITERION_ID,
    "covers": "R-QUX-001",
    "criterion_text": "Given qux\nWhen it runs\nThen it passes",
    "requirement_text": "**R-QUX-001** — Qux MUST behave.",
    "interface": "# Library\n\nQux documents no callables.",
    "glossary": "# Glossary",
    "dependency_interfaces": {},
    "testing": "",
    "fixtures": {},
}


RUNNER_SOURCE = (
    "import json\n"
    "import os\n"
    "import subprocess\n"
    "import sys\n"
    "from pathlib import Path\n"
    "\n"
    "\n"
    "def put(path, text):\n"
    "    part = str(path) + '.part'\n"
    "    with open(part, 'w') as handle:\n"
    "        handle.write(text)\n"
    "    os.replace(part, str(path))\n"
    "\n"
    "\n"
    "tmp = Path(sys.argv[1])\n"
    "repo_root = Path(sys.argv[2])\n"
    "timeout = sys.argv[3]\n"
    "sys.platform = 'darwin'\n"
    "os.environ.pop('HOTDOCS_CONTAINED', None)\n"
    "bystander = subprocess.Popen(['/bin/sleep', '60'])\n"
    "put(tmp / 'bystander.pid', str(bystander.pid))\n"
    "put(tmp / 'runner_ids.json', json.dumps({'pid': os.getpid(), 'sid': os.getsid(0), 'pgrp': os.getpgrp()}))\n"
    "import verifier_orchestrator\n"
    "if timeout != '-':\n"
    "    verifier_orchestrator.DEFAULT_TEST_TIMEOUT = float(timeout)\n"
    "report = verifier_orchestrator.verify('comp-qux', repo_root)\n"
    "data = report.to_dict() if hasattr(report, 'to_dict') else report\n"
    "put(tmp / 'result.json', json.dumps(data, default=str))\n"
)


def header_line():
    keys = ("criterion_text", "requirement_text", "interface", "glossary", "testing")
    text = json.dumps(
        {k: BUNDLE[k] for k in keys},
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
    )
    return "# hotdocs-criterion: sha256:" + hashlib.sha256(text.encode("utf-8")).hexdigest()


def write(path, text):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def build_fixture(repo_root, test_body):
    write(
        repo_root / "specs" / "components" / "qux" / "component.md",
        "---\n"
        "id: comp-qux\n"
        "title: Qux\n"
        "status: draft\n"
        "owners: [team-qux]\n"
        "depends_on: []\n"
        "realizes: [P-QUX]\n"
        "---\n"
        "\n"
        "# Qux\n"
        "\n"
        "## Purpose\n"
        "\n"
        "Qux exists for a verifier test.\n",
    )
    write(
        repo_root / "specs" / "product" / "qux.md",
        "---\n"
        "id: P-QUX\n"
        "title: Qux capability\n"
        "status: draft\n"
        "owners: [team-qux]\n"
        "---\n"
        "\n"
        "# P-QUX\n"
        "\n"
        "The qux capability.\n",
    )
    write(
        repo_root / "specs" / "components" / "qux" / "requirements" / "R-QUX-001.md",
        "# R-QUX-001\n\n**R-QUX-001** — Qux MUST behave.\n",
    )
    write(
        repo_root / "specs" / "components" / "qux" / "acceptance" / "AC-QUX-001.md",
        "# AC-QUX-001\n"
        "\n"
        "Covers: R-QUX-001\n"
        "Kind: generated-test\n"
        "\n"
        "```gherkin\n"
        "Given qux\n"
        "When it runs\n"
        "Then it passes\n"
        "```\n",
    )
    write(
        repo_root / "specs" / "components" / "qux" / "interface" / "library.md",
        "# Library\n\nQux documents no callables.\n",
    )
    write(repo_root / "specs" / "glossary.md", "# Glossary\n")
    write(repo_root / "gen" / "qux" / "qux.py", "")
    write(
        repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        "class PreconditionFailure(Exception):\n"
        "    pass\n"
        "\n"
        "\n"
        "BUNDLE = " + repr(BUNDLE) + "\n"
        "\n"
        "\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    return dict(BUNDLE)\n",
    )
    write(
        repo_root / "gen" / "test-probe" / "test_probe.py",
        "class ProbeReport:\n"
        "    def __init__(self):\n"
        "        self.ok = True\n"
        "        self.findings = []\n"
        "\n"
        "    def to_dict(self):\n"
        "        return {'ok': self.ok, 'findings': list(self.findings)}\n"
        "\n"
        "\n"
        "def probe(test_source, criterion_bundle, module_name, **kwargs):\n"
        "    return ProbeReport()\n",
    )
    write(
        repo_root / "verification" / "qux" / "generated-test" / "test_ac_qux_001.py",
        header_line() + "\n" + test_body,
    )


def alive(pid):
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    out = subprocess.run(
        ["/bin/ps", "-o", "stat=", "-p", str(pid)],
        capture_output=True,
        text=True,
    ).stdout.strip()
    return bool(out) and not out.startswith("Z")


def import_dir():
    mod = Path(os.path.abspath(verifier_orchestrator.__file__))
    return mod.parent.parent if mod.name == "__init__.py" else mod.parent


def start_runner(tmp, repo_root, timeout="-"):
    empty = tmp / "empty-bin"
    empty.mkdir(exist_ok=True)
    runner_path = tmp / "runner.py"
    runner_path.write_text(RUNNER_SOURCE, encoding="utf-8")
    env = dict(os.environ)
    env.pop("HOTDOCS_CONTAINED", None)
    env["PATH"] = str(empty) + os.pathsep + os.path.dirname(sys.executable)
    existing = env.get("PYTHONPATH", "")
    env["PYTHONPATH"] = str(import_dir()) + (os.pathsep + existing if existing else "")
    out = open(tmp / "runner.out", "w")
    err = open(tmp / "runner.err", "w")
    try:
        proc = subprocess.Popen(
            [sys.executable, str(runner_path), str(tmp), str(repo_root), timeout],
            cwd=str(tmp),
            env=env,
            stdout=out,
            stderr=err,
            start_new_session=True,
        )
    finally:
        out.close()
        err.close()
    return proc


def runner_log(tmp):
    parts = []
    for name in ("runner.out", "runner.err"):
        p = tmp / name
        if p.exists():
            parts.append(name + ":\n" + p.read_text(errors="replace")[-4000:])
    return "\n".join(parts)


def read_pid(path):
    return int(Path(path).read_text().strip())


def wait_for(path, proc, seconds):
    deadline = time.time() + seconds
    while time.time() < deadline:
        if Path(path).exists() and Path(path).read_text().strip():
            return True
        if proc.poll() is not None and not Path(path).exists():
            return False
        time.sleep(0.1)
    return Path(path).exists()


def cleanup(tmp, proc, extra_pid_files=()):
    for name in ("bystander.pid",) + tuple(extra_pid_files):
        p = tmp / name
        try:
            pid = read_pid(p)
        except Exception:
            continue
        try:
            os.kill(pid, signal.SIGKILL)
        except Exception:
            pass
    if proc.poll() is None:
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except Exception:
            pass
        try:
            proc.wait(timeout=10)
        except Exception:
            pass


def criterion_of(result):
    for c in result["criteria"]:
        if c["id"] == CRITERION_ID:
            return c
    raise AssertionError("no " + CRITERION_ID + " in " + repr(result["criteria"]))


def test_run_has_its_own_session_and_group(tmp_path):
    tmp = tmp_path
    repo_root = tmp / "repo"
    ids_path = tmp / "ids.txt"
    body = (
        "import os\n"
        "\n"
        "\n"
        "def test_ids():\n"
        "    with open(" + repr(str(ids_path)) + ", 'w') as handle:\n"
        "        handle.write(str(os.getsid(0)) + ' ' + str(os.getpgrp()) + '\\n')\n"
    )
    build_fixture(repo_root, body)
    proc = start_runner(tmp, repo_root)
    try:
        try:
            proc.wait(timeout=600)
        except subprocess.TimeoutExpired:
            raise AssertionError("runner did not finish\n" + runner_log(tmp))
        assert (tmp / "result.json").exists(), runner_log(tmp)
        result = json.loads((tmp / "result.json").read_text())
        c = criterion_of(result)
        assert c["result"] == "pass", repr(c) + "\n" + runner_log(tmp)
        runner_ids = json.loads((tmp / "runner_ids.json").read_text())
        caller = (runner_ids["sid"], runner_ids["pgrp"])
        numbers = [int(n) for n in ids_path.read_text().split()]
        assert len(numbers) == 2, numbers
        for n in numbers:
            assert n not in caller, (numbers, caller)
        assert alive(read_pid(tmp / "bystander.pid"))
    finally:
        cleanup(tmp, proc)


def test_run_killing_its_own_group_fails_without_harming_caller(tmp_path):
    tmp = tmp_path
    repo_root = tmp / "repo"
    body = (
        "import os\n"
        "import signal\n"
        "\n"
        "\n"
        "def test_kill():\n"
        "    os.kill(int(\"0\"), signal.SIGKILL)\n"
        "    os.killpg(os.getpgrp(), signal.SIGKILL)\n"
    )
    build_fixture(repo_root, body)
    proc = start_runner(tmp, repo_root)
    try:
        try:
            proc.wait(timeout=600)
        except subprocess.TimeoutExpired:
            raise AssertionError("runner did not finish\n" + runner_log(tmp))
        assert (tmp / "result.json").exists(), (
            "runner exited " + repr(proc.returncode) + " without result.json\n" + runner_log(tmp)
        )
        result = json.loads((tmp / "result.json").read_text())
        c = criterion_of(result)
        assert c["result"] == "fail", repr(c)
        assert alive(read_pid(tmp / "bystander.pid"))
    finally:
        cleanup(tmp, proc)


def test_interrupt_ends_the_run_and_its_descendants(tmp_path):
    tmp = tmp_path
    repo_root = tmp / "repo"
    child_pid_path = tmp / "child.pid"
    run_pid_path = tmp / "run.pid"
    body = (
        "import os\n"
        "import subprocess\n"
        "import time\n"
        "\n"
        "\n"
        "def put(path, text):\n"
        "    part = path + '.part'\n"
        "    with open(part, 'w') as handle:\n"
        "        handle.write(text)\n"
        "    os.replace(part, path)\n"
        "\n"
        "\n"
        "def test_sleep():\n"
        "    put(" + repr(str(run_pid_path)) + ", str(os.getpid()))\n"
        "    child = subprocess.Popen(['/bin/sleep', '600'], start_new_session=True)\n"
        "    put(" + repr(str(child_pid_path)) + ", str(child.pid))\n"
        "    time.sleep(600)\n"
    )
    build_fixture(repo_root, body)
    proc = start_runner(tmp, repo_root, timeout="300")
    try:
        assert wait_for(child_pid_path, proc, 300), (
            "child.pid never appeared\n" + runner_log(tmp)
        )
        child_pid = read_pid(child_pid_path)
        os.kill(proc.pid, signal.SIGINT)
        try:
            code = proc.wait(timeout=30)
        except subprocess.TimeoutExpired:
            raise AssertionError("runner did not exit within 30 seconds of SIGINT")
        assert code != 0, runner_log(tmp)
        time.sleep(2)
        assert not alive(child_pid), "child " + str(child_pid) + " still running"
        assert alive(read_pid(tmp / "bystander.pid"))
    finally:
        cleanup(tmp, proc, ("child.pid", "run.pid"))