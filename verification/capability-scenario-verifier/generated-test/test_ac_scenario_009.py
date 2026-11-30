# hotdocs-criterion: sha256:40dafe5a5e46158ace44242d374f7b5be95665ca3f4312387f7ef185bd0e7b23
"""AC-SCENARIO-009: a compiled capability scenario is decided by running its
test, never by a test merely having been produced (R-SCENARIO-005)."""

import shutil
import sys
from pathlib import Path

import capability_scenario_verifier


SCENARIO_GHERKIN = "Given a x is 1\nThen x equals 1"
COMPILED_DIR = Path("verification") / "capabilities" / "P-X" / "compiled"
COMPILED_FILE = COMPILED_DIR / "test_cs_x_001.py"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def plant_kind_python(repo_root):
    write(
        repo_root / "gen" / "kind-python" / "kind_python.py",
        "import sys\n"
        "\n"
        "\n"
        "def provision(repo_root):\n"
        "    return {\"ok\": True, \"reason\": \"\", \"versions\": {}, \"lockfile_sha256\": None,\n"
        "            \"interpreter\": sys.executable}\n",
    )


def plant_fake_test_author_and_endpoint(repo_root):
    write(
        repo_root / "gen" / "test-author" / "test_author.py",
        "def author_test(bundle, model, seed=0, *, repo_root=None, llm_backend=None):\n"
        "    return {\n"
        "        \"component_id\": \"comp-x\",\n"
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


def plant_fake_compiler(repo_root, result, log_path):
    write(
        repo_root / "pipeline" / "criterion-compiler" / "criterion_compiler.py",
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
        "    with open(" + repr(str(log_path)) + ", \"a\") as fh:\n"
        "        fh.write(\"called\\n\")\n"
        "    return dict(" + repr(result) + ")\n",
    )


def plant_real_compiler(repo_root):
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


def build_repo(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    plant_kind_python(repo_root)
    plant_fake_test_author_and_endpoint(repo_root)

    write(
        repo_root / "specs" / "components" / "x" / "component.md",
        "---\n"
        "id: comp-x\n"
        "title: X\n"
        "status: draft\n"
        "owners: [team]\n"
        "realizes: [P-X]\n"
        "sealed: false\n"
        "---\n"
        "\n"
        "# X\n",
    )
    write(repo_root / "gen" / "x" / "x.py", "def value():\n    return 1\n")

    write(
        repo_root / "specs" / "product" / "x.md",
        "---\n"
        "id: P-X\n"
        "title: X capability\n"
        "status: draft\n"
        "owners: [team]\n"
        "---\n"
        "\n"
        "# X capability\n"
        "\n"
        "### CS-X-001\n"
        "\n"
        "Covers: P-X\n"
        "Kind: compiled\n"
        "\n"
        "```gherkin\n"
        + SCENARIO_GHERKIN
        + "\n```\n",
    )
    return repo_root


def run(repo_root):
    return capability_scenario_verifier.run_capability_scenarios(["comp-x"], repo_root)


def scenario_entry(report):
    cap = field(report, "P-X")
    scenarios = list(field(cap, "scenarios"))
    matching = [s for s in scenarios if field(s, "id") == "CS-X-001"]
    assert len(matching) == 1, scenarios
    entry = matching[0]
    assert field(entry, "kind") == "compiled"
    return entry


def compiled_files(repo_root):
    d = repo_root / COMPILED_DIR
    if not d.exists():
        return []
    return [p for p in d.rglob("*") if p.is_file()]


def test_compiled_passing_source_is_written_run_and_passes(tmp_path):
    repo_root = build_repo(tmp_path)
    log = tmp_path / "compiler.log"
    source = "def test_x():\n    assert True\n"
    plant_fake_compiler(repo_root, {"status": "compiled", "source": source}, log)

    report = run(repo_root)

    assert log.is_file() and log.read_text().count("called") >= 1
    written = repo_root / COMPILED_FILE
    assert written.is_file()
    assert written.read_text() == source
    assert field(scenario_entry(report), "result") == "pass"


def test_compiled_failing_source_is_written_and_fails(tmp_path):
    repo_root = build_repo(tmp_path)
    log = tmp_path / "compiler.log"
    source = "def test_x():\n    assert False\n"
    plant_fake_compiler(repo_root, {"status": "compiled", "source": source}, log)

    report = run(repo_root)

    written = repo_root / COMPILED_FILE
    assert written.is_file()
    assert written.read_text() == source
    assert field(scenario_entry(report), "result") == "fail"


def test_compile_error_fails_and_writes_nothing(tmp_path):
    repo_root = build_repo(tmp_path)
    log = tmp_path / "compiler.log"
    plant_fake_compiler(repo_root, {"status": "error", "message": "bad step"}, log)

    report = run(repo_root)

    assert log.is_file() and log.read_text().count("called") >= 1
    assert field(scenario_entry(report), "result") == "fail"
    assert compiled_files(repo_root) == []


def test_real_compiler_output_that_fails_when_run_is_not_a_pass(tmp_path):
    repo_root = build_repo(tmp_path)
    plant_real_compiler(repo_root)

    report = run(repo_root)

    result = field(scenario_entry(report), "result")
    assert result == "fail"
    assert result != "pass"