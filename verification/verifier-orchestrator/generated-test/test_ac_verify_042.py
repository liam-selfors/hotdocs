# hotdocs-criterion: sha256:9b7db67bd2db7732818c06c03f6f57710764ce04a055bdef3112ba10fedb60da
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
CACHED_NAME = "test_ac_qux_001.py"

BUNDLE = {
    "component_id": "comp-qux",
    "criterion_id": CRITERION_ID,
    "covers": "R-QUX-001",
    "criterion_text": "Given qux exists\nWhen the test runs\nThen it passes",
    "requirement_text": "R-QUX-001: Qux MUST behave.",
    "interface": "Qux has no callables.",
    "glossary": "Qux glossary.",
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
    "tmp = Path(sys.argv[1])\n"
    "repo_root = Path(sys.argv[2])\n"
    "timeout = sys.argv[3]\n"
    "\n"
    "bystander = subprocess.Popen(['sleep', '60'])\n"
    "pid_tmp = tmp / 'bystander.pid.tmp'\n"
    "pid_tmp.write_text(str(bystander.pid))\n"
    "os.replace(str(pid_tmp), str(tmp / 'bystander.pid'))\n"
    "\n"
    "empty = tmp / 'emptybin'\n"
    "empty.mkdir(exist_ok=True)\n"
    "os.environ['PATH'] = str(empty) + os.pathsep + os.path.dirname(sys.executable)\n"
    "os.environ.pop('HOTDOCS_CONTAINED', None)\n"
    "sys.platform = 'darwin'\n"
    "\n"
    "import verifier_orchestrator\n"
    "if timeout:\n"
    "    verifier_orchestrator.DEFAULT_TEST_TIMEOUT = float(timeout)\n"
    "\n"
    "def test_author(bundle):\n"
    "    with open(str(tmp / 'author.log'), 'a') as f:\n"
    "        f.write('called\\n')\n"
    "    return {'model': 'stand-in', 'seed': 0, 'prompt_version': 'v0',\n"
    "            'cache_hit': False,\n"
    "            'model_call_error': {'category': 'test', 'message': 'stand-in'},\n"
    "            'file': None}\n"
    "\n"
    "report = verifier_orchestrator.verify('comp-qux', repo_root, test_author=test_author)\n"
    "data = report.to_dict() if hasattr(report, 'to_dict') else report\n"
    "result = {'sid': os.getsid(0), 'pgrp': os.getpgrp(), 'report': data}\n"
    "out_tmp = tmp / 'result.json.tmp'\n"
    "out_tmp.write_text(json.dumps(result, default=str))\n"
    "os.replace(str(out_tmp), str(tmp / 'result.json'))\n"
)


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def header_line():
    keys = ("criterion_text", "requirement_text", "interface", "glossary", "testing")
    payload = json.dumps(
        {k: BUNDLE[k] for k in keys},
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
    )
    return "# hotdocs-criterion: sha256:" + hashlib.sha256(payload.encode("utf-8")).hexdigest()


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def build_fixture(tmp, cached_body):
    repo_root = tmp / "repo"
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
        "A fixture component.\n",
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
        "Given qux exists\n"
        "When the test runs\n"
        "Then it passes\n"
        "```\n",
    )
    write(
        repo_root / "specs" / "components" / "qux" / "interface" / "library.md",
        "# Library\n\nQux has no callables.\n",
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
        "Qux capability.\n",
    )
    write(repo_root / "specs" / "glossary.md", "# Glossary\n\nQux glossary.\n")
    write(repo_root / "gen" / "qux" / "qux.py", "")
    write(
        repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        "BUNDLE = " + repr(BUNDLE) + "\n"
        "\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    return dict(BUNDLE)\n",
    )
    write(
        repo_root / "gen" / "test-probe" / "test_probe.py",
        "class _Report:\n"
        "    def __init__(self):\n"
        "        self.ok = True\n"
        "        self.findings = []\n"
        "\n"
        "    def to_dict(self):\n"
        "        return {'ok': True, 'findings': []}\n"
        "\n"
        "\n"
        "def probe(test_source, criterion_bundle, module_name, **kwargs):\n"
        "    return _Report()\n",
    )
    write(
        repo_root / "verification" / "qux" / "generated-test" / CACHED_NAME,
        header_line() + "\n" + cached_body,
    )
    return repo_root


def import_dir():
    mod_file = Path(verifier_orchestrator.__file__).resolve()
    if mod_file.name == "__init__.py":
        return mod_file.parents[1]
    return mod_file.parent


def start_runner(tmp, repo_root, timeout=""):
    runner_path = tmp / "runner.py"
    runner_path.write_text(RUNNER_SOURCE)
    env = dict(os.environ)
    entries = [str(import_dir())] + [p for p in sys.path if p]
    env["PYTHONPATH"] = os.pathsep.join(entries)
    env.pop("HOTDOCS_CONTAINED", None)
    out = open(str(tmp / "runner.out"), "w")
    err = open(str(tmp / "runner.err"), "w")
    proc = subprocess.Popen(
        [sys.executable, str(runner_path), str(tmp), str(repo_root), timeout],
        cwd=str(tmp),
        env=env,
        stdout=out,
        stderr=err,
        start_new_session=True,
    )
    out.close()
    err.close()
    return proc


def wait_for(path, seconds, proc):
    """Wait until path exists; give up early once proc has exited."""
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        if path.exists():
            return True
        if proc.poll() is not None:
            time.sleep(0.2)
            return path.exists()
        time.sleep(0.1)
    return path.exists()


def process_running(pid):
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


def kill_quietly(pid):
    try:
        os.kill(pid, signal.SIGKILL)
    except (ProcessLookupError, PermissionError, OSError):
        pass


def cleanup(tmp, runner):
    if runner.poll() is None:
        try:
            os.killpg(runner.pid, signal.SIGKILL)
        except (ProcessLookupError, PermissionError, OSError):
            pass
        try:
            runner.wait(timeout=10)
        except subprocess.TimeoutExpired:
            pass
    for name in ("bystander.pid", "child.pid"):
        p = tmp / name
        if p.exists():
            text = p.read_text().strip()
            if text.isdigit():
                kill_quietly(int(text))


def runner_diagnostics(tmp):
    parts = []
    for name in ("runner.out", "runner.err"):
        p = tmp / name
        if p.exists():
            parts.append(name + ":\n" + p.read_text()[-4000:])
    return "\n".join(parts)


def read_bystander(tmp, runner):
    assert wait_for(tmp / "bystander.pid", 30, runner), "runner never wrote bystander.pid\n" + runner_diagnostics(tmp)
    return int((tmp / "bystander.pid").read_text().strip())


def criterion_of(result):
    report = result["report"]
    criteria = field(report, "criteria")
    matches = [c for c in criteria if field(c, "id") == CRITERION_ID]
    assert len(matches) == 1, criteria
    return matches[0]


def test_run_has_its_own_session_and_group(tmp_path):
    tmp = tmp_path
    ids_path = tmp / "ids.txt"
    body = (
        "import os\n"
        "\n"
        "\n"
        "def test_ids():\n"
        "    with open(" + repr(str(ids_path)) + ", 'w') as f:\n"
        "        f.write(str(os.getsid(0)) + '\\n' + str(os.getpgrp()) + '\\n')\n"
    )
    repo_root = build_fixture(tmp, body)
    runner = start_runner(tmp, repo_root)
    try:
        bystander = read_bystander(tmp, runner)
        runner.wait(timeout=900)
        assert (tmp / "result.json").exists(), "runner wrote no result.json\n" + runner_diagnostics(tmp)
        result = json.loads((tmp / "result.json").read_text())
        criterion = criterion_of(result)
        assert field(criterion, "result") == "pass", criterion
        assert ids_path.exists(), "cached test wrote no ids.txt"
        numbers = [int(x) for x in ids_path.read_text().split()]
        assert len(numbers) == 2, numbers
        calling = {int(result["sid"]), int(result["pgrp"])}
        for n in numbers:
            assert n not in calling, (numbers, calling)
        assert process_running(bystander), "bystander is not running"
    finally:
        cleanup(tmp, runner)


def test_signalling_own_group_ends_only_the_run(tmp_path):
    tmp = tmp_path
    body = (
        "import os\n"
        "import signal\n"
        "\n"
        "\n"
        "def test_kill():\n"
        "    os.kill(int(\"0\"), signal.SIGKILL)\n"
        "    os.killpg(os.getpgrp(), signal.SIGKILL)\n"
    )
    repo_root = build_fixture(tmp, body)
    runner = start_runner(tmp, repo_root)
    try:
        bystander = read_bystander(tmp, runner)
        runner.wait(timeout=900)
        assert (tmp / "result.json").exists(), "runner wrote no result.json\n" + runner_diagnostics(tmp)
        result = json.loads((tmp / "result.json").read_text())
        criterion = criterion_of(result)
        assert field(criterion, "result") == "fail", criterion
        assert process_running(bystander), "bystander is not running"
    finally:
        cleanup(tmp, runner)


def test_keyboard_interrupt_ends_the_run_and_its_descendants(tmp_path):
    tmp = tmp_path
    child_pid_path = tmp / "child.pid"
    child_code = (
        "import os, time\n"
        "p = " + repr(str(child_pid_path)) + "\n"
        "open(p + '.tmp', 'w').write(str(os.getpid()))\n"
        "os.replace(p + '.tmp', p)\n"
        "time.sleep(600)\n"
    )
    body = (
        "import subprocess\n"
        "import sys\n"
        "import time\n"
        "\n"
        "\n"
        "def test_sleep():\n"
        "    subprocess.Popen([sys.executable, '-c', " + repr(child_code) + "], start_new_session=True)\n"
        "    time.sleep(600)\n"
    )
    repo_root = build_fixture(tmp, body)
    runner = start_runner(tmp, repo_root, "300")
    try:
        bystander = read_bystander(tmp, runner)
        assert wait_for(child_pid_path, 300, runner), (
            "child.pid never appeared (runner exit code " + repr(runner.poll()) + ")\n"
            + runner_diagnostics(tmp)
        )
        child_pid = int(child_pid_path.read_text().strip())
        assert runner.poll() is None, "runner exited before SIGINT\n" + runner_diagnostics(tmp)
        os.kill(runner.pid, signal.SIGINT)
        try:
            code = runner.wait(timeout=30)
        except subprocess.TimeoutExpired:
            raise AssertionError("runner did not exit within 30 seconds of SIGINT")
        assert code != 0, code
        time.sleep(2)
        assert not process_running(child_pid), "child " + str(child_pid) + " is still running"
        assert process_running(bystander), "bystander is not running"
    finally:
        cleanup(tmp, runner)