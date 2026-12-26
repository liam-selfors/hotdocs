# hotdocs-criterion: sha256:ffb0851ca3f810f5e43bbdd028ada3c461ff0582e1ab2b32696dbb7d7fa8119b
import hashlib
import json
import os
import shlex
import shutil
import sys
from pathlib import Path

import verifier_orchestrator


CRITERION_ID = "AC-QUX-001"
PROFILE_START = (
    "-p (version 1)(allow default)(deny signal)(allow signal (target same-sandbox))"
)


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def bundle_dict():
    return {
        "component_id": "comp-qux",
        "criterion_id": CRITERION_ID,
        "covers": "R-QUX-001",
        "criterion_text": "Given comp-qux whose qux() returns 4\nWhen verify runs\nThen the criterion passes",
        "requirement_text": "R-QUX-001 qux() MUST return 4.",
        "interface": "qux() -> int",
        "glossary": "Glossary.",
        "dependency_interfaces": {},
        "testing": "",
        "fixtures": {},
    }


def header_for(bundle):
    payload = json.dumps(
        {k: bundle[k] for k in ("criterion_text", "requirement_text", "interface", "glossary", "testing")},
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
    )
    return "# hotdocs-criterion: sha256:" + hashlib.sha256(payload.encode("utf-8")).hexdigest()


def qux_source(with_stop):
    if not with_stop:
        return "def qux():\n    return 2 * 2\n"
    return (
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


STOP_LINE = 9


def build_fixture(repo_root, with_stop):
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
        "Returns four.\n",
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
        "# Qux capability\n"
        "\n"
        "Gives four.\n",
    )
    write(repo_root / "specs" / "glossary.md", "# Glossary\n\nGlossary.\n")
    write(
        repo_root / "specs" / "components" / "qux" / "requirements" / "R-QUX-001.md",
        "# R-QUX-001\n\n**R-QUX-001** — `qux()` MUST return 4.\n",
    )
    write(
        repo_root / "specs" / "components" / "qux" / "interface" / "library.md",
        "# Library\n\n```\nqux() -> int\n```\n",
    )
    write(
        repo_root / "specs" / "components" / "qux" / "acceptance" / (CRITERION_ID + ".md"),
        "# " + CRITERION_ID + "\n"
        "\n"
        "Covers: R-QUX-001\n"
        "Kind: generated-test\n"
        "\n"
        "```gherkin\n"
        "Given comp-qux whose qux() returns 4\n"
        "When verify runs\n"
        "Then the criterion passes\n"
        "```\n",
    )
    write(repo_root / "gen" / "qux" / "qux.py", qux_source(with_stop))

    bundle = bundle_dict()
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
        "    return _Report()\n",
    )
    test_file = repo_root / "verification" / "qux" / "generated-test" / "test_ac_qux_001.py"
    write(
        test_file,
        header_for(bundle) + "\n"
        "import os\n"
        "\n"
        "import qux\n"
        "\n"
        "\n"
        "def test_qux_is_four_and_contained():\n"
        "    assert qux.qux() == 4\n"
        "    assert os.environ['HOTDOCS_CONTAINED'] == '1'\n",
    )

    live = (Path(verifier_orchestrator.__file__).resolve().parents[1] / "spec-bundle-assembler").resolve().parents[1]
    compiler = live / "pipeline" / "criterion-compiler"
    if compiler.is_dir():
        shutil.copytree(
            compiler,
            repo_root / "pipeline" / "criterion-compiler",
            ignore=shutil.ignore_patterns("__pycache__"),
        )
    return test_file


def make_stand_in_sandbox_exec(base):
    bin_dir = base / "bin"
    bin_dir.mkdir(parents=True)
    log = bin_dir / "sandbox-exec.log"
    script = (
        "#!/bin/sh\n"
        "printf 'cwd=%s\\t%s\\n' \"$(pwd -P)\" \"$*\" >> " + shlex.quote(str(log)) + "\n"
        "for last; do :; done\n"
        "if [ \"$last\" = /usr/bin/true ]; then exit 0; fi\n"
        "shift 2\n"
        "exec \"$@\"\n"
    )
    tool = bin_dir / "sandbox-exec"
    tool.write_text(script, encoding="utf-8")
    tool.chmod(0o755)
    return bin_dir, log


def find_criterion(report):
    for c in field(report, "criteria"):
        if field(c, "id") == CRITERION_ID:
            return c
    raise AssertionError("criterion " + CRITERION_ID + " missing from report")


def test_contained_by_stand_in_sandbox_exec(tmp_path, monkeypatch):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_fixture(repo_root, with_stop=False)
    bin_dir, log = make_stand_in_sandbox_exec(tmp_path)

    monkeypatch.setenv("PATH", str(bin_dir) + os.pathsep + os.environ.get("PATH", ""))
    monkeypatch.delenv("HOTDOCS_CONTAINED", raising=False)
    monkeypatch.setattr(sys, "platform", "darwin")

    report = verifier_orchestrator.verify("comp-qux", repo_root)

    criterion = find_criterion(report)
    assert field(criterion, "result") == "pass", criterion
    assert field(report, "containment") == "contained by sandbox-exec"

    assert log.is_file(), "stand-in sandbox-exec was never called"
    lines = log.read_text(encoding="utf-8").splitlines()
    matching = []
    for line in lines:
        parts = line.split("\t", 1)
        if len(parts) != 2:
            continue
        args = parts[1]
        if args.startswith(PROFILE_START) and "test_ac_qux_001.py" in args:
            matching.append(line)
    assert matching, "no sandbox-exec.log line runs the test file: " + repr(lines)


def test_not_contained_refuses_literal_signal(tmp_path, monkeypatch):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_fixture(repo_root, with_stop=True)
    empty = tmp_path / "empty-bin"
    empty.mkdir()

    monkeypatch.setenv("PATH", str(empty) + os.pathsep + os.path.dirname(sys.executable))
    monkeypatch.delenv("HOTDOCS_CONTAINED", raising=False)
    monkeypatch.setattr(sys, "platform", "darwin")

    report = verifier_orchestrator.verify("comp-qux", repo_root)

    criterion = find_criterion(report)
    assert field(criterion, "result") == "fail", criterion
    assert field(criterion, "failure_origin") == "environment", criterion

    detail = field(criterion, "failure_detail")
    message = field(detail, "message")
    qux_path = str((repo_root / "gen" / "qux" / "qux.py").resolve())
    expected_start = (
        "not run while test runs are not contained: "
        + qux_path + ":" + str(STOP_LINE) + ": signals PID -1; "
    )
    assert message.startswith(expected_start), message
    assert "needs a box" in message, message
    assert field(detail, "expected") is None
    assert field(detail, "actual") is None

    containment = field(report, "containment")
    assert isinstance(containment, str) and containment.startswith("not contained:"), containment