# hotdocs-criterion: sha256:823499235f7d90f9462cfee2953610873d8789345083f82f10c5ce2151a12874
import shutil
import sys
from pathlib import Path

import pytest

import capability_scenario_verifier


COMPILED_REL = Path("verification") / "capabilities" / "P-X" / "compiled"
TEST_FILE_REL = COMPILED_REL / "test_cs_x_001.py"
GHERKIN = "Given a x is 1\nThen x equals 1"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def capability_entry(report, key):
    if isinstance(report, dict):
        return report[key]
    try:
        return report[key]
    except (TypeError, KeyError):
        return getattr(report, key)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def build_repo(repo_root):
    # Planted python kind adapter.
    write(
        repo_root / "gen" / "kind-python" / "kind_python.py",
        "import sys\n"
        "\n"
        "\n"
        "def provision(repo_root):\n"
        "    return {\"ok\": True, \"reason\": \"\", \"versions\": {}, \"lockfile_sha256\": None,\n"
        "            \"interpreter\": sys.executable}\n",
    )

    # A component realizing P-X.
    write(
        repo_root / "specs" / "components" / "foo" / "component.md",
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "depends_on: []\n"
        "realizes: [P-X]\n"
        "sealed: false\n"
        "---\n"
        "\n"
        "# Foo\n",
    )
    write(repo_root / "gen" / "foo" / "foo.py", "VALUE = 1\n")

    # The capability with one compiled scenario.
    write(
        repo_root / "specs" / "product" / "x.md",
        "---\n"
        "id: P-X\n"
        "title: X\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "---\n"
        "\n"
        "# X\n"
        "\n"
        "### CS-X-001\n"
        "\n"
        "Covers: P-X\n"
        "Kind: compiled\n"
        "\n"
        "```gherkin\n"
        + GHERKIN
        + "\n```\n",
    )

    # Small fakes for test-author and llm-endpoint.
    write(
        repo_root / "gen" / "test-author" / "test_author.py",
        "def author_test(bundle, model, seed=0, *, repo_root=None, llm_backend=None):\n"
        "    return {\n"
        "        \"component_id\": None,\n"
        "        \"criterion_id\": bundle[\"criterion_id\"],\n"
        "        \"model\": model,\n"
        "        \"seed\": seed,\n"
        "        \"prompt_version\": \"v1\",\n"
        "        \"cache_hit\": False,\n"
        "        \"file\": {\"path\": "
        + repr("verification/capabilities/P-X/generated-test/test_cs_x_001.py")
        + ", \"content\": "
        + repr("def test_x():\n    assert True\n")
        + "},\n"
        "        \"model_call_error\": None,\n"
        "        \"repair_attempts\": 0,\n"
        "        \"probe_findings\": [],\n"
        "    }\n",
    )
    write(
        repo_root / "gen" / "llm-endpoint" / "llm_endpoint.py",
        "def complete(prompt, model, *, backend=None, **params):\n"
        "    return {\"text\": \"pass\", \"model\": model, \"backend\": \"fake\",\n"
        "            \"model_call_error\": None}\n",
    )


def write_fake_compiler(repo_root, result, log_path):
    write(
        repo_root / "pipeline" / "criterion-compiler" / "criterion_compiler.py",
        "RESULT = " + repr(result) + "\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "\n"
        "\n"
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
        "    with open(LOG, 'a') as fh:\n"
        "        fh.write(str(parsed.criterion_id) + '\\n')\n"
        "    return dict(RESULT)\n",
    )


def scenario_result(report):
    entry = capability_entry(report, "P-X")
    scenarios = list(field(entry, "scenarios"))
    matching = [s for s in scenarios if field(s, "id") == "CS-X-001"]
    assert len(matching) == 1, scenarios
    return field(matching[0], "result")


def run(repo_root):
    return capability_scenario_verifier.run_capability_scenarios(
        ["comp-foo"], repo_root, judge=None, test_author=None
    )


def test_compiled_source_written_run_and_passes(tmp_path):
    repo_root = tmp_path / "repo"
    build_repo(repo_root)
    log = tmp_path / "compile.log"
    source = "def test_x():\n    assert True\n"
    write_fake_compiler(repo_root, {"status": "compiled", "source": source}, log)

    report = run(repo_root)

    assert log.is_file() and log.read_text().strip() != ""
    written = repo_root / TEST_FILE_REL
    assert written.is_file()
    assert written.read_text() == source
    assert scenario_result(report) == "pass"


def test_compiled_failing_source_written_and_fails(tmp_path):
    repo_root = tmp_path / "repo"
    build_repo(repo_root)
    log = tmp_path / "compile.log"
    source = "def test_x():\n    assert False\n"
    write_fake_compiler(repo_root, {"status": "compiled", "source": source}, log)

    report = run(repo_root)

    written = repo_root / TEST_FILE_REL
    assert written.is_file()
    assert written.read_text() == source
    assert scenario_result(report) == "fail"


def test_compile_error_fails_and_writes_nothing(tmp_path):
    repo_root = tmp_path / "repo"
    build_repo(repo_root)
    log = tmp_path / "compile.log"
    write_fake_compiler(repo_root, {"status": "error", "message": "bad step"}, log)

    report = run(repo_root)

    assert scenario_result(report) == "fail"
    compiled_dir = repo_root / COMPILED_REL
    if compiled_dir.exists():
        assert [p for p in compiled_dir.rglob("*") if p.is_file()] == []


def test_real_compiler_compiling_alone_is_not_a_pass(tmp_path):
    repo_root = tmp_path / "repo"
    build_repo(repo_root)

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

    report = run(repo_root)

    assert scenario_result(report) == "fail"