# hotdocs-criterion: sha256:6d75a1a81558e15ea3b1516d4796cd16ac041625856be173a78b1321bc3db7cc
import hashlib
import json
import os
import shlex
import sys
from pathlib import Path

import verifier_orchestrator


COMPONENT_ID = "comp-qux"
CRITERION_ID = "AC-QUX-001"
TEST_FILE_NAME = "test_ac_qux_001.py"

PROFILE_START = (
    "-p (version 1)(allow default)(deny signal)(allow signal (target same-sandbox))"
)

BUNDLE = {
    "component_id": COMPONENT_ID,
    "criterion_id": CRITERION_ID,
    "covers": "R-QUX-001",
    "criterion_text": "Given comp-qux\nWhen qux is invoked\nThen it returns 4",
    "requirement_text": "R-QUX-001: qux() MUST return 4.",
    "interface": "# Library\n\nqux() -> int",
    "glossary": "Glossary text.",
    "dependency_interfaces": {},
    "testing": "",
    "fixtures": {},
}


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def header_line():
    payload = json.dumps(
        {k: BUNDLE[k] for k in ("criterion_text", "requirement_text", "interface", "glossary", "testing")},
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
    )
    return "# hotdocs-criterion: sha256:" + hashlib.sha256(payload.encode("utf-8")).hexdigest()


def cached_test_body():
    return (
        "import os\n"
        "\n"
        "import qux\n"
        "\n"
        "\n"
        "def test_qux_returns_four_contained():\n"
        "    assert qux.qux() == 4\n"
        "    assert os.environ[\"HOTDOCS_CONTAINED\"] == \"1\"\n"
    )


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def qux_source(with_stop):
    src = (
        "import os\n"
        "\n"
        "\n"
        "def qux():\n"
        "    return 2 * 2\n"
    )
    if with_stop:
        src += (
            "\n"
            "\n"
            "def stop():\n"
            "    os.kill(-1, 9)\n"
        )
    return src


def build_fixture(repo_root, with_stop):
    write(
        repo_root / "specs" / "product" / "qux.md",
        "---\n"
        "id: P-QUX\n"
        "title: Qux capability\n"
        "status: draft\n"
        "owners: [team]\n"
        "---\n"
        "\n"
        "# Qux capability\n"
        "\n"
        "Qux computes four.\n",
    )
    write(repo_root / "specs" / "glossary.md", "# Glossary\n\nGlossary text.\n")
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
        "# Qux\n"
        "\n"
        "## Purpose\n"
        "\n"
        "Computes four.\n",
    )
    write(
        comp / "requirements" / "R-QUX-001.md",
        "# R-QUX-001\n\n**R-QUX-001** — `qux()` MUST return 4.\n",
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
        "When qux is invoked\n"
        "Then it returns 4\n"
        "```\n",
    )
    write(repo_root / "gen" / "qux" / "qux.py", qux_source(with_stop))

    # spec-bundle-assembler stand-in
    write(
        repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        "BUNDLE = " + repr(BUNDLE) + "\n"
        "\n"
        "\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    return dict(BUNDLE)\n",
    )

    # test-probe stand-in: always ok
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

    # current cached test with a correct header
    test_path = repo_root / "verification" / "qux" / "generated-test" / TEST_FILE_NAME
    write(test_path, header_line() + "\n" + cached_test_body())
    return test_path


def make_test_author(log_path):
    content = header_line() + "\n" + cached_test_body()

    def test_author(bundle):
        with open(log_path, "a", encoding="utf-8") as fh:
            fh.write("called\n")
        return {
            "model": "stand-in",
            "seed": 0,
            "prompt_version": "v1",
            "cache_hit": False,
            "model_call_error": None,
            "file": {"path": TEST_FILE_NAME, "content": content},
        }

    return test_author


def make_stand_in_sandbox_exec(bin_dir):
    bin_dir.mkdir(parents=True, exist_ok=True)
    log = bin_dir / "sandbox-exec.log"
    script = (
        "#!/bin/sh\n"
        "printf 'cwd=%s\\t%s\\n' \"$(pwd -P)\" \"$*\" >> " + shlex.quote(str(log)) + "\n"
        "for last in \"$@\"; do :; done\n"
        "if [ \"$last\" = \"/usr/bin/true\" ]; then\n"
        "  exit 0\n"
        "fi\n"
        "shift 2\n"
        "exec \"$@\"\n"
    )
    tool = bin_dir / "sandbox-exec"
    tool.write_text(script, encoding="utf-8")
    tool.chmod(0o755)
    return log


def only_criterion(report):
    criteria = field(report, "criteria")
    matching = [c for c in criteria if field(c, "id") == CRITERION_ID]
    assert len(matching) == 1, criteria
    return matching[0]


def test_contained_run_passes_with_sandbox_exec(tmp_path, monkeypatch):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_fixture(repo_root, with_stop=False)
    bin_dir = tmp_path / "bin"
    log = make_stand_in_sandbox_exec(bin_dir)

    monkeypatch.setenv("PATH", str(bin_dir) + os.pathsep + os.environ.get("PATH", ""))
    monkeypatch.delenv("HOTDOCS_CONTAINED", raising=False)
    monkeypatch.setattr(sys, "platform", "darwin")

    author_log = tmp_path / "author.log"
    report = verifier_orchestrator.verify(
        COMPONENT_ID, repo_root, test_author=make_test_author(author_log)
    )

    criterion = only_criterion(report)
    assert field(criterion, "kind") == "generated-test"
    assert field(criterion, "result") == "pass", criterion
    assert field(report, "containment") == "contained by sandbox-exec"

    assert log.is_file(), "stand-in sandbox-exec was never called"
    lines = log.read_text(encoding="utf-8").splitlines()
    found = False
    for line in lines:
        if "\t" not in line:
            continue
        args = line.split("\t", 1)[1]
        if args.startswith(PROFILE_START) and TEST_FILE_NAME in args:
            found = True
            break
    assert found, lines


def test_uncontained_signal_in_code_refuses_run(tmp_path, monkeypatch):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_fixture(repo_root, with_stop=True)

    empty = tmp_path / "empty"
    empty.mkdir()
    monkeypatch.setenv("PATH", str(empty) + os.pathsep + os.path.dirname(sys.executable))
    monkeypatch.delenv("HOTDOCS_CONTAINED", raising=False)
    monkeypatch.setattr(sys, "platform", "darwin")

    author_log = tmp_path / "author.log"
    report = verifier_orchestrator.verify(
        COMPONENT_ID, repo_root, test_author=make_test_author(author_log)
    )

    qux_path = (repo_root / "gen" / "qux" / "qux.py").resolve()
    src_lines = qux_path.read_text(encoding="utf-8").splitlines()
    line_no = next(i + 1 for i, l in enumerate(src_lines) if "os.kill(-1, 9)" in l)

    criterion = only_criterion(report)
    assert field(criterion, "kind") == "generated-test"
    assert field(criterion, "result") == "fail", criterion
    assert field(criterion, "failure_origin") == "environment", criterion

    detail = field(criterion, "failure_detail")
    message = field(detail, "message")
    expected_prefix = (
        "not run while test runs are not contained: "
        + str(qux_path) + ":" + str(line_no) + ": signals PID -1; "
    )
    assert message.startswith(expected_prefix), message
    assert "needs a box" in message, message
    assert field(detail, "expected") is None
    assert field(detail, "actual") is None

    containment = field(report, "containment")
    assert isinstance(containment, str)
    assert containment.startswith("not contained:"), containment