# hotdocs-criterion: sha256:dd0cbd818e6ea08a2339df5ba3fd23ac64c82cd452a2417b3da0f741b285b22b
import hashlib
import json
import os
import sys
from pathlib import Path

import verifier_orchestrator


CRITERION_ID = "AC-QUX-001"

CRITERION_TEXT = (
    "Given comp-qux whose qux() returns 2 * 2\n"
    "When qux is called\n"
    "Then it returns 4"
)
REQUIREMENT_TEXT = "**R-QUX-001** \u2014 `qux()` MUST return 4."
INTERFACE_TEXT = "# Library\n\n```\nqux() -> int\n```"
GLOSSARY_TEXT = "# Glossary"
TESTING_TEXT = ""

PROFILE_PREFIX = (
    "-p (version 1)(allow default)(deny signal)(allow signal (target same-sandbox))"
)


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text, mode=None):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    if mode is not None:
        os.chmod(path, mode)


def bundle_hash():
    bundle = {
        "criterion_text": CRITERION_TEXT,
        "requirement_text": REQUIREMENT_TEXT,
        "interface": INTERFACE_TEXT,
        "glossary": GLOSSARY_TEXT,
        "testing": TESTING_TEXT,
    }
    data = json.dumps(
        {k: bundle[k] for k in ("criterion_text", "requirement_text", "interface", "glossary", "testing")},
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
    )
    return hashlib.sha256(data.encode("utf-8")).hexdigest()


def cached_test_source():
    return (
        "# hotdocs-criterion: sha256:" + bundle_hash() + "\n"
        "import os\n"
        "\n"
        "import qux\n"
        "\n"
        "\n"
        "def test_qux():\n"
        "    assert qux.qux() == 4\n"
        "    assert os.environ[\"HOTDOCS_CONTAINED\"] == \"1\"\n"
    )


def build_fixture(repo_root, with_stop):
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
        "Returns four.\n",
    )
    write(comp / "requirements" / "R-QUX-001.md", "# R-QUX-001\n\n" + REQUIREMENT_TEXT + "\n")
    write(comp / "interface" / "library.md", INTERFACE_TEXT + "\n")
    write(
        comp / "acceptance" / "AC-QUX-001.md",
        "# AC-QUX-001\n"
        "\n"
        "Covers: R-QUX-001\n"
        "Kind: generated-test\n"
        "\n"
        "```gherkin\n" + CRITERION_TEXT + "\n```\n",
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
        "Qux returns four.\n",
    )
    write(repo_root / "specs" / "glossary.md", GLOSSARY_TEXT + "\n")

    qux_source = "import os\n\n\ndef qux():\n    return 2 * 2\n"
    if with_stop:
        qux_source += "\n\ndef stop():\n    os.kill(-1, 9)\n"
    write(repo_root / "gen" / "qux" / "qux.py", qux_source)

    bundle_literal = {
        "component_id": "comp-qux",
        "criterion_id": CRITERION_ID,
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
        "class PreconditionFailure(Exception):\n"
        "    pass\n"
        "\n"
        "\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    return dict(" + repr(bundle_literal) + ")\n",
    )
    write(
        repo_root / "gen" / "test-probe" / "test_probe.py",
        "class ProbeReport:\n"
        "    def __init__(self):\n"
        "        self.ok = True\n"
        "        self.findings = []\n"
        "\n"
        "    def to_dict(self):\n"
        "        return {\"ok\": self.ok, \"findings\": list(self.findings)}\n"
        "\n"
        "\n"
        "def probe(test_source, criterion_bundle, module_name, **kwargs):\n"
        "    return ProbeReport()\n",
    )
    write(
        repo_root / "verification" / "qux" / "generated-test" / "test_ac_qux_001.py",
        cached_test_source(),
    )
    return repo_root / "gen" / "qux" / "qux.py"


def make_test_author(log_path):
    content = cached_test_source()

    def test_author_stub(bundle):
        with open(log_path, "a", encoding="utf-8") as fh:
            fh.write("called\n")
        return {
            "model": "stub",
            "seed": 0,
            "prompt_version": "v1",
            "cache_hit": False,
            "model_call_error": None,
            "file": {"path": "verification/qux/generated-test/test_ac_qux_001.py", "content": content},
        }

    return test_author_stub


def make_stand_in_sandbox_exec(bin_dir):
    bin_dir.mkdir(parents=True, exist_ok=True)
    log = bin_dir / "sandbox-exec.log"
    script = (
        "#!/bin/sh\n"
        "printf 'cwd=%s\\t%s\\n' \"$(pwd -P)\" \"$*\" >> " + repr(str(log)) + "\n"
        "last=\n"
        "for a; do last=\"$a\"; done\n"
        "if [ \"$last\" = \"/usr/bin/true\" ]; then\n"
        "    exit 0\n"
        "fi\n"
        "shift 2\n"
        "exec \"$@\"\n"
    )
    write(bin_dir / "sandbox-exec", script, mode=0o755)
    return log


def only_criterion(report):
    criteria = field(report, "criteria")
    matches = [c for c in criteria if field(c, "id") == CRITERION_ID]
    assert len(matches) == 1, criteria
    return matches[0]


def test_contained_by_stand_in_sandbox_exec(tmp_path, monkeypatch):
    repo_root = (tmp_path / "repo").resolve()
    repo_root.mkdir()
    build_fixture(repo_root, with_stop=False)
    bin_dir = (tmp_path / "bin").resolve()
    log = make_stand_in_sandbox_exec(bin_dir)

    monkeypatch.setenv("PATH", str(bin_dir) + os.pathsep + os.environ.get("PATH", ""))
    monkeypatch.delenv("HOTDOCS_CONTAINED", raising=False)
    monkeypatch.setattr(sys, "platform", "darwin")

    author_log = tmp_path / "author.log"
    report = verifier_orchestrator.verify(
        "comp-qux", repo_root, test_author=make_test_author(author_log)
    )

    criterion = only_criterion(report)
    assert field(criterion, "result") == "pass", criterion
    assert field(report, "containment") == "contained by sandbox-exec"

    assert log.is_file()
    lines = log.read_text(encoding="utf-8").splitlines()
    matching = []
    for line in lines:
        parts = line.split("\t", 1)
        if len(parts) != 2:
            continue
        args = parts[1]
        if args.startswith(PROFILE_PREFIX) and "test_ac_qux_001.py" in args:
            matching.append(line)
    assert matching, lines


def test_not_contained_refuses_literal_signal(tmp_path, monkeypatch):
    repo_root = (tmp_path / "repo").resolve()
    repo_root.mkdir()
    qux_path = build_fixture(repo_root, with_stop=True)
    empty = (tmp_path / "empty").resolve()
    empty.mkdir()

    monkeypatch.setenv(
        "PATH", str(empty) + os.pathsep + str(Path(sys.executable).parent)
    )
    monkeypatch.delenv("HOTDOCS_CONTAINED", raising=False)
    monkeypatch.setattr(sys, "platform", "darwin")

    source_lines = qux_path.read_text(encoding="utf-8").splitlines()
    kill_line = next(i for i, text in enumerate(source_lines, start=1) if "os.kill(-1, 9)" in text)

    author_log = tmp_path / "author.log"
    report = verifier_orchestrator.verify(
        "comp-qux", repo_root, test_author=make_test_author(author_log)
    )

    criterion = only_criterion(report)
    assert field(criterion, "result") == "fail", criterion
    assert field(criterion, "failure_origin") == "environment", criterion
    detail = field(criterion, "failure_detail")
    message = field(detail, "message")
    expected_start = (
        "not run while test runs are not contained: "
        + str(qux_path.resolve())
        + ":"
        + str(kill_line)
        + ": signals PID -1; "
    )
    assert message.startswith(expected_start), message
    assert "needs a box" in message, message
    assert field(detail, "expected") is None
    assert field(detail, "actual") is None

    containment = field(report, "containment")
    assert isinstance(containment, str)
    assert containment.startswith("not contained:"), containment