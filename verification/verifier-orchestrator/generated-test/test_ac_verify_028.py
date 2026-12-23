# hotdocs-criterion: sha256:15bc83173c861d878716e794b20acd0207460a07889fcc90e08a7f76a7b6faf4
import hashlib
import json
import os
import signal
import subprocess
import time
from pathlib import Path

import verifier_orchestrator


COMPONENT_ID = "comp-qux"
SLUG = "qux"
CRITERION_ID = "AC-QUX-001"
REQUIREMENT_ID = "R-QUX-001"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def bundle_values():
    return {
        "component_id": COMPONENT_ID,
        "criterion_id": CRITERION_ID,
        "covers": REQUIREMENT_ID,
        "criterion_text": "Given a qux\nWhen it runs\nThen it hangs",
        "requirement_text": "R-QUX-001 qux MUST exist.",
        "interface": "# Library\n\nNo callables.",
        "glossary": "# Glossary",
        "dependency_interfaces": {},
        "testing": "",
        "fixtures": {},
    }


def header_for(bundle):
    keys = ("criterion_text", "requirement_text", "interface", "glossary", "testing")
    payload = json.dumps(
        {k: bundle[k] for k in keys},
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
    )
    return "# hotdocs-criterion: sha256:" + hashlib.sha256(payload.encode("utf-8")).hexdigest()


def cached_test_source(header, pid_path):
    return (
        header + "\n"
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
        "    with open(" + repr(str(pid_path)) + ", 'w') as fh:\n"
        "        fh.write(str(child.pid))\n"
        "        fh.flush()\n"
        "    time.sleep(600)\n"
    )


def build_fixture(repo_root, pid_path, log_path):
    bundle = bundle_values()
    header = header_for(bundle)

    write(repo_root / "specs" / "glossary.md", "# Glossary\n")
    write(
        repo_root / "specs" / "product" / "P-QUX.md",
        "---\n"
        "id: P-QUX\n"
        "title: Qux capability\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "---\n"
        "\n"
        "# Qux capability\n"
        "\n"
        "Qux exists.\n",
    )
    comp = repo_root / "specs" / "components" / SLUG
    write(
        comp / "component.md",
        "---\n"
        "id: comp-qux\n"
        "title: Qux\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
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
        comp / "requirements" / "R-QUX-001.md",
        "# R-QUX-001\n"
        "\n"
        "**R-QUX-001** \u2014 qux MUST exist.\n",
    )
    write(
        comp / "interface" / "library.md",
        "# Library\n"
        "\n"
        "No callables.\n",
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
        "Then it hangs\n"
        "```\n",
    )

    write(repo_root / "gen" / SLUG / "qux.py", "")

    write(
        repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        "BUNDLE = " + repr(bundle) + "\n"
        "\n"
        "\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    result = dict(BUNDLE)\n"
        "    result['dependency_interfaces'] = dict(BUNDLE['dependency_interfaces'])\n"
        "    result['fixtures'] = dict(BUNDLE['fixtures'])\n"
        "    return result\n",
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
        repo_root / "gen" / "mutation-scorer" / "mutation_scorer.py",
        "LOG = " + repr(str(log_path)) + "\n"
        "\n"
        "\n"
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
        "        return self.to_dict()[key]\n"
        "\n"
        "\n"
        "def score(component_id, repo_root, tests, environment):\n"
        "    with open(LOG, 'a') as fh:\n"
        "        fh.write('score\\n')\n"
        "    return MutationResult()\n",
    )

    source = cached_test_source(header, pid_path)
    write(
        repo_root / "verification" / SLUG / "generated-test" / "test_ac_qux_001.py",
        source,
    )
    return source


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
            capture_output=True,
            text=True,
            timeout=10,
        ).stdout.strip()
    except Exception:
        return True
    if not out:
        return False
    return not out.startswith("Z")


def test_timeout_fails_criterion_and_kills_detached_child(tmp_path, monkeypatch):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    pid_path = tmp_path / "child.pid"
    log_path = tmp_path / "calls.log"
    author_log = tmp_path / "author.log"
    source = build_fixture(repo_root, pid_path, log_path)

    def test_author_stub(bundle):
        with open(author_log, "a") as fh:
            fh.write("called\n")
        return {
            "model": "stub",
            "seed": 0,
            "prompt_version": "v0",
            "cache_hit": False,
            "model_call_error": None,
            "file": {
                "path": "verification/qux/generated-test/test_ac_qux_001.py",
                "content": source,
            },
        }

    monkeypatch.setattr(verifier_orchestrator, "DEFAULT_TEST_TIMEOUT", 5)

    pid = None
    try:
        start = time.monotonic()
        report = verifier_orchestrator.verify(
            COMPONENT_ID, repo_root, test_author=test_author_stub
        )
        elapsed = time.monotonic() - start

        assert elapsed < 60, "verify took " + repr(elapsed) + " seconds"

        criteria = field(report, "criteria")
        matching = [c for c in criteria if field(c, "id") == CRITERION_ID]
        assert len(matching) == 1, repr(criteria)
        assert field(matching[0], "result") == "fail", repr(matching[0])

        time.sleep(2)

        assert pid_path.is_file(), "the cached test never wrote child.pid"
        text = pid_path.read_text().strip()
        assert text, "child.pid is empty"
        pid = int(text)
        assert not pid_running(pid), "child pid " + repr(pid) + " is still running"
    finally:
        if pid is None and pid_path.is_file():
            try:
                pid = int(pid_path.read_text().strip())
            except ValueError:
                pid = None
        if pid is not None and pid_running(pid):
            try:
                os.kill(pid, signal.SIGKILL)
            except (ProcessLookupError, PermissionError):
                pass