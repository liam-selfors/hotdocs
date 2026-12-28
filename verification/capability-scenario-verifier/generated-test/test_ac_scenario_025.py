# hotdocs-criterion: sha256:7c642c8334fcbd9fc8c58a4dcf3692c20a53e5f304e92a7a034092e2f568774c
import json
import os
import signal
import subprocess
import sys
import time
from pathlib import Path

import capability_scenario_verifier


COMMITTED_REL = "verification/capabilities/P-X/generated-test/test_cs_x_001.py"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def running(pid):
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


def module_dir():
    mod_file = Path(capability_scenario_verifier.__file__).resolve()
    if mod_file.name == "__init__.py":
        return str(mod_file.parents[1])
    return str(mod_file.parent)


def build_repo(repo_root, log_path):
    write(
        repo_root / "gen" / "kind-python" / "kind_python.py",
        "import sys\n"
        "\n"
        "\n"
        "def provision(repo_root):\n"
        "    return {\"ok\": True, \"reason\": \"\", \"versions\": {}, \"lockfile_sha256\": None,\n"
        "            \"interpreter\": sys.executable}\n",
    )
    write(
        repo_root / "specs" / "components" / "foo" / "component.md",
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "realizes: [P-X]\n"
        "sealed: false\n"
        "---\n"
        "\n"
        "# Foo\n",
    )
    write(repo_root / "gen" / "foo" / "foo.py", "X = 1\n")
    write(
        repo_root / "specs" / "product" / "x.md",
        "---\n"
        "id: P-X\n"
        "title: X\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "---\n"
        "\n"
        "# X\n"
        "\n"
        "### CS-X-001\n"
        "\n"
        "Covers: P-X\n"
        "Kind: generated-test\n"
        "\n"
        "```gherkin\n"
        "Given a foo\n"
        "When it runs\n"
        "Then it works\n"
        "```\n",
    )
    write(
        repo_root / "gen" / "test-author" / "test_author.py",
        "GATE_VERSION = \"generated_test@3.0.0\"\n"
        "\n"
        "\n"
        "def author_test(bundle, model, seed=0, *, repo_root=None, llm_backend=None):\n"
        "    with open(" + repr(str(log_path)) + ", \"a\") as f:\n"
        "        f.write(str(bundle[\"criterion_id\"]) + \"\\n\")\n"
        "    return {\n"
        "        \"component_id\": bundle.get(\"component_id\", \"comp-foo\"),\n"
        "        \"criterion_id\": bundle[\"criterion_id\"],\n"
        "        \"model\": model,\n"
        "        \"seed\": seed,\n"
        "        \"prompt_version\": \"v1\",\n"
        "        \"cache_hit\": False,\n"
        "        \"file\": {\n"
        "            \"path\": " + repr(COMMITTED_REL) + ",\n"
        "            \"content\": \"def test_x():\\n    assert True\\n\",\n"
        "        },\n"
        "        \"model_call_error\": None,\n"
        "        \"repair_attempts\": 0,\n"
        "        \"probe_findings\": [],\n"
        "    }\n",
    )
    write(
        repo_root / "gen" / "llm-endpoint" / "llm_endpoint.py",
        "def complete(prompt, model, *, backend=None, **params):\n"
        "    return {\"text\": \"pass\", \"model\": model, \"backend\": \"fake\",\n"
        "            \"model_call_error\": None}\n",
    )


def not_contained(monkeypatch, tmp_path):
    empty = tmp_path / "empty"
    empty.mkdir(exist_ok=True)
    path_value = str(empty) + os.pathsep + os.path.dirname(sys.executable)
    monkeypatch.setenv("PATH", path_value)
    monkeypatch.delenv("HOTDOCS_CONTAINED", raising=False)
    monkeypatch.setattr(sys, "platform", "darwin")
    return path_value


def setup_case(tmp_path, monkeypatch):
    repo_root = tmp_path / "repo"
    work = tmp_path / "work"
    work.mkdir()
    repo_root.mkdir()
    log_path = tmp_path / "author.log"
    build_repo(repo_root, log_path)
    path_value = not_contained(monkeypatch, tmp_path)

    gate = capability_scenario_verifier.run_capability_gates("P-X", repo_root, "m")
    report = field(gate, "capability_scenario_report")
    cap = field(report, "P-X")
    results = {field(s, "id"): field(s, "result") for s in field(cap, "scenarios")}
    assert results.get("CS-X-001") == "pass", results
    assert (repo_root / COMMITTED_REL).is_file()
    return repo_root, work, path_value


def start_runner(repo_root, work, path_value):
    src = (
        "import json\n"
        "import os\n"
        "import subprocess\n"
        "import sys\n"
        "from pathlib import Path\n"
        "sys.path.insert(0, " + repr(module_dir()) + ")\n"
        "sys.platform = 'darwin'\n"
        "work = Path(" + repr(str(work)) + ")\n"
        "bystander = subprocess.Popen(['/bin/sleep', '60'])\n"
        "(work / 'bystander.pid.tmp').write_text(str(bystander.pid))\n"
        "os.replace(str(work / 'bystander.pid.tmp'), str(work / 'bystander.pid'))\n"
        "import capability_scenario_verifier\n"
        "\n"
        "def field(value, name):\n"
        "    return value[name] if isinstance(value, dict) else getattr(value, name)\n"
        "\n"
        "out = {'sid': os.getsid(0), 'pgrp': os.getpgrp()}\n"
        "try:\n"
        "    report = capability_scenario_verifier.rerun_capability_scenarios('P-X', Path("
        + repr(str(repo_root)) + "))\n"
        "    cap = field(report, 'P-X')\n"
        "    out['overall'] = field(cap, 'overall')\n"
        "    out['result'] = None\n"
        "    for s in field(cap, 'scenarios'):\n"
        "        if field(s, 'id') == 'CS-X-001':\n"
        "            out['result'] = field(s, 'result')\n"
        "except Exception as exc:\n"
        "    out['error'] = repr(exc)\n"
        "(work / 'result.json.tmp').write_text(json.dumps(out))\n"
        "os.replace(str(work / 'result.json.tmp'), str(work / 'result.json'))\n"
    )
    runner_path = work / "runner.py"
    write(runner_path, src)
    env = dict(os.environ)
    env["PATH"] = path_value
    env.pop("HOTDOCS_CONTAINED", None)
    return subprocess.Popen(
        [sys.executable, str(runner_path)],
        cwd=str(work),
        env=env,
        start_new_session=True,
    )


def read_pid(path, timeout=60):
    deadline = time.time() + timeout
    while time.time() < deadline:
        if path.is_file():
            text = path.read_text().strip()
            if text:
                return int(text)
        time.sleep(0.1)
    raise AssertionError(str(path) + " never appeared")


def cleanup(runner, pids):
    if runner.poll() is None:
        try:
            os.killpg(runner.pid, signal.SIGKILL)
        except (ProcessLookupError, PermissionError):
            pass
        try:
            runner.wait(timeout=10)
        except Exception:
            pass
    for pid in pids:
        if pid:
            try:
                os.kill(pid, signal.SIGKILL)
            except (ProcessLookupError, PermissionError):
                pass


def bystander_pid(work):
    path = work / "bystander.pid"
    if path.is_file():
        text = path.read_text().strip()
        if text:
            return int(text)
    return None


def test_passing_test_runs_in_a_session_of_its_own(tmp_path, monkeypatch):
    repo_root, work, path_value = setup_case(tmp_path, monkeypatch)
    ids_path = work / "ids.txt"
    write(
        repo_root / COMMITTED_REL,
        "import os\n"
        "\n"
        "\n"
        "def test_ids():\n"
        "    with open(" + repr(str(ids_path)) + ", \"w\") as f:\n"
        "        f.write(str(os.getsid(0)) + \" \" + str(os.getpgrp()) + \"\\n\")\n",
    )
    runner = start_runner(repo_root, work, path_value)
    try:
        runner.wait(timeout=300)
        result_path = work / "result.json"
        assert result_path.is_file(), "runner wrote no result.json"
        result = json.loads(result_path.read_text())
        assert "error" not in result, result
        assert result["result"] == "pass", result
        assert ids_path.is_file()
        numbers = [int(n) for n in ids_path.read_text().split()]
        assert len(numbers) == 2
        for n in numbers:
            assert n != result["sid"]
            assert n != result["pgrp"]
        pid = bystander_pid(work)
        assert pid is not None
        assert running(pid)
    finally:
        cleanup(runner, [bystander_pid(work)])


def test_test_killing_its_group_ends_only_its_own_run(tmp_path, monkeypatch):
    repo_root, work, path_value = setup_case(tmp_path, monkeypatch)
    write(
        repo_root / COMMITTED_REL,
        "import os\n"
        "import signal\n"
        "\n"
        "\n"
        "def test_kill():\n"
        "    os.kill(int(\"0\"), signal.SIGKILL)\n"
        "    os.killpg(os.getpgrp(), signal.SIGKILL)\n",
    )
    runner = start_runner(repo_root, work, path_value)
    try:
        runner.wait(timeout=300)
        result_path = work / "result.json"
        assert result_path.is_file(), "runner wrote no result.json"
        result = json.loads(result_path.read_text())
        assert "error" not in result, result
        assert result["result"] == "fail", result
        pid = bystander_pid(work)
        assert pid is not None
        assert running(pid)
    finally:
        cleanup(runner, [bystander_pid(work)])


def test_keyboard_interrupt_ends_run_and_descendants(tmp_path, monkeypatch):
    repo_root, work, path_value = setup_case(tmp_path, monkeypatch)
    child_pid_path = work / "child.pid"
    child_code = (
        "import os, time\n"
        "p = " + repr(str(child_pid_path)) + "\n"
        "open(p + '.tmp', 'w').write(str(os.getpid()))\n"
        "os.replace(p + '.tmp', p)\n"
        "time.sleep(600)\n"
    )
    write(
        repo_root / COMMITTED_REL,
        "import subprocess\n"
        "import sys\n"
        "import time\n"
        "\n"
        "\n"
        "def test_hang():\n"
        "    subprocess.Popen([sys.executable, \"-c\", " + repr(child_code) + "],\n"
        "                     start_new_session=True)\n"
        "    time.sleep(600)\n",
    )
    runner = start_runner(repo_root, work, path_value)
    child_pid = None
    try:
        child_pid = read_pid(child_pid_path, timeout=180)
        os.kill(runner.pid, signal.SIGINT)
        code = runner.wait(timeout=30)
        assert code != 0
        time.sleep(2)
        assert not running(child_pid)
        pid = bystander_pid(work)
        assert pid is not None
        assert running(pid)
    finally:
        cleanup(runner, [bystander_pid(work), child_pid])