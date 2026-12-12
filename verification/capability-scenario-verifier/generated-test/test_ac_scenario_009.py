# hotdocs-criterion: sha256:cb070161ee95ac775723371c5813b234a517c5e23ba57d95a8d98d0c684f6cdf
import shutil
from pathlib import Path

import capability_scenario_verifier


SCENARIO_ID = "CS-X-001"
CAPABILITY_ID = "P-X"
COMPILED_DIR = ("verification", "capabilities", "P-X", "compiled")
COMPILED_FILE = "test_cs_x_001.py"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


KIND_PYTHON_SRC = (
    "import sys\n"
    "\n"
    "\n"
    "def provision(repo_root):\n"
    "    return {\"ok\": True, \"reason\": \"\", \"versions\": {}, \"lockfile_sha256\": None,\n"
    "            \"interpreter\": sys.executable}\n"
)


def fake_test_author_src():
    return (
        "def author_test(bundle, model, seed=0, *, repo_root=None, llm_backend=None):\n"
        "    return {\n"
        "        \"component_id\": \"comp-x\",\n"
        "        \"criterion_id\": bundle[\"criterion_id\"],\n"
        "        \"model\": model,\n"
        "        \"seed\": seed,\n"
        "        \"prompt_version\": \"v1\",\n"
        "        \"cache_hit\": False,\n"
        "        \"file\": {\n"
        "            \"path\": " + repr("verification/capabilities/P-X/generated-test/test_cs_x_001.py") + ",\n"
        "            \"content\": " + repr("def test_x():\n    assert True\n") + ",\n"
        "        },\n"
        "        \"model_call_error\": None,\n"
        "        \"repair_attempts\": 0,\n"
        "        \"probe_findings\": [],\n"
        "    }\n"
    )


def fake_llm_endpoint_src():
    return (
        "def complete(prompt, model, *, backend=None, **params):\n"
        "    return {\"text\": \"pass\", \"model\": model, \"backend\": \"fake\",\n"
        "            \"model_call_error\": None}\n"
    )


def fake_compiler_src(result, log_path):
    return (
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
        "    with open(" + repr(str(log_path)) + ", \"a\", encoding=\"utf-8\") as fh:\n"
        "        fh.write(str(getattr(parsed, \"criterion_id\", \"\")) + \"\\n\")\n"
        "    return dict(" + repr(result) + ")\n"
    )


def build_repo(repo_root, gherkin):
    write(repo_root / "gen" / "kind-python" / "kind_python.py", KIND_PYTHON_SRC)
    write(repo_root / "gen" / "test-author" / "test_author.py", fake_test_author_src())
    write(repo_root / "gen" / "llm-endpoint" / "llm_endpoint.py", fake_llm_endpoint_src())

    write(
        repo_root / "specs" / "components" / "x" / "component.md",
        "---\n"
        "id: comp-x\n"
        "title: X\n"
        "status: draft\n"
        "owners: [a]\n"
        "realizes: [P-X]\n"
        "sealed: false\n"
        "---\n"
        "\n"
        "# X\n",
    )
    write(repo_root / "gen" / "x" / "x.py", "VALUE = 1\n")

    write(
        repo_root / "specs" / "product" / "x.md",
        "---\n"
        "id: P-X\n"
        "title: X capability\n"
        "status: draft\n"
        "owners: [a]\n"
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
        + gherkin + "\n"
        "```\n",
    )


def install_fake_compiler(repo_root, result, log_path):
    write(
        repo_root / "pipeline" / "criterion-compiler" / "criterion_compiler.py",
        fake_compiler_src(result, log_path),
    )


def install_real_compiler(repo_root):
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


def scenario_result(report):
    entry = field(report, CAPABILITY_ID)
    scenarios = list(field(entry, "scenarios"))
    matches = [s for s in scenarios if field(s, "id") == SCENARIO_ID]
    assert len(matches) == 1, scenarios
    return field(matches[0], "result")


def run(repo_root):
    return capability_scenario_verifier.run_capability_scenarios(["comp-x"], repo_root)


def compiled_path(repo_root):
    return repo_root.joinpath(*COMPILED_DIR) / COMPILED_FILE


def test_compiled_passing_source_is_written_run_and_passes(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "compiler.log"
    source = "def test_x():\n    assert True\n"
    build_repo(repo_root, "Given a x is 1\nThen x equals 1")
    install_fake_compiler(repo_root, {"status": "compiled", "source": source}, log_path)

    report = run(repo_root)

    assert log_path.is_file() and log_path.read_text(encoding="utf-8").strip() != ""
    path = compiled_path(repo_root)
    assert path.is_file()
    assert path.read_text(encoding="utf-8") == source
    assert scenario_result(report) == "pass"


def test_compiled_failing_source_is_written_and_fails(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "compiler.log"
    source = "def test_x():\n    assert False\n"
    build_repo(repo_root, "Given a x is 1\nThen x equals 1")
    install_fake_compiler(repo_root, {"status": "compiled", "source": source}, log_path)

    report = run(repo_root)

    path = compiled_path(repo_root)
    assert path.is_file()
    assert path.read_text(encoding="utf-8") == source
    assert scenario_result(report) == "fail"


def test_compile_error_fails_and_writes_nothing(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "compiler.log"
    build_repo(repo_root, "Given a x is 1\nThen x equals 1")
    install_fake_compiler(repo_root, {"status": "error", "message": "bad step"}, log_path)

    report = run(repo_root)

    assert scenario_result(report) == "fail"
    compiled_dir = repo_root.joinpath(*COMPILED_DIR)
    if compiled_dir.exists():
        files = [p for p in compiled_dir.rglob("*") if p.is_file()]
        assert files == [], files


def test_real_compiler_output_that_fails_is_not_a_pass(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_repo(repo_root, "Given a x is 1\nThen x equals 1")
    install_real_compiler(repo_root)

    report = run(repo_root)

    result = scenario_result(report)
    assert result != "pass"
    assert result == "fail"