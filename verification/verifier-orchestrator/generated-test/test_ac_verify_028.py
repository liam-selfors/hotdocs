# hotdocs-criterion: sha256:47be0e3e48261fece0a1183013bdafb54f3d24c3a6eecded6afd31111551c8c9
import hashlib
import json
import os
import signal
import subprocess
import time
from pathlib import Path

import verifier_orchestrator


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


CRITERION_TEXT = (
    "Given a test that starts a child in its own session and sleeps\n"
    "When verify runs\n"
    "Then the criterion fails"
)
REQUIREMENT_TEXT = "R-QUX-001: qux hangs on purpose."
INTERFACE_TEXT = "# Library\n\nNothing documented."
GLOSSARY_TEXT = "# Glossary"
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
    }


def header_hex():
    b = bundle_dict()
    payload = json.dumps(
        {k: b[k] for k in ("criterion_text", "requirement_text", "interface", "glossary", "testing")},
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def build_fixture(repo_root, child_pid_path, author_log):
    write(repo_root / "specs" / "glossary.md", "# Glossary\n")
    write(
        repo_root / "specs" / "product" / "qux.md",
        "---\n"
        "id: P-QUX\n"
        "title: Qux capability\n"
        "status: draft\n"
        "owners: [team]\n"
        "---\n"
        "\n"
        "# Qux capability\n",
    )
    comp = repo_root / "specs" / "components" / "qux"
    write(
        comp / "component.md",
        "---\n"
        "id: comp-qux\n"
        "title: Qux\n"
        "status: draft\n"
        "owners: [team]\n"
        "depends_on: []\n"
        "realizes: [P-QUX]\n"
        "---\n"
        "\n"
        "# Qux\n",
    )
    write(comp / "requirements" / "R-QUX-001.md", "# R-QUX-001\n\n**R-QUX-001** - qux hangs on purpose.\n")
    write(
        comp / "acceptance" / "AC-QUX-001.md",
        "# AC-QUX-001\n\n"
        "Covers: R-QUX-001\n"
        "Kind: generated-test\n\n"
        "```gherkin\n"
        "Given a test that starts a child in its own session and sleeps\n"
        "When verify runs\n"
        "Then the criterion fails\n"
        "```\n",
    )
    write(comp / "interface" / "library.md", "# Library\n\nNothing documented.\n")

    # Code under test: empty module.
    write(repo_root / "gen" / "qux" / "qux.py", "")

    # spec-bundle-assembler stand-in.
    write(
        repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    return {\n"
        "        'component_id': component_id,\n"
        "        'criterion_id': criterion_id,\n"
        "        'covers': 'R-QUX-001',\n"
        "        'criterion_text': " + repr(CRITERION_TEXT) + ",\n"
        "        'requirement_text': " + repr(REQUIREMENT_TEXT) + ",\n"
        "        'interface': " + repr(INTERFACE_TEXT) + ",\n"
        "        'glossary': " + repr(GLOSSARY_TEXT) + ",\n"
        "        'dependency_interfaces': {},\n"
        "        'testing': " + repr(TESTING_TEXT) + ",\n"
        "    }\n",
    )

    # test-probe stand-in: always ok.
    write(
        repo_root / "gen" / "test-probe" / "test_probe.py",
        "class _Report:\n"
        "    def __init__(self):\n"
        "        self.ok = True\n"
        "        self.findings = []\n"
        "    def to_dict(self):\n"
        "        return {'ok': self.ok, 'findings': list(self.findings)}\n"
        "\n"
        "def probe(test_source, criterion_bundle, module_name, **kwargs):\n"
        "    return _Report()\n",
    )

    # mutation-scorer stand-in so no mutation run re-executes the hanging test.
    write(
        repo_root / "gen" / "mutation-scorer" / "mutation_scorer.py",
        "class MutationResult:\n"
        "    def __init__(self):\n"
        "        self.mutation_score = 1.0\n"
        "        self.mutation_error = None\n"
        "        self.faulty_tests = []\n"
        "        self.mutants = 0\n"
        "        self.killed = 0\n"
        "        self.survivors = []\n"
        "        self.shared_sites_skipped = 0\n"
        "    def to_dict(self):\n"
        "        return {\n"
        "            'mutation_score': self.mutation_score,\n"
        "            'mutation_error': self.mutation_error,\n"
        "            'faulty_tests': list(self.faulty_tests),\n"
        "            'mutants': self.mutants,\n"
        "            'killed': self.killed,\n"
        "            'survivors': list(self.survivors),\n"
        "            'shared_sites_skipped': self.shared_sites_skipped,\n"
        "        }\n"
        "\n"
        "def score(component_id, repo_root, tests, environment):\n"
        "    return MutationResult()\n",
    )

    # The current cached test.
    test_source = (
        "# hotdocs-criterion: sha256:" + header_hex() + "\n"
        "import subprocess\n"
        "import sys\n"
        "import time\n"
        "\n"
        "\n"
        "def test_hangs_with_session_child():\n"
        "    p = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(600)'], start_new_session=True)\n"
        "    with open(" + repr(str(child_pid_path)) + ", 'w') as f:\n"
        "        f.write(str(p.pid))\n"
        "        f.flush()\n"
        "    time.sleep(600)\n"
    )
    write(repo_root / "verification" / "qux" / "generated-test" / "test_ac_qux_001.py", test_source)


def is_running(pid):
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    try:
        out = subprocess.run(
            ["ps", "-o", "stat=", "-p", str(pid)], capture_output=True, text=True, timeout=10
        ).stdout.strip()
    except Exception:
        return True
    if not out:
        return False
    return not out.startswith("Z")


def test_ac_verify_028_timeout_kills_session_child(tmp_path, monkeypatch):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    child_pid_path = tmp_path / "child.pid"
    author_log = tmp_path / "author.log"
    build_fixture(repo_root, child_pid_path, author_log)

    def test_author_stub(bundle):
        with open(author_log, "a", encoding="utf-8") as f:
            f.write("called\n")
        return {
            "model": "stub",
            "seed": 0,
            "prompt_version": "v0",
            "cache_hit": False,
            "model_call_error": {"category": "stub", "message": "not expected"},
            "file": None,
        }

    monkeypatch.setattr(verifier_orchestrator, "DEFAULT_TEST_TIMEOUT", 5)

    pid = None
    try:
        start = time.monotonic()
        report = verifier_orchestrator.verify("comp-qux", repo_root, test_author=test_author_stub)
        elapsed = time.monotonic() - start

        assert elapsed < 60, "verify took " + repr(elapsed) + " seconds"

        criteria = field(report, "criteria")
        matching = [c for c in criteria if field(c, "id") == "AC-QUX-001"]
        assert len(matching) == 1, repr(criteria)
        assert field(matching[0], "result") == "fail", repr(matching[0])

        assert child_pid_path.is_file(), "the test never wrote child.pid"
        pid = int(child_pid_path.read_text(encoding="utf-8").strip())

        time.sleep(2)
        assert not is_running(pid), "child pid " + repr(pid) + " is still running"
    finally:
        if pid is None and child_pid_path.is_file():
            try:
                pid = int(child_pid_path.read_text(encoding="utf-8").strip())
            except ValueError:
                pid = None
        if pid is not None:
            try:
                os.kill(pid, signal.SIGKILL)
            except (ProcessLookupError, PermissionError):
                pass