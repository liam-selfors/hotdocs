# hotdocs-criterion: sha256:ec74e0da289538199ddcfc5b193ca04d5287339d9134c4b60b27e5e861d087f1
import hashlib
import json
import os
import signal
import subprocess
import time
import uuid
from pathlib import Path

import verifier_orchestrator


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def bundle_for():
    return {
        "component_id": "comp-qux",
        "criterion_id": "AC-QUX-001",
        "covers": "R-QUX-001",
        "criterion_text": "Given a qux\nWhen it runs\nThen it is stopped",
        "requirement_text": "R-QUX-001 Qux MUST be stopped.",
        "interface": "# Library\n\nNo callables.",
        "glossary": "# Glossary",
        "dependency_interfaces": {},
        "testing": "",
        "fixtures": {},
    }


def header_for(bundle):
    subset = {k: bundle[k] for k in ("criterion_text", "requirement_text", "interface", "glossary", "testing")}
    text = json.dumps(subset, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return "# hotdocs-criterion: sha256:" + hashlib.sha256(text.encode("utf-8")).hexdigest()


CHILD_SOURCE = (
    "import os, sys, time\n"
    "tmp = sys.argv[1] + '.tmp'\n"
    "with open(tmp, 'w') as f:\n"
    "    f.write(str(os.getpid()))\n"
    "os.replace(tmp, sys.argv[1])\n"
    "time.sleep(600)\n"
)


def cached_test_source(header, pid_file, token):
    return (
        header + "\n"
        "import os\n"
        "import subprocess\n"
        "import sys\n"
        "import time\n"
        "\n"
        "PID_FILE = " + repr(str(pid_file)) + "\n"
        "TOKEN = " + repr(token) + "\n"
        "CHILD = " + repr(CHILD_SOURCE) + "\n"
        "\n"
        "\n"
        "def test_sleeps_with_child():\n"
        "    subprocess.Popen([sys.executable, '-c', CHILD, PID_FILE, TOKEN], start_new_session=True)\n"
        "    deadline = time.time() + 30\n"
        "    while not os.path.exists(PID_FILE) and time.time() < deadline:\n"
        "        time.sleep(0.05)\n"
        "    time.sleep(600)\n"
    )


def build_fixture(repo_root, pid_file, token, log_path):
    write(
        repo_root / "specs" / "components" / "qux" / "component.md",
        "---\n"
        "id: comp-qux\n"
        "title: Qux\n"
        "status: draft\n"
        "owners: [qux-team]\n"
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
        repo_root / "specs" / "product" / "qux.md",
        "---\n"
        "id: P-QUX\n"
        "title: Qux capability\n"
        "status: draft\n"
        "owners: [qux-team]\n"
        "---\n"
        "\n"
        "# Qux capability\n",
    )
    write(
        repo_root / "specs" / "components" / "qux" / "requirements" / "R-QUX-001.md",
        "# R-QUX-001\n\n**R-QUX-001** — Qux MUST be stopped.\n",
    )
    write(
        repo_root / "specs" / "components" / "qux" / "interface" / "library.md",
        "# Library\n\nNo callables.\n",
    )
    write(
        repo_root / "specs" / "components" / "qux" / "acceptance" / "AC-QUX-001.md",
        "# AC-QUX-001\n"
        "\n"
        "Covers: R-QUX-001\n"
        "Kind: generated-test\n"
        "\n"
        "```gherkin\n"
        "Given a qux\n"
        "When it runs\n"
        "Then it is stopped\n"
        "```\n",
    )
    write(repo_root / "specs" / "glossary.md", "# Glossary\n")
    write(repo_root / "gen" / "qux" / "qux.py", "")

    bundle = bundle_for()
    write(
        repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        "BUNDLE = " + repr(bundle) + "\n"
        "\n"
        "\n"
        "class PreconditionFailure(Exception):\n"
        "    pass\n"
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
        "    with open(" + repr(str(log_path)) + ", 'a') as f:\n"
        "        f.write('probe\\n')\n"
        "    return ProbeReport()\n",
    )
    source = cached_test_source(header_for(bundle), pid_file, token)
    write(
        repo_root / "verification" / "qux" / "generated-test" / "test_ac_qux_001.py",
        source,
    )
    return source


def token_processes(token):
    try:
        out = subprocess.run(
            ["/bin/ps", "-A", "-o", "pid=,stat=,command="],
            capture_output=True, text=True, timeout=30,
        ).stdout
    except Exception:
        return []
    found = []
    for line in out.splitlines():
        parts = line.strip().split(None, 2)
        if len(parts) < 3:
            continue
        pid, stat, command = parts
        if token in command and not stat.startswith("Z") and int(pid) != os.getpid():
            found.append(int(pid))
    return found


def pid_running_as_child(pid, token):
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        pass
    try:
        out = subprocess.run(
            ["/bin/ps", "-o", "stat=,command=", "-p", str(pid)],
            capture_output=True, text=True, timeout=30,
        ).stdout.strip()
    except Exception:
        return True
    if not out:
        return False
    stat = out.split(None, 1)[0]
    if stat.startswith("Z"):
        return False
    return token in out


def test_timed_out_run_fails_and_kills_new_session_child(tmp_path, monkeypatch):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    pid_file = tmp_path / "child.pid"
    log_path = tmp_path / "calls.log"
    token = "qux-child-" + uuid.uuid4().hex
    source = build_fixture(repo_root, pid_file, token, log_path)

    author_log = tmp_path / "author.log"

    def test_author(bundle):
        with open(author_log, "a") as f:
            f.write("called\n")
        return {
            "model": "stand-in",
            "seed": 0,
            "prompt_version": "v1",
            "cache_hit": False,
            "model_call_error": None,
            "file": {"path": "verification/qux/generated-test/test_ac_qux_001.py", "content": source},
        }

    monkeypatch.setattr(verifier_orchestrator, "DEFAULT_TEST_TIMEOUT", 5)

    try:
        start = time.monotonic()
        report = verifier_orchestrator.verify("comp-qux", repo_root, test_author=test_author, mutate=False)
        elapsed = time.monotonic() - start

        criteria = field(report, "criteria")
        matching = [c for c in criteria if field(c, "id") == "AC-QUX-001"]
        assert len(matching) == 1, criteria
        assert field(matching[0], "result") == "fail", matching[0]

        assert elapsed < 60, "verify took " + repr(elapsed) + " seconds"

        assert pid_file.is_file(), "the child never wrote its pid"
        child_pid = int(pid_file.read_text().strip())

        time.sleep(2)

        assert not pid_running_as_child(child_pid, token), (
            "child pid " + repr(child_pid) + " is still running"
        )
        assert token_processes(token) == [], "a child process of the timed-out run is still running"
    finally:
        for pid in token_processes(token):
            try:
                os.kill(pid, signal.SIGKILL)
            except OSError:
                pass