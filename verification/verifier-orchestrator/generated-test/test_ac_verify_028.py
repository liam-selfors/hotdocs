# hotdocs-criterion: sha256:2147dccf3767fe57d5d503a3308d59c482be6db907f310fc4ed5482db3b4e658
import hashlib
import json
import os
import subprocess
import sys
import time
from pathlib import Path

import verifier_orchestrator


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


CRITERION_TEXT = (
    "Given a cached test that starts a child in its own session and sleeps\n"
    "When verify runs\n"
    "Then that criterion is fail"
)
REQUIREMENT_TEXT = "R-QUX-001 - qux does a thing."
INTERFACE_TEXT = "# Library\n\nThe module qux defines nothing callable."
GLOSSARY_TEXT = "# Glossary\n\nNo terms."
TESTING_TEXT = ""


def bundle_dict():
    return {
        "component_id": "comp-qux",
        "criterion_id": "AC-QUX-001",
        "covers": "R-QUX-001",
        "criterion_text": CRITERION_TEXT,
        "requirement_text": REQUIREMENT_TEXT,
        "interface": INTERFACE_TEXT,
        "glossary": GLOSSARY_TEXT,
        "dependency_interfaces": {},
        "testing": TESTING_TEXT,
        "fixtures": {},
    }


def header_line():
    b = bundle_dict()
    payload = json.dumps(
        {k: b[k] for k in ("criterion_text", "requirement_text", "interface", "glossary", "testing")},
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
    )
    return "# hotdocs-criterion: sha256:" + hashlib.sha256(payload.encode("utf-8")).hexdigest()


def assembler_source():
    return (
        "from dataclasses import dataclass, field\n"
        "\n"
        "\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    return " + repr(bundle_dict()) + "\n"
    )


def probe_source():
    return (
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


def cached_test_source(pid_path):
    return (
        header_line() + "\n"
        "import subprocess\n"
        "import sys\n"
        "import time\n"
        "\n"
        "\n"
        "def test_hangs_with_detached_child():\n"
        "    child = subprocess.Popen(\n"
        "        [sys.executable, '-c', 'import time; time.sleep(600)'],\n"
        "        start_new_session=True,\n"
        "    )\n"
        "    with open(" + repr(str(pid_path)) + ", 'w') as f:\n"
        "        f.write(str(child.pid))\n"
        "    time.sleep(600)\n"
    )


def build_fixture(repo_root, pid_path):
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
        repo_root / "specs" / "components" / "qux" / "requirements" / "R-QUX-001.md",
        "# R-QUX-001\n\n**R-QUX-001** - qux does a thing.\n",
    )
    write(
        repo_root / "specs" / "components" / "qux" / "interface" / "library.md",
        INTERFACE_TEXT + "\n",
    )
    write(
        repo_root / "specs" / "components" / "qux" / "acceptance" / "AC-QUX-001.md",
        "# AC-QUX-001\n"
        "\n"
        "Covers: R-QUX-001\n"
        "Kind: generated-test\n"
        "\n"
        "```gherkin\n"
        + CRITERION_TEXT + "\n"
        "```\n",
    )
    write(
        repo_root / "specs" / "product" / "P-QUX.md",
        "---\n"
        "id: P-QUX\n"
        "title: Qux capability\n"
        "status: draft\n"
        "owners: [qux-team]\n"
        "---\n"
        "\n"
        "# P-QUX\n"
        "\n"
        "A fixture capability.\n",
    )
    write(repo_root / "specs" / "glossary.md", GLOSSARY_TEXT + "\n")
    write(repo_root / "gen" / "qux" / "qux.py", "")
    write(
        repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        assembler_source(),
    )
    write(repo_root / "gen" / "test-probe" / "test_probe.py", probe_source())
    write(
        repo_root / "verification" / "qux" / "generated-test" / "test_ac_qux_001.py",
        cached_test_source(pid_path),
    )


def pid_running(pid):
    ps = "/bin/ps"
    if os.path.exists(ps):
        out = subprocess.run(
            [ps, "-p", str(pid), "-o", "stat="],
            capture_output=True,
            text=True,
        )
        stat = out.stdout.strip()
        if out.returncode != 0 or not stat:
            return False
        return not stat.startswith("Z")
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def test_timeout_fails_criterion_and_kills_detached_child(tmp_path, monkeypatch):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    pid_path = tmp_path / "child.pid"
    build_fixture(repo_root, pid_path)

    author_log = tmp_path / "author.log"

    def author(bundle):
        with open(author_log, "a") as f:
            f.write("called\n")
        return {
            "model": "stand-in",
            "seed": 0,
            "prompt_version": "v1",
            "cache_hit": False,
            "model_call_error": {"category": "unavailable", "message": "stand-in"},
            "file": None,
        }

    monkeypatch.setattr(verifier_orchestrator, "DEFAULT_TEST_TIMEOUT", 5)

    child_pid = None
    try:
        start = time.monotonic()
        report = verifier_orchestrator.verify("comp-qux", repo_root, test_author=author)
        elapsed = time.monotonic() - start

        criteria = field(report, "criteria")
        entry = next(c for c in criteria if field(c, "id") == "AC-QUX-001")
        assert field(entry, "result") == "fail"
        assert elapsed < 60, "verify took " + repr(elapsed) + " seconds"

        assert pid_path.is_file(), "the cached test never wrote child.pid"
        child_pid = int(pid_path.read_text().strip())

        time.sleep(2)
        assert not pid_running(child_pid), "child pid " + repr(child_pid) + " is still running"
    finally:
        if child_pid is None and pid_path.is_file():
            try:
                child_pid = int(pid_path.read_text().strip())
            except ValueError:
                child_pid = None
        if child_pid is not None and pid_running(child_pid):
            try:
                os.kill(child_pid, 9)
            except OSError:
                pass