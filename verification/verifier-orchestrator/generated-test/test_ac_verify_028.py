# hotdocs-criterion: sha256:015e4cd4ea3f03fa95b7a88e9d235de5534f79dd18ad973e861ebf487dc52fb1
import hashlib
import json
import os
import signal
import subprocess
import threading
import time
from pathlib import Path

import verifier_orchestrator


CRITERION_TEXT = (
    "Given comp-qux with a test that starts a child and sleeps\n"
    "When verify runs\n"
    "Then the criterion is fail\n"
)
REQUIREMENT_TEXT = "R-QUX-001: qux exists."
INTERFACE_TEXT = "# Library\n\nNo callables."
GLOSSARY_TEXT = ""
TESTING_TEXT = ""


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def bundle_digest(bundle):
    keys = ("criterion_text", "requirement_text", "interface", "glossary", "testing")
    payload = json.dumps(
        {k: bundle[k] for k in keys},
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def pid_running(pid):
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    try:
        out = subprocess.run(
            ["/bin/ps", "-o", "stat=", "-p", str(pid)],
            capture_output=True,
            text=True,
            timeout=10,
        ).stdout.strip()
    except Exception:
        return True
    return bool(out) and not out.startswith("Z")


def build_fixture(repo_root, pid_file, author_log):
    write(
        repo_root / "specs" / "product" / "qux.md",
        "---\n"
        "id: P-QUX\n"
        "title: Qux capability\n"
        "status: draft\n"
        "owners: [qa]\n"
        "---\n"
        "# Qux capability\n"
        "\n"
        "Qux exists.\n",
    )
    comp = repo_root / "specs" / "components" / "qux"
    write(
        comp / "component.md",
        "---\n"
        "id: comp-qux\n"
        "title: Qux\n"
        "status: draft\n"
        "owners: [qa]\n"
        "realizes: [P-QUX]\n"
        "---\n"
        "# Qux\n"
        "\n"
        "## Purpose\n"
        "\n"
        "A fixture component.\n",
    )
    write(
        comp / "requirements" / "R-QUX-001.md",
        "# R-QUX-001\n\n**R-QUX-001** — qux exists.\n",
    )
    write(comp / "interface" / "library.md", INTERFACE_TEXT + "\n")
    write(
        comp / "acceptance" / "AC-QUX-001.md",
        "# AC-QUX-001\n"
        "\n"
        "Covers: R-QUX-001\n"
        "Kind: generated-test\n"
        "\n"
        "```gherkin\n"
        + CRITERION_TEXT
        + "```\n",
    )
    write(repo_root / "gen" / "qux" / "qux.py", "")

    bundle = {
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
        "    result = dict(BUNDLE)\n"
        "    result['component_id'] = component_id\n"
        "    result['criterion_id'] = criterion_id\n"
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

    test_source = (
        "# hotdocs-criterion: sha256:" + bundle_digest(bundle) + "\n"
        "import subprocess\n"
        "import sys\n"
        "import time\n"
        "\n"
        "\n"
        "def test_child_and_sleep():\n"
        "    child = subprocess.Popen(\n"
        "        [sys.executable, '-c', 'import time; time.sleep(600)'],\n"
        "        start_new_session=True,\n"
        "    )\n"
        "    with open(" + repr(str(pid_file)) + ", 'w') as handle:\n"
        "        handle.write(str(child.pid))\n"
        "        handle.flush()\n"
        "    time.sleep(600)\n"
    )
    write(
        repo_root / "verification" / "qux" / "generated-test" / "test_ac_qux_001.py",
        test_source,
    )
    return test_source


def make_test_author(author_log, content):
    def test_author(bundle):
        with open(author_log, "a", encoding="utf-8") as handle:
            handle.write("called\n")
        return {
            "model": "stand-in",
            "seed": 0,
            "prompt_version": "v1",
            "cache_hit": False,
            "model_call_error": None,
            "file": {"path": "test_ac_qux_001.py", "content": content},
        }

    return test_author


def test_timeout_fails_criterion_and_kills_new_session_child(tmp_path, monkeypatch):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    pid_file = tmp_path / "child.pid"
    author_log = tmp_path / "author.log"
    source = build_fixture(repo_root, pid_file, author_log)

    monkeypatch.setattr(verifier_orchestrator, "DEFAULT_TEST_TIMEOUT", 5)

    outcome = {}

    def run_verify():
        try:
            outcome["report"] = verifier_orchestrator.verify(
                "comp-qux",
                repo_root,
                test_author=make_test_author(author_log, source),
            )
        except BaseException as exc:
            outcome["error"] = exc

    child_pid = None
    try:
        start = time.monotonic()
        worker = threading.Thread(target=run_verify, daemon=True)
        worker.start()
        worker.join(timeout=120)
        elapsed = time.monotonic() - start

        assert not worker.is_alive(), "verify did not return within 120 seconds"
        assert "error" not in outcome, repr(outcome.get("error"))
        assert elapsed < 60, "verify took " + repr(elapsed) + " seconds"

        report = outcome["report"]
        criteria = field(report, "criteria")
        matching = [c for c in criteria if field(c, "id") == "AC-QUX-001"]
        assert len(matching) == 1, repr(criteria)
        assert field(matching[0], "result") == "fail", repr(matching[0])

        assert not author_log.exists() or author_log.read_text() == "", (
            "the cached test was current, so test_author must not be called"
        )

        assert pid_file.is_file(), "the cached test never ran: no child.pid"
        text = pid_file.read_text().strip()
        assert text.isdigit(), repr(text)
        child_pid = int(text)

        time.sleep(2)
        assert not pid_running(child_pid), (
            "child " + repr(child_pid) + " is still running 2 seconds after verify returned"
        )
    finally:
        if child_pid is None and pid_file.is_file():
            text = pid_file.read_text().strip()
            if text.isdigit():
                child_pid = int(text)
        if child_pid is not None and child_pid > 0 and pid_running(child_pid):
            try:
                os.kill(child_pid, signal.SIGKILL)
            except (ProcessLookupError, PermissionError):
                pass