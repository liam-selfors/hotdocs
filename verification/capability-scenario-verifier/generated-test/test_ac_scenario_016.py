# hotdocs-criterion: sha256:d9a022506ce0188a45d7376935b3237264ddc350fb16d4dea741e1e90f4827b8
import sys
from pathlib import Path

import capability_scenario_verifier


TEST_PATH = "verification/capabilities/P-X/generated-test/test_cs_x_001.py"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def has_field(value, name):
    if isinstance(value, dict):
        return name in value and value[name] is not None
    return getattr(value, name, None) is not None


def capability_entry(report, capability_id):
    if isinstance(report, dict):
        return report[capability_id]
    try:
        return report[capability_id]
    except (TypeError, KeyError):
        return getattr(report, capability_id)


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

    # Realizing component.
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
    write(repo_root / "gen" / "foo" / "foo.py", "def value():\n    return 1\n")

    # Capability with one generated-test scenario.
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
        "Given a foo\n"
        "When it runs\n"
        "Then it works\n"
        "```\n",
    )

    # Fake dependencies, never expected to be used with an injected test_author.
    write(
        repo_root / "gen" / "test-author" / "test_author.py",
        "def author_test(bundle, model, seed=0, repo_root=None, llm_backend=None):\n"
        "    return {\"component_id\": \"comp-foo\", \"criterion_id\": bundle[\"criterion_id\"],\n"
        "            \"model\": model, \"seed\": seed, \"prompt_version\": \"v1\",\n"
        "            \"cache_hit\": False,\n"
        "            \"file\": {\"path\": " + repr(TEST_PATH) + ",\n"
        "                     \"content\": \"def test_x():\\n    assert True\\n\"},\n"
        "            \"model_call_error\": None, \"repair_attempts\": 0,\n"
        "            \"probe_findings\": []}\n",
    )
    write(
        repo_root / "gen" / "llm-endpoint" / "llm_endpoint.py",
        "def complete(prompt, model, backend=None, **params):\n"
        "    return {\"text\": \"pass\", \"model\": model, \"backend\": \"fake\",\n"
        "            \"model_call_error\": None}\n",
    )


def run_with_content(tmp_path, content):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_repo(repo_root)
    calls = []

    def test_author(bundle):
        calls.append(bundle)
        return {"model_call_error": None, "file": {"path": TEST_PATH, "content": content}}

    report = capability_scenario_verifier.run_capability_scenarios(
        ["comp-foo"], repo_root, judge=None, test_author=test_author
    )
    assert len(calls) == 1
    cap = capability_entry(report, "P-X")
    scenarios = list(field(cap, "scenarios"))
    assert len(scenarios) == 1
    entry = scenarios[0]
    assert field(entry, "id") == "CS-X-001"
    return cap, entry


def test_only_skipped_test_is_fail(tmp_path):
    content = (
        "import pytest\n"
        "\n"
        "\n"
        "def test_x():\n"
        "    pytest.skip(" + repr("no browser") + ")\n"
    )
    cap, entry = run_with_content(tmp_path, content)
    assert field(entry, "result") == "fail"
    assert field(cap, "overall") == "fail"
    assert "skipped" in str(field(entry, "reason"))


def test_no_test_function_is_fail(tmp_path):
    content = "VALUE = 1\n"
    cap, entry = run_with_content(tmp_path, content)
    assert field(entry, "result") == "fail"


def test_one_passing_one_skipped_is_pass(tmp_path):
    content = (
        "import pytest\n"
        "\n"
        "\n"
        "def test_ok():\n"
        "    assert True\n"
        "\n"
        "\n"
        "def test_skip():\n"
        "    pytest.skip(" + repr("no browser") + ")\n"
    )
    cap, entry = run_with_content(tmp_path, content)
    assert field(entry, "result") == "pass"
    assert not has_field(entry, "reason")