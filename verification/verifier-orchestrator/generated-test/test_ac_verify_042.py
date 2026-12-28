# hotdocs-criterion: sha256:3d21d6ac1e082f65242a1f373d7cd9cd291dc5ec93705f0e29a9addce1a04d59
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
TEST_FILE_NAME = "test_ac_qux_001.py"

BUNDLE_TEXT = {
    "criterion_text": "Given a qux When verify runs Then it passes",
    "requirement_text": "R-QUX-001: Qux MUST behave.",
    "interface": "# Library\n\nThe module qux defines nothing callable.",
    "glossary": "# Glossary\n\nNothing here.",
    "testing": "",
}


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def header_line():
    text = json.dumps(
        {k: BUNDLE_TEXT[k] for k in ("criterion_text", "requirement_text", "interface", "glossary", "testing")},
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
    )
    return "# hotdocs-criterion: sha256:" + hashlib.sha256(text.encode("utf-8")).hexdigest()


def module_dir():
    path = Path(verifier_orchestrator.__file__).resolve()
    if path.name == "__init__.py":
        return path.parents[1]
    return path.parent


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


ASSEMBLER_TAIL = (
    "\n"
    "def assemble_criterion(component_id, criterion_id, repo_root):\n"
    "    bundle = {\n"
    "        'component_id': component_id,\n"
    "        'criterion_id': criterion_id,\n"
    "        'covers': 'R-QUX-001',\n"
    "        'dependency_interfaces': {},\n"
    "        'fixtures': {},\n"
    "    }\n"
    "    bundle.update(FIELDS)\n"
    "    return bundle\n"
)

PROBE_SOURCE = (
    "class _Report:\n"
    "    def __init__(self):\n"
    "        self.ok = True\n"
    "        self.findings = []\n"
    "\n"
    "    def to_dict(self):\n"
    "        return {'ok': self.ok, 'findings': list(self.findings)}\n"
    "\n"
    "\n"
    "def probe(test_source, criterion_bundle, module_name, **kwargs):\n"
    "    return _Report()\n"
)

RUNNER_SOURCE = (
    "import json\n"
    "import os\n"
    "import subprocess\n"
    "import sys\n"
    "from pathlib import Path\n"
    "\n"
    "tmp = Path(sys.argv[1])\n"
    "repo_root = Path(sys.argv[2])\n"
    "module_dir = sys.argv[3]\n"
    "empty_dir = sys.argv[4]\n"
    "timeout = sys.argv[5] if len(sys.argv) > 5 else ''\n"
    "\n"
    "bystander = subprocess.Popen(['/bin/sleep', '60'])\n"
    "(tmp / 'bystander.pid').write_text(str(bystander.pid))\n"
    "\n"
    "os.environ['PATH'] = empty_dir + os.pathsep + os.path.dirname(sys.executable)\n"
    "os.environ.pop('HOTDOCS_CONTAINED', None)\n"
    "sys.platform = 'darwin'\n"
    "sys.path.insert(0, module_dir)\n"
    "import verifier_orchestrator\n"
    "\n"
    "if timeout:\n"
    "    verifier_orchestrator.DEFAULT_TEST_TIMEOUT = float(timeout)\n"
    "\n"
    "\n"
    "def field(value, name):\n"
    "    return value[name] if isinstance(value, dict) else getattr(value, name)\n"
    "\n"
    "\n"
    "def author(bundle):\n"
    "    with open(str(tmp / 'author.log'), 'a') as f:\n"
    "        f.write('called' + chr(10))\n"
    "    return {\n"
    "        'model': 'stand-in',\n"
    "        'seed': 0,\n"
    "        'prompt_version': 'v0',\n"
    "        'cache_hit': False,\n"
    "        'model_call_error': {'category': 'model', 'message': 'test_author was not expected'},\n"
    "        'file': None,\n"
    "    }\n"
    "\n"
    "\n"
    "report = verifier_orchestrator.verify('comp-qux', repo_root, test_author=author, mutate=False)\n"
    "criteria = []\n"
    "for c in field(report, 'criteria'):\n"
    "    entry = {'id': field(c, 'id'), 'result': field(c, 'result')}\n"
    "    criteria.append(entry)\n"
    "result = {'sid': os.getsid(0), 'pgrp': os.getpgrp(), 'criteria': criteria}\n"
    "(tmp / 'result.json').write_text(json.dumps(result))\n"
)


def build_fixture(tmp, test_body):
    repo = tmp / "repo"
    write(
        repo / "specs" / "components" / "qux" / "component.md",
        "---\n"
        "id: comp-qux\n"
        "title: Qux\n"
        "status: draft\n"
        "owners: [team]\n"
        "depends_on: []\n"
        "realizes: [P-QUX]\n"
        "---\n"
        "\n"
        "# Qux\n"
        "\n"
        "## Purpose\n"
        "\n"
        "A fixture component.\n",
    )
    write(
        repo / "specs" / "product" / "qux.md",
        "---\n"
        "id: P-QUX\n"
        "title: Qux capability\n"
        "status: draft\n"
        "owners: [team]\n"
        "---\n"
        "\n"
        "# Qux capability\n"
        "\n"
        "Qux exists.\n",
    )
    write(
        repo / "specs" / "components" / "qux" / "requirements" / "R-QUX-001.md",
        "# R-QUX-001\n\n**R-QUX-001** — Qux MUST behave.\n",
    )
    write(
        repo / "specs" / "components" / "qux" / "interface" / "library.md",
        "# Library\n\nThe module qux defines nothing callable.\n",
    )
    write(
        repo / "specs" / "components" / "qux" / "acceptance" / (CRITERION_ID + ".md"),
        "# " + CRITERION_ID + "\n"
        "\n"
        "Covers: R-QUX-001\n"
        "Kind: generated-test\n"
        "\n"
        "```gherkin\n"
        "Given a qux\n"
        "When verify runs\n"
        "Then it passes\n"
        "```\n",
    )
    write(repo / "specs" / "glossary.md", "# Glossary\n\nNothing here.\n")
    write(repo / "gen" / "qux" / "qux.py", "")
    write(
        repo / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        "FIELDS = " + repr(BUNDLE_TEXT) + "\n" + ASSEMBLER_TAIL,
    )
    write(repo / "gen" / "test-probe" / "test_probe.py", PROBE_SOURCE)
    write(
        repo / "verification" / "qux" / "generated-test" / TEST_FILE_NAME,
        header_line() + "\n" + test_body,
    )
    return repo


def start_runner(tmp, repo, timeout=None):
    runner = tmp / "runner.py"
    runner.write_text(RUNNER_SOURCE, encoding="utf-8")
    empty = tmp / "empty"
    empty.mkdir(exist_ok=True)
    args = [sys.executable, str(runner), str(tmp), str(repo), str(module_dir()), str(empty)]
    if timeout is not None:
        args.append(str(timeout))
    out = open(str(tmp / "runner.out"), "w")
    try:
        proc = subprocess.Popen(
            args,
            cwd=str(repo),
            stdout=out,
            stderr=subprocess.STDOUT,
            start_new_session=True,
        )
    finally:
        out.close()
    return proc


def runner_output(tmp):
    path = tmp / "runner.out"
    return path.read_text(errors="replace") if path.exists() else ""


def is_running(pid):
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    try:
        r = subprocess.run(["/bin/ps", "-o", "stat=", "-p", str(pid)], capture_output=True, text=True)
    except OSError:
        return True
    stat = r.stdout.strip()
    if r.returncode == 0 and stat:
        return not stat.startswith("Z")
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def read_pid(path):
    try:
        text = path.read_text().strip()
    except OSError:
        return None
    return int(text) if text else None


def cleanup(proc, tmp):
    try:
        os.killpg(proc.pid, signal.SIGKILL)
    except OSError:
        pass
    try:
        proc.wait(timeout=10)
    except Exception:
        pass
    for name in ("bystander.pid", "child.pid"):
        pid = read_pid(tmp / name)
        if pid:
            try:
                os.kill(pid, signal.SIGKILL)
            except OSError:
                pass


def criterion_result(result):
    for c in result["criteria"]:
        if c["id"] == CRITERION_ID:
            return c["result"]
    raise AssertionError("no " + CRITERION_ID + " in " + repr(result["criteria"]))


def test_ac_verify_042_run_has_its_own_session(tmp_path):
    ids = tmp_path / "ids.txt"
    body = (
        "import os\n"
        "\n"
        "\n"
        "def test_ids():\n"
        "    with open(" + repr(str(ids)) + ", 'w') as f:\n"
        "        f.write(str(os.getsid(0)) + chr(10) + str(os.getpgrp()) + chr(10))\n"
    )
    repo = build_fixture(tmp_path, body)
    proc = start_runner(tmp_path, repo)
    try:
        proc.wait(timeout=600)
        assert (tmp_path / "result.json").exists(), runner_output(tmp_path)
        result = json.loads((tmp_path / "result.json").read_text())
        assert criterion_result(result) == "pass", runner_output(tmp_path)
        numbers = [int(x) for x in ids.read_text().split()]
        assert len(numbers) == 2
        for n in numbers:
            assert n != result["sid"]
            assert n != result["pgrp"]
        bystander = read_pid(tmp_path / "bystander.pid")
        assert bystander is not None
        assert is_running(bystander)
    finally:
        cleanup(proc, tmp_path)


def test_ac_verify_042_killing_own_group_spares_caller(tmp_path):
    body = (
        "import os\n"
        "import signal\n"
        "\n"
        "\n"
        "def test_kill():\n"
        "    os.kill(int('0'), signal.SIGKILL)\n"
        "    os.killpg(os.getpgrp(), signal.SIGKILL)\n"
    )
    repo = build_fixture(tmp_path, body)
    proc = start_runner(tmp_path, repo)
    try:
        proc.wait(timeout=600)
        assert (tmp_path / "result.json").exists(), runner_output(tmp_path)
        result = json.loads((tmp_path / "result.json").read_text())
        assert criterion_result(result) == "fail", runner_output(tmp_path)
        bystander = read_pid(tmp_path / "bystander.pid")
        assert bystander is not None
        assert is_running(bystander)
    finally:
        cleanup(proc, tmp_path)


def test_ac_verify_042_sigint_ends_run_and_descendants(tmp_path):
    child_pid_path = tmp_path / "child.pid"
    body = (
        "import os\n"
        "import subprocess\n"
        "import sys\n"
        "import time\n"
        "\n"
        "\n"
        "def test_hang():\n"
        "    child = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(600)'], start_new_session=True)\n"
        "    partial = " + repr(str(child_pid_path) + ".tmp") + "\n"
        "    with open(partial, 'w') as f:\n"
        "        f.write(str(child.pid))\n"
        "    os.replace(partial, " + repr(str(child_pid_path)) + ")\n"
        "    time.sleep(600)\n"
    )
    repo = build_fixture(tmp_path, body)
    proc = start_runner(tmp_path, repo, timeout=300)
    try:
        deadline = time.monotonic() + 120
        child = None
        while time.monotonic() < deadline:
            child = read_pid(child_pid_path)
            if child:
                break
            assert proc.poll() is None, "runner ended before child.pid existed: " + runner_output(tmp_path)
            time.sleep(0.1)
        assert child, "child.pid never appeared: " + runner_output(tmp_path)

        os.kill(proc.pid, signal.SIGINT)
        try:
            code = proc.wait(timeout=30)
        except subprocess.TimeoutExpired:
            raise AssertionError("runner did not exit within 30 seconds of SIGINT")
        assert code != 0, runner_output(tmp_path)

        time.sleep(2)
        assert not is_running(child), "child " + str(child) + " still running"
        bystander = read_pid(tmp_path / "bystander.pid")
        assert bystander is not None
        assert is_running(bystander)
    finally:
        cleanup(proc, tmp_path)