# hotdocs-criterion: sha256:ed2985c0c84a65d79a480eb89cbf11fd1e966596bf04c0507b97114464f88ae1
import json
import shutil
import sys
from pathlib import Path

import capability_scenario_verifier


COMPILED_REL = Path("verification") / "capabilities" / "P-X" / "compiled"
TEST_FILE_REL = COMPILED_REL / "test_cs_x_001.py"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def report_entry(report, capability_id):
    if isinstance(report, dict):
        return report[capability_id]
    try:
        return report[capability_id]
    except (TypeError, KeyError):
        return getattr(report, capability_id)


def scenario_result(report, capability_id, scenario_id):
    entry = report_entry(report, capability_id)
    scenarios = field(entry, "scenarios")
    for s in scenarios:
        if field(s, "id") == scenario_id:
            return field(s, "result")
    raise AssertionError("scenario " + scenario_id + " not in report: " + repr(report))


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def build_repo(tmp_path, gherkin):
    root = tmp_path / "repo"
    root.mkdir()

    # The planted python adapter.
    write(
        root / "gen" / "kind-python" / "kind_python.py",
        "import sys\n"
        "\n"
        "\n"
        "def provision(repo_root):\n"
        "    return {\"ok\": True, \"reason\": \"\", \"versions\": {}, \"lockfile_sha256\": None,\n"
        "            \"interpreter\": sys.executable}\n",
    )

    # A realizing component.
    write(
        root / "specs" / "components" / "x" / "component.md",
        "---\n"
        "id: comp-x\n"
        "title: X\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "depends_on: []\n"
        "realizes: [P-X]\n"
        "sealed: false\n"
        "---\n"
        "\n"
        "# X\n"
        "\n"
        "A fixture component.\n",
    )
    write(root / "gen" / "x" / "x.py", "def value():\n    return 1\n")

    # The capability.
    write(
        root / "specs" / "product" / "x.md",
        "---\n"
        "id: P-X\n"
        "title: Capability X\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "---\n"
        "\n"
        "# Capability X\n"
        "\n"
        "### CS-X-001\n"
        "\n"
        "Covers: P-X\n"
        "Kind: compiled\n"
        "\n"
        "```gherkin\n"
        + gherkin
        + "\n"
        "```\n",
    )

    # Small fakes for test-author and llm-endpoint.
    write(
        root / "gen" / "test-author" / "test_author.py",
        "def author_test(bundle, model, seed=0, *, repo_root=None, llm_backend=None):\n"
        "    return {\n"
        "        \"component_id\": \"comp-x\",\n"
        "        \"criterion_id\": bundle[\"criterion_id\"],\n"
        "        \"model\": model,\n"
        "        \"seed\": seed,\n"
        "        \"prompt_version\": \"v1\",\n"
        "        \"cache_hit\": False,\n"
        "        \"file\": {\"path\": \"verification/capabilities/P-X/generated-test/test_cs_x_001.py\",\n"
        "                 \"content\": \"def test_x():\\n    assert True\\n\"},\n"
        "        \"model_call_error\": None,\n"
        "        \"repair_attempts\": 0,\n"
        "        \"probe_findings\": [],\n"
        "    }\n",
    )
    write(
        root / "gen" / "llm-endpoint" / "llm_endpoint.py",
        "def complete(prompt, model, *, backend=None, **params):\n"
        "    return {\"text\": \"pass\", \"model\": model, \"backend\": \"fake\",\n"
        "            \"model_call_error\": None}\n",
    )
    return root


def plant_fake_compiler(root, log_path, result):
    write(
        root / "pipeline" / "criterion-compiler" / "criterion_compiler.py",
        "import json\n"
        "\n"
        "GATE_VERSION = \"criterion-compiler@1.0.0\"\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "RESULT = " + repr(result) + "\n"
        "\n"
        "\n"
        "class ParsedCriterion:\n"
        "    def __init__(self, *, criterion_id, covers, kind, gherkin, file):\n"
        "        self.criterion_id = criterion_id\n"
        "        self.covers = covers\n"
        "        self.kind = kind\n"
        "        self.gherkin = gherkin\n"
        "        self.file = file\n"
        "\n"
        "\n"
        "def compile_criterion(parsed, surface=None):\n"
        "    with open(LOG, \"a\", encoding=\"utf-8\") as f:\n"
        "        f.write(json.dumps({\"criterion_id\": parsed.criterion_id}) + \"\\n\")\n"
        "    return dict(RESULT)\n",
    )


def plant_real_compiler(root):
    live = (
        Path(capability_scenario_verifier.__file__).resolve().parents[1] / "llm-endpoint"
    ).resolve().parents[1]
    src = live / "pipeline" / "criterion-compiler"
    assert src.is_dir(), "real criterion-compiler not found at " + str(src)
    dest = root / "pipeline" / "criterion-compiler"
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(
        src, dest, ignore=shutil.ignore_patterns("__pycache__", ".pytest_cache")
    )


def run(root):
    return capability_scenario_verifier.run_capability_scenarios(["comp-x"], root)


def log_lines(log_path):
    if not log_path.is_file():
        return []
    return [l for l in log_path.read_text(encoding="utf-8").splitlines() if l.strip()]


GHERKIN = "Given a x is 1\nThen x equals 1"


def test_compiled_source_written_run_and_passes(tmp_path):
    root = build_repo(tmp_path, GHERKIN)
    log_path = tmp_path / "compiler.log"
    source = "def test_x():\n    assert True\n"
    plant_fake_compiler(root, log_path, {"status": "compiled", "source": source})

    report = run(root)

    assert len(log_lines(log_path)) >= 1
    written = root / TEST_FILE_REL
    assert written.is_file()
    assert written.read_text(encoding="utf-8") == source
    assert scenario_result(report, "P-X", "CS-X-001") == "pass"


def test_compiled_failing_source_written_and_fails(tmp_path):
    root = build_repo(tmp_path, GHERKIN)
    log_path = tmp_path / "compiler.log"
    source = "def test_x():\n    assert False\n"
    plant_fake_compiler(root, log_path, {"status": "compiled", "source": source})

    report = run(root)

    assert len(log_lines(log_path)) >= 1
    written = root / TEST_FILE_REL
    assert written.is_file()
    assert written.read_text(encoding="utf-8") == source
    assert scenario_result(report, "P-X", "CS-X-001") == "fail"


def test_compile_error_fails_and_writes_nothing(tmp_path):
    root = build_repo(tmp_path, GHERKIN)
    log_path = tmp_path / "compiler.log"
    plant_fake_compiler(root, log_path, {"status": "error", "message": "bad step"})

    report = run(root)

    assert len(log_lines(log_path)) >= 1
    assert scenario_result(report, "P-X", "CS-X-001") == "fail"
    compiled_dir = root / COMPILED_REL
    if compiled_dir.exists():
        files = [p for p in compiled_dir.rglob("*") if p.is_file()]
        assert files == [], "files written under compiled/: " + repr(files)


def test_real_compiler_compiling_alone_is_not_a_pass(tmp_path):
    root = build_repo(tmp_path, GHERKIN)
    plant_real_compiler(root)

    report = run(root)

    result = scenario_result(report, "P-X", "CS-X-001")
    assert result != "pass"
    assert result == "fail"