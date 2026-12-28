# hotdocs-criterion: sha256:571d9173030ef3cc445d36ce908c431f9a6d56793b055ac31734836882fa2932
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


CRITERION_TEXT = (
    "Given comp-qux with one cached test whose child sleeps\n"
    "When verify runs\n"
    "Then that criterion is fail"
)

BUNDLE = {
    "component_id": "comp-qux",
    "criterion_id": "AC-QUX-001",
    "covers": "R-QUX-001",
    "criterion_text": CRITERION_TEXT,
    "requirement_text": "R-QUX-001 - qux sleeps.",
    "interface": "# Library\n\nNothing is documented.",
    "glossary": "# Glossary",
    "dependency_interfaces": {},
    "testing": "",
    "fixtures": {},
}


def bundle_hash():
    payload = json.dumps(
        {k: BUNDLE[k] for k in ("criterion_text", "requirement_text", "interface", "glossary", "testing")},
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def assembler_source():
    return (
        "BUNDLE = " + repr(BUNDLE) + "\n"
        "\n"
        "\n"
        "class PreconditionFailure(Exception):\n"
        "    pass\n"
        "\n"
        "\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    return dict(BUNDLE)\n"
    )


def probe_source():
    return (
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
        "    return ProbeReport()\n"
    )


def scorer_source():
    return (
        "class MutationResult:\n"
        "    def __init__(self):\n"
        "        self.mutation_score = 1.0\n"
        "        self.mutation_error = None\n"
        "        self.faulty_tests = []\n"
        "        self.faulty_output = {}\n"
        "        self.mutants = 0\n"
        "        self.killed = 0\n"
        "        self.survivors = []\n"
        "        self.shared_sites_skipped = 0\n"
        "        self.signal_sites_skipped = 0\n"
        "        self.containment = 'contained by the caller'\n"
        "\n"
        "    def to_dict(self):\n"
        "        return {\n"
        "            'mutation_score': self.mutation_score,\n"
        "            'mutation_error': self.mutation_error,\n"
        "            'faulty_tests': list(self.faulty_tests),\n"
        "            'faulty_output': dict(self.faulty_output),\n"
        "            'mutants': self.mutants,\n"
        "            'killed': self.killed,\n"
        "            'survivors': list(self.survivors),\n"
        "            'shared_sites_skipped': self.shared_sites_skipped,\n"
        "            'signal_sites_skipped': self.signal_sites_skipped,\n"
        "            'containment': self.containment,\n"
        "        }\n"
        "\n"
        "\n"
        "def score(component_id, repo_root, tests, environment):\n"
        "    return MutationResult()\n"
    )


def cached_test_source(pid_path, marker):
    child_code = (
        "import os, time\n"
        "open(" + repr(str(pid_path)) + ", 'w').write(str(os.getpid()))\n"
        "time.sleep(600)\n"
        "# " + marker + "\n"
    )
    return (
        "# hotdocs-criterion: sha256:" + bundle_hash() + "\n"
        "import subprocess\n"
        "import sys\n"
        "import time\n"
        "\n"
        "CHILD = " + repr(child_code) + "\n"
        "\n"
        "\n"
        "def test_child_and_self_sleep():\n"
        "    subprocess.Popen([sys.executable, '-c', CHILD], start_new_session=True)\n"
        "    time.sleep(600)\n"
    )


def build_fixture(repo_root, pid_path, marker):
    comp = repo_root / "specs" / "components" / "qux"
    write(
        comp / "component.md",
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
        "Qux sleeps.\n",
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
        "# P-QUX\n"
        "\n"
        "Qux sleeps.\n",
    )
    write(comp / "requirements" / "R-QUX-001.md", "# R-QUX-001\n\n**R-QUX-001** - qux sleeps.\n")
    write(comp / "interface" / "library.md", "# Library\n\nNothing is documented.\n")
    write(
        comp / "acceptance" / "AC-QUX-001.md",
        "# AC-QUX-001\n"
        "\n"
        "Covers: R-QUX-001\n"
        "Kind: generated-test\n"
        "\n"
        "```gherkin\n" + CRITERION_TEXT + "\n```\n",
    )
    write(repo_root / "specs" / "glossary.md", "# Glossary\n")
    write(repo_root / "gen" / "qux" / "qux.py", "")
    write(repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py", assembler_source())
    write(repo_root / "gen" / "test-probe" / "test_probe.py", probe_source())
    write(repo_root / "gen" / "mutation-scorer" / "mutation_scorer.py", scorer_source())
    write(
        repo_root / "verification" / "qux" / "generated-test" / "test_ac_qux_001.py",
        cached_test_source(pid_path, marker),
    )


def running_with_marker(pid, marker):
    try:
        out = subprocess.run(
            ["/bin/ps", "-o", "stat=,command=", "-p", str(pid)],
            capture_output=True,
            text=True,
            timeout=10,
        ).stdout
    except Exception:
        return False
    for line in out.splitlines():
        line = line.strip()
        if not line or marker not in line:
            continue
        if line.split()[0].startswith("Z"):
            continue
        return True
    return False


def marked_pids(marker):
    try:
        out = subprocess.run(
            ["/bin/ps", "-A", "-o", "pid=,stat=,command="],
            capture_output=True,
            text=True,
            timeout=10,
        ).stdout
    except Exception:
        return []
    pids = []
    for line in out.splitlines():
        parts = line.strip().split(None, 2)
        if len(parts) == 3 and marker in parts[2] and not parts[1].startswith("Z"):
            if "ps -A" in parts[2]:
                continue
            pids.append(int(parts[0]))
    return pids


def test_timed_out_run_fails_and_kills_new_session_child(tmp_path, monkeypatch):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    pid_path = tmp_path / "child.pid"
    marker = "hotdocs-ac-verify-028-" + uuid.uuid4().hex
    build_fixture(repo_root, pid_path, marker)

    monkeypatch.setattr(verifier_orchestrator, "DEFAULT_TEST_TIMEOUT", 5)

    try:
        started = time.monotonic()
        report = verifier_orchestrator.verify("comp-qux", repo_root)
        elapsed = time.monotonic() - started

        criteria = field(report, "criteria")
        entry = next(c for c in criteria if field(c, "id") == "AC-QUX-001")
        assert field(entry, "result") == "fail"
        assert elapsed < 60, "verify took " + repr(elapsed) + " seconds"

        time.sleep(2)

        assert pid_path.is_file(), "the cached test's child never wrote child.pid"
        pid = int(pid_path.read_text(encoding="utf-8").strip())
        assert not running_with_marker(pid, marker), "child pid " + repr(pid) + " is still running"
        assert marked_pids(marker) == []
    finally:
        for leftover in marked_pids(marker):
            try:
                os.kill(leftover, signal.SIGKILL)
            except Exception:
                pass