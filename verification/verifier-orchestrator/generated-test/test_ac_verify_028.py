# hotdocs-criterion: sha256:0553402a1d2cb8f4734e9b6ff33bf85702472188139e3db5181ee7c8974428be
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


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


BUNDLE_TEXT = {
    "criterion_text": "Given a qux\nWhen it runs\nThen it sleeps",
    "requirement_text": "**R-QUX-001** - Qux MUST sleep.",
    "interface": "# Library\n\nNo callables.",
    "glossary": "# Glossary",
    "testing": "",
}


def bundle_header():
    payload = json.dumps(
        {k: BUNDLE_TEXT[k] for k in ("criterion_text", "requirement_text", "interface", "glossary", "testing")},
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
    )
    return "# hotdocs-criterion: sha256:" + hashlib.sha256(payload.encode("utf-8")).hexdigest()


def assembler_source():
    return (
        "BUNDLE_TEXT = " + repr(BUNDLE_TEXT) + "\n"
        "\n"
        "\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    bundle = {\n"
        "        'component_id': component_id,\n"
        "        'criterion_id': criterion_id,\n"
        "        'covers': 'R-QUX-001',\n"
        "        'criterion_text': BUNDLE_TEXT['criterion_text'],\n"
        "        'requirement_text': BUNDLE_TEXT['requirement_text'],\n"
        "        'interface': BUNDLE_TEXT['interface'],\n"
        "        'glossary': BUNDLE_TEXT['glossary'],\n"
        "        'dependency_interfaces': {},\n"
        "        'testing': BUNDLE_TEXT['testing'],\n"
        "        'fixtures': {},\n"
        "    }\n"
        "    return bundle\n"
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
        "    def __getitem__(self, key):\n"
        "        return getattr(self, key)\n"
        "\n"
        "    def get(self, key, default=None):\n"
        "        return getattr(self, key, default)\n"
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
        "        self.mutants = 0\n"
        "        self.killed = 0\n"
        "        self.survivors = []\n"
        "        self.shared_sites_skipped = 0\n"
        "\n"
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
        "    def __getitem__(self, key):\n"
        "        return getattr(self, key)\n"
        "\n"
        "    def get(self, key, default=None):\n"
        "        return getattr(self, key, default)\n"
        "\n"
        "\n"
        "def score(component_id, repo_root, tests, environment):\n"
        "    return MutationResult()\n"
    )


def cached_test_source(pid_file):
    return (
        bundle_header() + "\n"
        "import subprocess\n"
        "import sys\n"
        "import time\n"
        "\n"
        "\n"
        "def test_spawns_child_and_sleeps():\n"
        "    child = subprocess.Popen(\n"
        "        [sys.executable, '-c', 'import time; time.sleep(600)'],\n"
        "        start_new_session=True,\n"
        "    )\n"
        "    with open(" + repr(str(pid_file)) + ", 'w') as handle:\n"
        "        handle.write(str(child.pid))\n"
        "        handle.flush()\n"
        "    time.sleep(600)\n"
    )


def build_fixture(repo_root, pid_file):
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
        comp / "requirements" / "R-QUX-001.md",
        "# R-QUX-001\n\n**R-QUX-001** - Qux MUST sleep.\n",
    )
    write(
        comp / "acceptance" / "AC-QUX-001.md",
        "# AC-QUX-001\n"
        "\n"
        "Covers: R-QUX-001\n"
        "Kind: generated-test\n"
        "\n"
        "```gherkin\n"
        "Given a qux\n"
        "When it runs\n"
        "Then it sleeps\n"
        "```\n",
    )
    write(comp / "interface" / "library.md", "# Library\n\nNo callables.\n")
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
    write(repo_root / "specs" / "glossary.md", "# Glossary\n")
    write(repo_root / "gen" / "qux" / "qux.py", "")
    write(repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py", assembler_source())
    write(repo_root / "gen" / "test-probe" / "test_probe.py", probe_source())
    write(repo_root / "gen" / "mutation-scorer" / "mutation_scorer.py", scorer_source())
    write(
        repo_root / "verification" / "qux" / "generated-test" / "test_ac_qux_001.py",
        cached_test_source(pid_file),
    )


def is_running(pid):
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    out = subprocess.run(
        ["ps", "-o", "stat=", "-p", str(pid)], capture_output=True, text=True
    ).stdout.strip()
    return bool(out) and not out.startswith("Z")


def test_timeout_fails_criterion_and_kills_new_session_child(tmp_path, monkeypatch):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    pid_file = tmp_path / "child.pid"
    build_fixture(repo_root, pid_file)

    author_log = tmp_path / "author.log"

    def test_author(bundle):
        with open(author_log, "a") as handle:
            handle.write("called\n")
        return {
            "model": "stand-in",
            "seed": 0,
            "prompt_version": "v0",
            "cache_hit": False,
            "model_call_error": {"category": "unavailable", "message": "stand-in"},
            "file": None,
        }

    monkeypatch.setattr(verifier_orchestrator, "DEFAULT_TEST_TIMEOUT", 5)

    child_pid = None
    try:
        started = time.monotonic()
        report = verifier_orchestrator.verify("comp-qux", repo_root, test_author=test_author)
        elapsed = time.monotonic() - started

        assert elapsed < 60, "verify took " + repr(elapsed) + " seconds"

        criteria = field(report, "criteria")
        entries = [c for c in criteria if field(c, "id") == "AC-QUX-001"]
        assert len(entries) == 1
        assert field(entries[0], "result") == "fail"

        assert pid_file.is_file(), "the cached test never ran: no child.pid written"
        child_pid = int(pid_file.read_text().strip())

        time.sleep(2)
        assert not is_running(child_pid), "child " + repr(child_pid) + " still running"
    finally:
        if child_pid is None and pid_file.is_file():
            try:
                child_pid = int(pid_file.read_text().strip())
            except ValueError:
                child_pid = None
        if child_pid is not None:
            try:
                os.kill(child_pid, signal.SIGKILL)
            except (ProcessLookupError, PermissionError):
                pass