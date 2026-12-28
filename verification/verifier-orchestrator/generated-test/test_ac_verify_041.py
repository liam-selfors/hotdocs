# hotdocs-criterion: sha256:28e1c6ab815648f3f56c4a5507279587a0c73f5e4d95ea6a415cdc098c80b734
import hashlib
import json
import os
import shlex
import sys
from pathlib import Path

import verifier_orchestrator


CRITERION_ID = "AC-QUX-001"
TEST_FILENAME = "test_ac_qux_001.py"

BUNDLE = {
    "component_id": "comp-qux",
    "criterion_id": CRITERION_ID,
    "covers": "R-QUX-001",
    "criterion_text": "Given comp-qux When qux is called Then it returns 4",
    "requirement_text": "R-QUX-001: qux() MUST return 4.",
    "interface": "qux() -> int",
    "glossary": "Qux glossary.",
    "dependency_interfaces": {},
    "testing": "",
    "fixtures": {},
}

TEST_BODY = (
    "import os\n"
    "\n"
    "import qux\n"
    "\n"
    "\n"
    "def test_qux_contained():\n"
    "    assert qux.qux() == 4\n"
    "    assert os.environ[\"HOTDOCS_CONTAINED\"] == \"1\"\n"
)

QUX_PLAIN = (
    "def qux():\n"
    "    return 2 * 2\n"
)

QUX_WITH_STOP = (
    "import os\n"
    "\n"
    "\n"
    "def qux():\n"
    "    return 2 * 2\n"
    "\n"
    "\n"
    "def stop():\n"
    "    os.kill(-1, 9)\n"
)

PROFILE_PREFIX = (
    "-p (version 1)(allow default)(deny signal)(allow signal (target same-sandbox))"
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
    path.write_text(text, encoding="utf-8")


def build_fixture(repo_root, qux_source):
    comp = repo_root / "specs" / "components" / "qux"
    write(
        comp / "component.md",
        "---\n"
        "id: comp-qux\n"
        "title: Qux\n"
        "status: draft\n"
        "owners: [tester]\n"
        "depends_on: []\n"
        "realizes: [P-QUX]\n"
        "---\n"
        "\n"
        "# Qux\n"
        "\n"
        "## Purpose\n"
        "\n"
        "Returns four.\n",
    )
    write(
        comp / "requirements" / "R-QUX-001.md",
        "# R-QUX-001\n\n**R-QUX-001** \u2014 `qux()` MUST return 4.\n",
    )
    write(
        comp / "interface" / "library.md",
        "# Library\n\n```\nqux() -> int\n```\n",
    )
    write(
        comp / "acceptance" / "AC-QUX-001.md",
        "# AC-QUX-001\n"
        "\n"
        "Covers: R-QUX-001\n"
        "Kind: generated-test\n"
        "\n"
        "```gherkin\n"
        "Given comp-qux\n"
        "When qux is called\n"
        "Then it returns 4\n"
        "```\n",
    )
    write(
        repo_root / "specs" / "product" / "P-QUX.md",
        "---\n"
        "id: P-QUX\n"
        "title: Qux capability\n"
        "status: draft\n"
        "owners: [tester]\n"
        "---\n"
        "\n"
        "# P-QUX\n"
        "\n"
        "Qux returns four.\n",
    )
    write(repo_root / "gen" / "qux" / "qux.py", qux_source)

    write(
        repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        "BUNDLE = " + repr(BUNDLE) + "\n"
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
        "    return ProbeReport()\n",
    )

    test_file = repo_root / "verification" / "qux" / "generated-test" / TEST_FILENAME
    write(test_file, header_line() + "\n" + TEST_BODY)
    return test_file


def make_author(log_path):
    def author(bundle):
        with open(log_path, "a", encoding="utf-8") as fh:
            fh.write("called\n")
        return {
            "component_id": "comp-qux",
            "criterion_id": CRITERION_ID,
            "model": "stub",
            "seed": 0,
            "prompt_version": "v1",
            "cache_hit": False,
            "file": {
                "path": "verification/qux/generated-test/" + TEST_FILENAME,
                "content": header_line() + "\n" + TEST_BODY,
            },
            "model_call_error": None,
            "repair_attempts": 0,
            "probe_findings": [],
        }

    return author


def find_criterion(report):
    criteria = field(report, "criteria")
    matches = [c for c in criteria if field(c, "id") == CRITERION_ID]
    assert len(matches) == 1, criteria
    return matches[0]


def test_contained_run_passes_through_sandbox_exec(tmp_path, monkeypatch):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_fixture(repo_root, QUX_PLAIN)

    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    log = bin_dir / "sandbox-exec.log"
    script = bin_dir / "sandbox-exec"
    script.write_text(
        "#!/bin/sh\n"
        "printf '%s\\t%s\\n' \"cwd=$(pwd -P)\" \"$*\" >> " + shlex.quote(str(log)) + "\n"
        "for last; do :; done\n"
        "if [ \"$last\" = \"/usr/bin/true\" ]; then\n"
        "  exit 0\n"
        "fi\n"
        "shift 2\n"
        "exec \"$@\"\n",
        encoding="utf-8",
    )
    script.chmod(0o755)

    monkeypatch.setenv("PATH", str(bin_dir) + os.pathsep + os.environ.get("PATH", ""))
    monkeypatch.delenv("HOTDOCS_CONTAINED", raising=False)
    monkeypatch.setattr(sys, "platform", "darwin")

    author_log = tmp_path / "author.log"
    report = verifier_orchestrator.verify(
        "comp-qux", repo_root, test_author=make_author(author_log), mutate=False
    )

    criterion = find_criterion(report)
    assert field(criterion, "result") == "pass", criterion
    assert field(report, "containment") == "contained by sandbox-exec"

    assert log.is_file(), "sandbox-exec stand-in was never called"
    lines = log.read_text(encoding="utf-8").splitlines()
    matching = []
    for line in lines:
        parts = line.split("\t", 1)
        if len(parts) != 2:
            continue
        args = parts[1]
        if args.startswith(PROFILE_PREFIX) and TEST_FILENAME in args:
            matching.append(line)
    assert matching, lines


def test_uncontained_run_with_signal_finding_is_not_run(tmp_path, monkeypatch):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_fixture(repo_root, QUX_WITH_STOP)

    empty = tmp_path / "empty"
    empty.mkdir()
    monkeypatch.setenv(
        "PATH", str(empty) + os.pathsep + os.path.dirname(sys.executable)
    )
    monkeypatch.delenv("HOTDOCS_CONTAINED", raising=False)
    monkeypatch.setattr(sys, "platform", "darwin")

    qux_path = (repo_root / "gen" / "qux" / "qux.py").resolve()
    kill_line = next(
        i + 1 for i, text in enumerate(QUX_WITH_STOP.splitlines()) if "os.kill" in text
    )

    author_log = tmp_path / "author.log"
    report = verifier_orchestrator.verify(
        "comp-qux", repo_root, test_author=make_author(author_log), mutate=False
    )

    criterion = find_criterion(report)
    assert field(criterion, "result") == "fail", criterion
    assert field(criterion, "failure_origin") == "environment", criterion

    detail = field(criterion, "failure_detail")
    message = field(detail, "message")
    expected_start = (
        "not run while test runs are not contained: "
        + str(qux_path)
        + ":"
        + str(kill_line)
        + ": signals PID -1; "
    )
    assert message.startswith(expected_start), message
    assert "needs a box" in message, message
    assert field(detail, "expected") is None
    assert field(detail, "actual") is None

    containment = field(report, "containment")
    assert isinstance(containment, str), containment
    assert containment.startswith("not contained:"), containment