# hotdocs-criterion: sha256:0cea29b5ce67788a7d3ca2084b46f6c7dc9386172f3b46abf3b310242ad1f37f
import shutil
import sys
from pathlib import Path

import pytest

import capability_scenario_verifier


COMPILED_REL = Path("verification") / "capabilities" / "P-X" / "compiled" / "test_cs_x_001.py"
COMPILED_DIR_REL = Path("verification") / "capabilities" / "P-X" / "compiled"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def build_fixture(repo_root, gherkin_text):
    # Planted python adapter, so nothing depends on the tool's own.
    write(
        repo_root / "gen" / "kind-python" / "kind_python.py",
        "import sys\n"
        "\n"
        "\n"
        "def provision(repo_root):\n"
        "    return {\"ok\": True, \"reason\": \"\", \"versions\": {}, \"lockfile_sha256\": None,\n"
        "            \"interpreter\": sys.executable}\n",
    )

    # A realizing component, not sealed, with its code under gen/x/.
    write(
        repo_root / "specs" / "components" / "x" / "component.md",
        "---\n"
        "id: comp-x\n"
        "title: X\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "realizes: [P-X]\n"
        "sealed: false\n"
        "---\n"
        "\n"
        "# X\n"
        "\n"
        "A fixture component.\n",
    )
    write(
        repo_root / "gen" / "x" / "x.py",
        "def value():\n"
        "    return 1\n",
    )

    # The capability, with one compiled scenario.
    write(
        repo_root / "specs" / "product" / "x.md",
        "---\n"
        "id: P-X\n"
        "title: X capability\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "---\n"
        "\n"
        "# P-X\n"
        "\n"
        "### CS-X-001\n"
        "\n"
        "Covers: P-X\n"
        "Kind: compiled\n"
        "\n"
        "```gherkin\n"
        + gherkin_text
        + "\n```\n",
    )


def write_fake_compiler(repo_root, result):
    log_path = repo_root / "compiler.log"
    source = (
        "class ParsedCriterion:\n"
        "    def __init__(self, criterion_id=None, covers=None, kind=None, gherkin=None, file=None):\n"
        "        self.criterion_id = criterion_id\n"
        "        self.covers = covers\n"
        "        self.kind = kind\n"
        "        self.gherkin = gherkin\n"
        "        self.file = file\n"
        "\n"
        "\n"
        "def compile_criterion(parsed, surface=None):\n"
        "    cid = parsed['criterion_id'] if isinstance(parsed, dict) else getattr(parsed, 'criterion_id', None)\n"
        "    with open(" + repr(str(log_path)) + ", 'a', encoding='utf-8') as fh:\n"
        "        fh.write(str(cid) + '\\n')\n"
        "    return dict(" + repr(result) + ")\n"
    )
    write(repo_root / "pipeline" / "criterion-compiler" / "criterion_compiler.py", source)
    return log_path


def copy_real_compiler(repo_root):
    live = (
        Path(capability_scenario_verifier.__file__).resolve().parents[1] / "llm-endpoint"
    ).resolve().parents[1]
    src = live / "pipeline" / "criterion-compiler"
    assert src.is_dir(), "real criterion-compiler not found at " + str(src)
    shutil.copytree(
        src,
        repo_root / "pipeline" / "criterion-compiler",
        ignore=shutil.ignore_patterns("__pycache__", "*.pyc"),
    )


def scenario_result(report, scenario_id):
    entry = report["P-X"] if isinstance(report, dict) else getattr(report, "P-X")
    scenarios = field(entry, "scenarios")
    matches = [s for s in scenarios if field(s, "id") == scenario_id]
    assert len(matches) == 1, "expected one entry for " + scenario_id + ", got " + repr(scenarios)
    return field(matches[0], "result")


def run(repo_root, monkeypatch):
    monkeypatch.delitem(sys.modules, "criterion_compiler", raising=False)
    return capability_scenario_verifier.run_capability_scenarios(["comp-x"], repo_root)


def files_under(path):
    if not path.exists():
        return []
    return [p for p in path.rglob("*") if p.is_file()]


def test_compiled_source_that_passes_is_written_run_and_pass(tmp_path, monkeypatch):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_fixture(repo_root, "Given a x is 1\nThen x equals 1")
    source = "def test_x():\n    assert True\n"
    log_path = write_fake_compiler(repo_root, {"status": "compiled", "source": source})

    report = run(repo_root, monkeypatch)

    assert log_path.is_file(), "the fake compile_criterion was never called"
    written = repo_root / COMPILED_REL
    assert written.is_file(), "compiled source was not written to " + str(COMPILED_REL)
    assert written.read_text(encoding="utf-8") == source
    assert scenario_result(report, "CS-X-001") == "pass"


def test_compiled_source_that_fails_is_written_and_fail(tmp_path, monkeypatch):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_fixture(repo_root, "Given a x is 1\nThen x equals 1")
    source = "def test_x():\n    assert False\n"
    write_fake_compiler(repo_root, {"status": "compiled", "source": source})

    report = run(repo_root, monkeypatch)

    written = repo_root / COMPILED_REL
    assert written.is_file(), "compiled source was not written to " + str(COMPILED_REL)
    assert written.read_text(encoding="utf-8") == source
    assert scenario_result(report, "CS-X-001") == "fail"


def test_compile_error_is_fail_with_nothing_written(tmp_path, monkeypatch):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_fixture(repo_root, "Given a x is 1\nThen x equals 1")
    log_path = write_fake_compiler(repo_root, {"status": "error", "message": "bad step"})

    report = run(repo_root, monkeypatch)

    assert log_path.is_file(), "the fake compile_criterion was never called"
    assert scenario_result(report, "CS-X-001") == "fail"
    assert files_under(repo_root / COMPILED_DIR_REL) == []


def test_real_compiler_output_alone_is_not_a_pass(tmp_path, monkeypatch):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_fixture(repo_root, "Given a x is 1\nThen x equals 1")
    copy_real_compiler(repo_root)

    report = run(repo_root, monkeypatch)

    result = scenario_result(report, "CS-X-001")
    assert result == "fail"
    assert result != "pass"