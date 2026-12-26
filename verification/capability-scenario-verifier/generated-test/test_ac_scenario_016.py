# hotdocs-criterion: sha256:9824c45b305567deef3459af3e3df0a59cf4b00495d4b7e00b5d99d7bcddc790
import sys
from pathlib import Path

import capability_scenario_verifier


SCENARIO_ID = "CS-X-001"
CAPABILITY_ID = "P-X"
TEST_PATH = "verification/capabilities/P-X/generated-test/test_cs_x_001.py"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def optional_field(value, name):
    if isinstance(value, dict):
        return value.get(name)
    return getattr(value, name, None)


def capability_entry(report, capability_id):
    if isinstance(report, dict):
        return report[capability_id]
    try:
        return report[capability_id]
    except (TypeError, KeyError):
        return getattr(report, capability_id)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def build_repo(repo_root):
    # The planted python adapter.
    write(
        repo_root / "gen" / "kind-python" / "kind_python.py",
        "import sys\n"
        "\n"
        "\n"
        "def provision(repo_root):\n"
        "    return {\"ok\": True, \"reason\": \"\", \"versions\": {}, \"lockfile_sha256\": None,\n"
        "            \"interpreter\": sys.executable}\n",
    )

    # A realizing component.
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
        "# Foo\n"
        "\n"
        "A fixture component.\n",
    )
    write(
        repo_root / "gen" / "foo" / "foo.py",
        "def value():\n"
        "    return 1\n",
    )

    # The capability, with one generated-test scenario.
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
        "Kind: generated-test\n"
        "\n"
        "```gherkin\n"
        "Given a thing\n"
        "When it runs\n"
        "Then it works\n"
        "```\n",
    )

    # Small fake dependencies, never expected to be needed here.
    write(
        repo_root / "gen" / "test-author" / "test_author.py",
        "def author_test(bundle, model, seed=0, *, repo_root=None, llm_backend=None):\n"
        "    return {\n"
        "        \"component_id\": \"comp-foo\",\n"
        "        \"criterion_id\": bundle[\"criterion_id\"],\n"
        "        \"model\": model,\n"
        "        \"seed\": seed,\n"
        "        \"prompt_version\": \"v1\",\n"
        "        \"cache_hit\": False,\n"
        "        \"file\": {\"path\": " + repr(TEST_PATH) + ",\n"
        "                 \"content\": \"def test_x():\\n    assert True\\n\"},\n"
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


def make_test_author(content, calls):
    def test_author(bundle):
        calls.append(bundle)
        return {
            "model_call_error": None,
            "file": {"path": TEST_PATH, "content": content},
        }

    return test_author


def run(tmp_path, content):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_repo(repo_root)
    calls = []
    report = capability_scenario_verifier.run_capability_scenarios(
        ["comp-foo"], repo_root, test_author=make_test_author(content, calls)
    )
    assert calls, "the injected test_author was never called"
    entry = capability_entry(report, CAPABILITY_ID)
    scenarios = list(field(entry, "scenarios"))
    matching = [s for s in scenarios if field(s, "id") == SCENARIO_ID]
    assert len(matching) == 1, scenarios
    return repo_root, entry, matching[0]


def test_only_skipped_test_is_fail_with_skipped_reason(tmp_path):
    content = (
        "import pytest\n"
        "\n"
        "\n"
        "def test_x():\n"
        "    pytest.skip(\"no browser\")\n"
    )
    repo_root, entry, scenario = run(tmp_path, content)
    assert (repo_root / TEST_PATH).read_text(encoding="utf-8") == content
    assert field(scenario, "kind") == "generated-test"
    assert field(scenario, "result") == "fail"
    assert field(entry, "overall") == "fail"
    reason = optional_field(scenario, "reason")
    assert isinstance(reason, str), scenario
    assert "skipped" in reason


def test_no_test_function_is_fail(tmp_path):
    content = (
        "VALUE = 1\n"
        "\n"
        "\n"
        "def helper():\n"
        "    return VALUE\n"
    )
    _repo_root, _entry, scenario = run(tmp_path, content)
    assert field(scenario, "result") == "fail"


def test_one_passing_one_skipped_is_pass_without_reason(tmp_path):
    content = (
        "import pytest\n"
        "\n"
        "\n"
        "def test_passes():\n"
        "    assert True\n"
        "\n"
        "\n"
        "def test_skips():\n"
        "    pytest.skip(\"no browser\")\n"
    )
    _repo_root, entry, scenario = run(tmp_path, content)
    assert field(scenario, "result") == "pass"
    assert optional_field(scenario, "reason") is None
    if isinstance(scenario, dict):
        assert "reason" not in scenario
    assert field(entry, "overall") == "pass"