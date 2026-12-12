# hotdocs-criterion: sha256:e8e91046c1e3098c31162e132c8bb06e5b0f7baa817ab6892684768f313991e1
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


BUNDLE = {
    "component_id": "comp-qux",
    "criterion_id": "AC-QUX-001",
    "covers": "R-QUX-001",
    "criterion_text": "Given a qux\nWhen it runs\nThen it ends",
    "requirement_text": "R-QUX-001 Qux MUST end.",
    "interface": "# Library\n\nqux_run()",
    "glossary": "# Glossary",
    "dependency_interfaces": {},
    "testing": "",
}


def header_for(bundle):
    subset = {k: bundle[k] for k in ("criterion_text", "requirement_text", "interface", "glossary", "testing")}
    text = json.dumps(subset, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return "# hotdocs-criterion: sha256:" + hashlib.sha256(text.encode("utf-8")).hexdigest()


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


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
        "# R-QUX-001\n\n**R-QUX-001** — Qux MUST end.\n",
    )
    write(
        repo_root / "specs" / "components" / "qux" / "interface" / "library.md",
        "# Library\n\n```\nqux_run()\n```\n",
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
        "Then it ends\n"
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
        "# Qux capability\n"
        "\n"
        "A fixture capability.\n",
    )
    write(repo_root / "specs" / "glossary.md", "# Glossary\n")

    # Code under test: empty module.
    write(repo_root / "gen" / "qux" / "qux.py", "")

    # spec-bundle-assembler stand-in.
    write(
        repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        "BUNDLE = " + repr(BUNDLE) + "\n"
        "\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    return dict(BUNDLE)\n",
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

    # mutation-scorer stand-in: keeps the run's duration to the criterion run.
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
        "    def __getitem__(self, key):\n"
        "        return self.to_dict()[key]\n"
        "    def get(self, key, default=None):\n"
        "        return self.to_dict().get(key, default)\n"
        "\n"
        "def score(component_id, repo_root, tests, environment):\n"
        "    return MutationResult()\n",
    )

    # The current cached test: spawns a detached child, then hangs.
    pid_str = str(pid_path)
    tmp_pid_str = str(pid_path) + ".tmp"
    write(
        repo_root / "verification" / "qux" / "generated-test" / "test_ac_qux_001.py",
        header_for(BUNDLE) + "\n"
        "import os\n"
        "import subprocess\n"
        "import sys\n"
        "import time\n"
        "\n"
        "\n"
        "def test_hangs_with_detached_child():\n"
        "    child = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(600)'], start_new_session=True)\n"
        "    with open(" + repr(tmp_pid_str) + ", 'w') as f:\n"
        "        f.write(str(child.pid))\n"
        "    os.replace(" + repr(tmp_pid_str) + ", " + repr(pid_str) + ")\n"
        "    time.sleep(600)\n",
    )


def pid_running(pid):
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    try:
        out = subprocess.run(
            ["ps", "-o", "stat=", "-p", str(pid)],
            capture_output=True, text=True, timeout=10,
        ).stdout.strip()
    except Exception:
        return True
    if not out:
        return False
    return not out.startswith("Z")


def test_ac_verify_028_timeout_kills_detached_descendant(tmp_path, monkeypatch):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    pid_path = tmp_path / "child.pid"
    author_log = tmp_path / "author.log"
    build_fixture(repo_root, pid_path)

    def test_author_stand_in(bundle):
        with open(author_log, "a", encoding="utf-8") as f:
            f.write("called\n")
        return {
            "model": "stand-in",
            "seed": 0,
            "prompt_version": "v1",
            "cache_hit": False,
            "model_call_error": {"category": "unavailable", "message": "not expected"},
            "file": None,
        }

    monkeypatch.setattr(verifier_orchestrator, "DEFAULT_TEST_TIMEOUT", 5)

    child_pid = None
    try:
        start = time.monotonic()
        report = verifier_orchestrator.verify("comp-qux", repo_root, test_author=test_author_stand_in)
        elapsed = time.monotonic() - start

        assert elapsed < 60, "verify took " + repr(elapsed) + " seconds"

        # The cached test was the one run, never an authored one.
        assert not author_log.exists() or author_log.read_text(encoding="utf-8") == ""

        criteria = field(report, "criteria")
        matching = [c for c in criteria if field(c, "id") == "AC-QUX-001"]
        assert len(matching) == 1
        assert field(matching[0], "result") == "fail"

        assert pid_path.is_file(), "the cached test never started its child"
        child_pid = int(pid_path.read_text(encoding="utf-8").strip())

        time.sleep(2)
        assert not pid_running(child_pid), "child pid " + repr(child_pid) + " still running"
    finally:
        if child_pid is None and pid_path.is_file():
            try:
                child_pid = int(pid_path.read_text(encoding="utf-8").strip())
            except ValueError:
                child_pid = None
        if child_pid is not None:
            try:
                os.kill(child_pid, signal.SIGKILL)
            except (ProcessLookupError, PermissionError):
                pass