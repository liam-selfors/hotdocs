# hotdocs-criterion: sha256:0fc7c5bbcdc90d721f738b39272c96ff79ea0462123f2ebb8be1d9b9facf7585
"""AC-SCENARIO-009 (R-SCENARIO-005): a compiled scenario is decided by
running its test, never by a test merely having been produced."""

import shutil
import sys
from pathlib import Path

import capability_scenario_verifier


COMPILED_REL = Path("verification") / "capabilities" / "P-X" / "compiled"
TEST_REL = COMPILED_REL / "test_cs_x_001.py"
GHERKIN = "Given a x is 1\nThen x equals 1"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _plant_python_adapter(repo_root):
    _write(
        repo_root / "gen" / "kind-python" / "kind_python.py",
        "import sys\n"
        "\n"
        "\n"
        "def provision(repo_root):\n"
        "    return {\"ok\": True, \"reason\": \"\", \"versions\": {}, \"lockfile_sha256\": None,\n"
        "            \"interpreter\": sys.executable}\n",
    )


def _plant_fake_llm_deps(repo_root):
    _write(
        repo_root / "gen" / "test-author" / "test_author.py",
        "def author_test(bundle, model, seed=0, *, repo_root=None, llm_backend=None):\n"
        "    cid = bundle[\"criterion_id\"] if isinstance(bundle, dict) else getattr(bundle, \"criterion_id\")\n"
        "    name = \"test_\" + cid.lower().replace(\"-\", \"_\") + \".py\"\n"
        "    return {\n"
        "        \"component_id\": \"comp-x\",\n"
        "        \"criterion_id\": cid,\n"
        "        \"model\": model,\n"
        "        \"seed\": seed,\n"
        "        \"prompt_version\": \"v1\",\n"
        "        \"cache_hit\": False,\n"
        "        \"file\": {\"path\": \"verification/capabilities/P-X/generated-test/\" + name,\n"
        "                 \"content\": \"def test_x():\\n    assert True\\n\"},\n"
        "        \"model_call_error\": None,\n"
        "        \"repair_attempts\": 0,\n"
        "        \"probe_findings\": [],\n"
        "    }\n",
    )
    _write(
        repo_root / "gen" / "llm-endpoint" / "llm_endpoint.py",
        "def complete(prompt, model, *, backend=None, **params):\n"
        "    return {\"text\": \"pass\", \"model\": model, \"backend\": \"fake\",\n"
        "            \"model_call_error\": None}\n",
    )


def _build_fixture(repo_root):
    _plant_python_adapter(repo_root)
    _plant_fake_llm_deps(repo_root)
    _write(
        repo_root / "specs" / "components" / "x" / "component.md",
        "---\n"
        "id: comp-x\n"
        "title: X\n"
        "status: draft\n"
        "owners: [team-x]\n"
        "realizes: [P-X]\n"
        "sealed: false\n"
        "---\n"
        "\n"
        "# X\n",
    )
    _write(repo_root / "gen" / "x" / "x.py", "def value():\n    return 1\n")
    _write(
        repo_root / "specs" / "product" / "x.md",
        "---\n"
        "id: P-X\n"
        "title: X capability\n"
        "status: draft\n"
        "owners: [team-x]\n"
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
        + GHERKIN + "\n"
        "```\n",
    )


def _plant_fake_compiler(repo_root, result):
    _write(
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
        "    return dict(" + repr(result) + ")\n",
    )


def _scenario(report, capability_id="P-X", scenario_id="CS-X-001"):
    if isinstance(report, dict):
        cap = report[capability_id]
    elif hasattr(report, "to_dict"):
        cap = report.to_dict()[capability_id]
    else:
        cap = report[capability_id]
    scenarios = field(cap, "scenarios")
    matches = [s for s in scenarios if field(s, "id") == scenario_id]
    assert len(matches) == 1, scenarios
    return matches[0]


def test_compiled_source_passing_is_written_run_and_passes(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    _build_fixture(repo_root)
    source = "def test_x():\n    assert True\n"
    _plant_fake_compiler(repo_root, {"status": "compiled", "source": source})

    report = capability_scenario_verifier.run_capability_scenarios(["comp-x"], repo_root)

    written = repo_root / TEST_REL
    assert written.is_file()
    assert written.read_text(encoding="utf-8") == source
    assert field(_scenario(report), "result") == "pass"


def test_compiled_source_failing_is_written_and_fails(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    _build_fixture(repo_root)
    source = "def test_x():\n    assert False\n"
    _plant_fake_compiler(repo_root, {"status": "compiled", "source": source})

    report = capability_scenario_verifier.run_capability_scenarios(["comp-x"], repo_root)

    written = repo_root / TEST_REL
    assert written.is_file()
    assert field(_scenario(report), "result") == "fail"


def test_compile_error_fails_with_nothing_written(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    _build_fixture(repo_root)
    _plant_fake_compiler(repo_root, {"status": "error", "message": "bad step"})

    report = capability_scenario_verifier.run_capability_scenarios(["comp-x"], repo_root)

    assert field(_scenario(report), "result") == "fail"
    compiled_dir = repo_root / COMPILED_REL
    if compiled_dir.exists():
        assert [p for p in compiled_dir.rglob("*") if p.is_file()] == []


def test_real_compiler_compiling_alone_is_not_a_pass(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    _build_fixture(repo_root)

    live = (
        Path(capability_scenario_verifier.__file__).resolve().parents[1] / "llm-endpoint"
    ).resolve().parents[1]
    src = live / "pipeline" / "criterion-compiler"
    assert src.is_dir(), "real criterion-compiler not found at " + repr(str(src))
    shutil.copytree(
        src,
        repo_root / "pipeline" / "criterion-compiler",
        ignore=shutil.ignore_patterns("__pycache__", "*.pyc"),
    )

    report = capability_scenario_verifier.run_capability_scenarios(["comp-x"], repo_root)

    result = field(_scenario(report), "result")
    assert result == "fail"
    assert result != "pass"