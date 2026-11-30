# hotdocs-criterion: sha256:506aa1d38e3311daab98c434e870573874076f0ac3b49ddc4181e00b1f8e82f8
"""AC-SCENARIO-017: every failing scenario carries a reason saying why; a
passing one carries no reason.

Covers: R-SCENARIO-001
"""

import importlib.util
import shutil
import sys
from pathlib import Path

import capability_scenario_verifier


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------

def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def has_field(value, name):
    if isinstance(value, dict):
        return name in value
    return getattr(value, name, None) is not None


def load_module(path, module_name):
    spec = importlib.util.spec_from_file_location(module_name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


def capability_entry(report, capability_id):
    if isinstance(report, dict):
        return report[capability_id]
    try:
        return report[capability_id]
    except TypeError:
        return getattr(report, capability_id)


def only_scenario(report):
    entry = capability_entry(report, "P-X")
    scenarios = list(field(entry, "scenarios"))
    assert len(scenarios) == 1, scenarios
    return scenarios[0]


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


KIND_PYTHON_SOURCE = (
    "import sys\n"
    "\n"
    "\n"
    "def provision(repo_root):\n"
    "    return {\"ok\": True, \"reason\": \"\", \"versions\": {}, \"lockfile_sha256\": None,\n"
    "            \"interpreter\": sys.executable}\n"
)

FAKE_TEST_AUTHOR_SOURCE = (
    "def author_test(bundle, model, seed=0, *, repo_root=None, llm_backend=None):\n"
    "    return {\n"
    "        \"component_id\": \"comp-foo\",\n"
    "        \"criterion_id\": bundle[\"criterion_id\"],\n"
    "        \"model\": model,\n"
    "        \"seed\": seed,\n"
    "        \"prompt_version\": \"v1\",\n"
    "        \"cache_hit\": False,\n"
    "        \"file\": {\n"
    "            \"path\": \"verification/capabilities/P-X/generated-test/test_cs_x_001.py\",\n"
    "            \"content\": \"def test_x():\\n    assert True\\n\",\n"
    "        },\n"
    "        \"model_call_error\": None,\n"
    "        \"repair_attempts\": 0,\n"
    "        \"probe_findings\": [],\n"
    "    }\n"
)

FAKE_LLM_ENDPOINT_SOURCE = (
    "def complete(prompt, model, *, backend=None, **params):\n"
    "    return {\n"
    "        \"text\": \"pass\",\n"
    "        \"model\": model,\n"
    "        \"backend\": \"fake\",\n"
    "        \"model_call_error\": None,\n"
    "    }\n"
)


def build_repo(repo_root, kind, gherkin):
    # planted python adapter (test spec)
    write(repo_root / "gen" / "kind-python" / "kind_python.py", KIND_PYTHON_SOURCE)

    # fake dependency modules (capability-scenario-fixtures)
    write(repo_root / "gen" / "test-author" / "test_author.py", FAKE_TEST_AUTHOR_SOURCE)
    write(repo_root / "gen" / "llm-endpoint" / "llm_endpoint.py", FAKE_LLM_ENDPOINT_SOURCE)

    # a component realizing P-X
    write(
        repo_root / "specs" / "components" / "foo" / "component.md",
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "realizes: [P-X]\n"
        "sealed: false\n"
        "---\n"
        "\n"
        "# Foo\n",
    )
    write(repo_root / "gen" / "foo" / "foo.py", "def hello():\n    return 1\n")

    # the capability with exactly one scenario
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
        "## Scenarios\n"
        "\n"
        "### CS-X-001\n"
        "\n"
        "Covers: P-X\n"
        "Kind: " + kind + "\n"
        "\n"
        "```gherkin\n"
        + gherkin + "\n"
        "```\n",
    )


def live_tree():
    return (
        Path(capability_scenario_verifier.__file__).resolve().parents[1]
        / "llm-endpoint"
    ).resolve().parents[1]


def copy_real_compiler(repo_root):
    src = live_tree() / "pipeline" / "criterion-compiler"
    dst = repo_root / "pipeline" / "criterion-compiler"
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(src, dst, ignore=shutil.ignore_patterns("__pycache__"))
    return dst


def load_copied_compiler(compiler_dir):
    flat = compiler_dir / "criterion_compiler.py"
    path = flat if flat.is_file() else compiler_dir / "criterion_compiler" / "__init__.py"
    return load_module(path, "criterion_compiler_expected_ac_scenario_017")


# ---------------------------------------------------------------------------
# tests
# ---------------------------------------------------------------------------

GENERATED_GHERKIN = (
    "Given the system is set up\n"
    "When the user does the thing\n"
    "Then the thing is done"
)


def test_model_call_error_reason_is_category_colon_message(tmp_path):
    repo_root = tmp_path / "repo"
    build_repo(repo_root, "generated-test", GENERATED_GHERKIN)

    calls = []

    def test_author(bundle):
        calls.append(bundle)
        return {
            "model_call_error": {"category": "auth", "message": "401 from backend"},
            "file": None,
        }

    report = capability_scenario_verifier.run_capability_scenarios(
        ["comp-foo"], repo_root, judge=None, test_author=test_author
    )

    assert calls, "the injected test_author was never called"
    scenario = only_scenario(report)
    assert field(scenario, "id") == "CS-X-001"
    assert field(scenario, "kind") == "generated-test"
    assert field(scenario, "result") == "fail"
    assert field(scenario, "reason") == "auth: 401 from backend"


COMPILED_BAD_GHERKIN = (
    "Given a wizard appears\n"
    "When a wizard appears\n"
    "Then the wizard vanishes"
)


def test_compile_error_reason_is_compile_message(tmp_path):
    repo_root = tmp_path / "repo"
    build_repo(repo_root, "compiled", COMPILED_BAD_GHERKIN)
    compiler_dir = copy_real_compiler(repo_root)

    report = capability_scenario_verifier.run_capability_scenarios(
        ["comp-foo"], repo_root, judge=None, test_author=None
    )

    scenario = only_scenario(report)
    assert field(scenario, "id") == "CS-X-001"
    assert field(scenario, "kind") == "compiled"
    assert field(scenario, "result") == "fail"
    reason = field(scenario, "reason")
    assert isinstance(reason, str)
    assert reason.strip() != ""

    compiler = load_copied_compiler(compiler_dir)
    parsed = compiler.ParsedCriterion(
        criterion_id="CS-X-001",
        covers="P-X",
        kind="compiled",
        gherkin=COMPILED_BAD_GHERKIN,
        file="specs/product/x.md",
    )
    outcome = compiler.compile_criterion(parsed, surface=None)
    assert field(outcome, "status") == "error"
    expected = field(outcome, "message")
    assert expected
    assert reason == expected


def test_passing_generated_test_entry_has_no_reason(tmp_path):
    repo_root = tmp_path / "repo"
    build_repo(repo_root, "generated-test", GENERATED_GHERKIN)

    calls = []

    def test_author(bundle):
        calls.append(bundle)
        return {
            "component_id": "comp-foo",
            "criterion_id": "CS-X-001",
            "model": "fake-model",
            "seed": 0,
            "prompt_version": "v1",
            "cache_hit": False,
            "file": {
                "path": "verification/capabilities/P-X/generated-test/test_cs_x_001.py",
                "content": "def test_x():\n    assert True\n",
            },
            "model_call_error": None,
            "repair_attempts": 0,
            "probe_findings": [],
        }

    report = capability_scenario_verifier.run_capability_scenarios(
        ["comp-foo"], repo_root, judge=None, test_author=test_author
    )

    assert calls, "the injected test_author was never called"
    scenario = only_scenario(report)
    if isinstance(scenario, dict):
        assert scenario == {
            "id": "CS-X-001",
            "kind": "generated-test",
            "result": "pass",
        }
    else:
        assert field(scenario, "id") == "CS-X-001"
        assert field(scenario, "kind") == "generated-test"
        assert field(scenario, "result") == "pass"
        assert not has_field(scenario, "reason")
        assert not has_field(scenario, "environment")
        assert not has_field(scenario, "rationale")