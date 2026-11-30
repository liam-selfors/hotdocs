# hotdocs-criterion: sha256:24471cb438e70ea84b2ee6bc82a1390b5e738231fabbb21d1abd634ef89013a0
"""AC-SCENARIO-017: a failed scenario's `reason`, and a passing entry's exact shape.

Covers: R-SCENARIO-001
"""

import importlib.util
import shutil
import sys
from pathlib import Path

import capability_scenario_verifier


CAPABILITY_ID = "P-X"
SCENARIO_ID = "CS-X-001"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def load_module(path, module_name):
    spec = importlib.util.spec_from_file_location(module_name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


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
    "        \"component_id\": \"comp-widget\",\n"
    "        \"criterion_id\": bundle[\"criterion_id\"],\n"
    "        \"model\": model,\n"
    "        \"seed\": seed,\n"
    "        \"prompt_version\": \"v1\",\n"
    "        \"cache_hit\": False,\n"
    "        \"file\": None,\n"
    "        \"model_call_error\": {\"category\": \"network\", \"message\": \"fake author not expected\"},\n"
    "        \"repair_attempts\": 0,\n"
    "        \"probe_findings\": [],\n"
    "    }\n"
)

FAKE_LLM_ENDPOINT_SOURCE = (
    "def complete(prompt, model, *, backend=None, **params):\n"
    "    return {\"text\": \"PASS\", \"model\": model, \"backend\": \"fake\", \"model_call_error\": None}\n"
)


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def _build_repo(repo_root, kind, gherkin_lines):
    # Planted python adapter (test spec).
    _write(repo_root / "gen" / "kind-python" / "kind_python.py", KIND_PYTHON_SOURCE)
    # Fake dependencies, flat-module shape.
    _write(repo_root / "gen" / "test-author" / "test_author.py", FAKE_TEST_AUTHOR_SOURCE)
    _write(repo_root / "gen" / "llm-endpoint" / "llm_endpoint.py", FAKE_LLM_ENDPOINT_SOURCE)

    # A non-sealed component realizing the capability.
    component_md = (
        "---\n"
        "id: comp-widget\n"
        "title: Widget\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "realizes: [" + CAPABILITY_ID + "]\n"
        "sealed: false\n"
        "---\n"
        "\n"
        "# Widget\n"
    )
    _write(repo_root / "specs" / "components" / "widget" / "component.md", component_md)
    _write(repo_root / "gen" / "widget" / "widget.py", "VALUE = 5\n")

    # The capability, with one scenario section.
    product_md = (
        "---\n"
        "id: " + CAPABILITY_ID + "\n"
        "title: X\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "---\n"
        "\n"
        "# " + CAPABILITY_ID + "\n"
        "\n"
        "## Scenarios\n"
        "\n"
        "### " + SCENARIO_ID + "\n"
        "\n"
        "Covers: " + CAPABILITY_ID + "\n"
        "Kind: " + kind + "\n"
        "\n"
        "```gherkin\n"
        + "\n".join(gherkin_lines) + "\n"
        "```\n"
    )
    _write(repo_root / "specs" / "product" / "x.md", product_md)


def _live_root():
    return (
        Path(capability_scenario_verifier.__file__).resolve().parents[1] / "llm-endpoint"
    ).resolve().parents[1]


def _copy_compiler(repo_root):
    src = _live_root() / "pipeline" / "criterion-compiler"
    dst = repo_root / "pipeline" / "criterion-compiler"
    shutil.copytree(src, dst, ignore=shutil.ignore_patterns("__pycache__"))
    return dst


def _only_entry(report):
    assert CAPABILITY_ID in report
    capability = report[CAPABILITY_ID] if isinstance(report, dict) else getattr(report, CAPABILITY_ID)
    scenarios = list(field(capability, "scenarios"))
    assert len(scenarios) == 1
    return capability, scenarios[0]


def test_generated_test_model_call_error_reason(tmp_path):
    repo_root = tmp_path / "repo"
    _build_repo(
        repo_root,
        "generated-test",
        ["Given the system is assembled", "When a widget is built", "Then it works"],
    )

    calls = []

    def test_author(bundle):
        calls.append(bundle)
        return {
            "model_call_error": {"category": "auth", "message": "401 from backend"},
            "file": None,
        }

    report = capability_scenario_verifier.run_capability_scenarios(
        ["comp-widget"], repo_root, test_author=test_author
    )

    assert len(calls) == 1
    capability, entry = _only_entry(report)
    assert field(entry, "id") == SCENARIO_ID
    assert field(entry, "kind") == "generated-test"
    assert field(entry, "result") == "fail"
    assert field(entry, "reason") == "auth: 401 from backend"
    assert field(capability, "overall") == "fail"


def test_compiled_rejected_gherkin_reason_is_compile_message(tmp_path):
    repo_root = tmp_path / "repo"
    gherkin_lines = [
        "Given a widget is 5",
        "When a wizard appears",
        "Then result equals 5",
    ]
    _build_repo(repo_root, "compiled", gherkin_lines)
    compiler_dir = _copy_compiler(repo_root)

    report = capability_scenario_verifier.run_capability_scenarios(["comp-widget"], repo_root)

    capability, entry = _only_entry(report)
    assert field(entry, "id") == SCENARIO_ID
    assert field(entry, "kind") == "compiled"
    assert field(entry, "result") == "fail"
    reason = field(entry, "reason")
    assert isinstance(reason, str)
    assert reason.strip() != ""

    flat = compiler_dir / "criterion_compiler.py"
    path = flat if flat.is_file() else compiler_dir / "criterion_compiler" / "__init__.py"
    compiler = load_module(path, "criterion_compiler")
    parsed = compiler.ParsedCriterion(
        criterion_id=SCENARIO_ID,
        covers=CAPABILITY_ID,
        kind="compiled",
        gherkin="\n".join(gherkin_lines) + "\n",
        file="specs/product/x.md",
    )
    outcome = compiler.compile_criterion(parsed, surface=None)
    assert field(outcome, "status") == "error"
    expected = field(outcome, "message")
    assert expected
    assert reason == expected
    assert field(capability, "overall") == "fail"


def test_generated_test_pass_entry_has_no_reason(tmp_path):
    repo_root = tmp_path / "repo"
    _build_repo(
        repo_root,
        "generated-test",
        ["Given the system is assembled", "When a widget is built", "Then it works"],
    )

    calls = []

    def test_author(bundle):
        calls.append(bundle)
        return {
            "model_call_error": None,
            "file": {
                "path": "verification/capabilities/P-X/generated-test/test_cs_x_001.py",
                "content": "def test_x():\n    assert True\n",
            },
        }

    report = capability_scenario_verifier.run_capability_scenarios(
        ["comp-widget"], repo_root, test_author=test_author
    )

    assert len(calls) == 1
    capability, entry = _only_entry(report)
    assert field(entry, "id") == SCENARIO_ID
    assert field(entry, "kind") == "generated-test"
    assert field(entry, "result") == "pass"
    if isinstance(entry, dict):
        assert set(entry.keys()) == {"id", "kind", "result"}
        assert entry == {"id": SCENARIO_ID, "kind": "generated-test", "result": "pass"}
    else:
        assert getattr(entry, "reason", None) is None
        assert getattr(entry, "rationale", None) is None
    assert field(capability, "overall") == "pass"