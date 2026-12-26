# hotdocs-criterion: sha256:e102850c94560e76e78f73880ac4a2bc8c39b2f134906084508bb78a3a3c4de5
import json
from pathlib import Path

import pytest

import capability_scenario_verifier


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def capability_entry(report, capability_id):
    if isinstance(report, dict):
        return report[capability_id]
    if hasattr(report, "to_dict"):
        return report.to_dict()[capability_id]
    return getattr(report, capability_id)


def scenario_entry(capability, scenario_id):
    scenarios = field(capability, "scenarios")
    for entry in scenarios:
        if field(entry, "id") == scenario_id:
            return entry
    raise AssertionError("no scenario entry " + repr(scenario_id) + " in " + repr(scenarios))


def optional(entry, name):
    if isinstance(entry, dict):
        return entry.get(name)
    return getattr(entry, name, None)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


OK_ADAPTER = (
    "import sys\n"
    "\n"
    "\n"
    "def provision(repo_root):\n"
    "    return {\"ok\": True, \"reason\": \"\", \"versions\": {}, \"lockfile_sha256\": None,\n"
    "            \"interpreter\": sys.executable}\n"
)

FAILING_ADAPTER = (
    "def provision(repo_root):\n"
    "    return {\"ok\": False, \"reason\": \"python environment: no lock\", \"versions\": {},\n"
    "            \"lockfile_sha256\": None, \"interpreter\": None}\n"
)

COMPONENT_MD = (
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
    "A component realizing P-X.\n"
)

PRODUCT_MD = (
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
    "Given a thing\n"
    "When it runs\n"
    "Then it passes\n"
    "```\n"
)

FAKE_TEST_AUTHOR = (
    "def author_test(bundle, model, seed=0, repo_root=None, llm_backend=None):\n"
    "    return {\"model_call_error\": None, \"file\": {\"path\": "
    + repr("verification/capabilities/P-X/generated-test/test_cs_x_001.py")
    + ", \"content\": "
    + repr("def test_x():\n    assert True\n")
    + "}}\n"
)

FAKE_LLM_ENDPOINT = (
    "def complete(prompt, model, backend=None, **params):\n"
    "    return {\"text\": \"ok\", \"model\": model, \"backend\": \"fake\", \"model_call_error\": None}\n"
)


def fake_compiler(source):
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
        "    return {\"status\": \"compiled\", \"source\": " + repr(source) + "}\n"
    )


def build_repo(repo_root, source, adapter):
    write(repo_root / "specs" / "components" / "x" / "component.md", COMPONENT_MD)
    write(repo_root / "gen" / "x" / "x.py", "def f():\n    return 1\n")
    write(repo_root / "specs" / "product" / "x.md", PRODUCT_MD)
    write(repo_root / "gen" / "kind-python" / "kind_python.py", adapter)
    write(repo_root / "gen" / "test-author" / "test_author.py", FAKE_TEST_AUTHOR)
    write(repo_root / "gen" / "llm-endpoint" / "llm_endpoint.py", FAKE_LLM_ENDPOINT)
    write(
        repo_root / "pipeline" / "criterion-compiler" / "criterion_compiler.py",
        fake_compiler(source),
    )
    committed = repo_root / "verification" / "capabilities" / "P-X" / "compiled" / "test_cs_x_001.py"
    write(committed, "# old")
    return committed


@pytest.fixture(autouse=True)
def _contained(monkeypatch):
    monkeypatch.setenv("HOTDOCS_CONTAINED", "1")


def test_passing_compiled_source_passes_and_leaves_committed_file(tmp_path):
    repo_root = tmp_path / "repo"
    committed = build_repo(repo_root, "def test_x():\n    assert True\n", OK_ADAPTER)

    report = capability_scenario_verifier.rerun_capability_scenarios("P-X", repo_root)

    capability = capability_entry(report, "P-X")
    entry = scenario_entry(capability, "CS-X-001")
    assert field(entry, "result") == "pass", entry
    assert field(capability, "overall") == "pass", capability
    assert committed.read_text(encoding="utf-8") == "# old"


def test_failing_compiled_source_fails(tmp_path):
    repo_root = tmp_path / "repo"
    build_repo(repo_root, "def test_x():\n    assert False\n", OK_ADAPTER)

    report = capability_scenario_verifier.rerun_capability_scenarios("P-X", repo_root)

    capability = capability_entry(report, "P-X")
    entry = scenario_entry(capability, "CS-X-001")
    assert field(entry, "result") == "fail", entry


def test_environment_failure_fails_with_environment_flag(tmp_path):
    repo_root = tmp_path / "repo"
    build_repo(repo_root, "def test_x():\n    assert True\n", FAILING_ADAPTER)

    report = capability_scenario_verifier.rerun_capability_scenarios("P-X", repo_root)

    capability = capability_entry(report, "P-X")
    entry = scenario_entry(capability, "CS-X-001")
    assert field(entry, "result") == "fail", entry
    assert optional(entry, "environment") is True, entry