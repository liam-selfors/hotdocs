# hotdocs-criterion: sha256:4477eaa8eba24d974bee03fdcddbb572ed9b21588297a70b18b4ec875151f9ea
import sys
from pathlib import Path

import capability_scenario_verifier


TEST_PATH = "verification/capabilities/P-X/generated-test/test_cs_x_001.py"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def opt_field(value, name):
    if isinstance(value, dict):
        return value.get(name)
    return getattr(value, name, None)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def build_repo(repo_root):
    repo_root = Path(repo_root)

    # Planted python kind adapter, as the test spec gives it.
    write(
        repo_root / "gen" / "kind-python" / "kind_python.py",
        "import sys\n"
        "\n"
        "\n"
        "def provision(repo_root):\n"
        "    return {\"ok\": True, \"reason\": \"\", \"versions\": {}, \"lockfile_sha256\": None,\n"
        "            \"interpreter\": sys.executable}\n",
    )

    # Fake test-author and llm-endpoint modules (never needed: test_author is injected).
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
        "        \"file\": {\"path\": " + repr(TEST_PATH) + ", \"content\": "
        + repr("def test_x():\n    assert True\n") + "},\n"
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

    # A component realizing the capability.
    write(
        repo_root / "specs" / "components" / "foo" / "component.md",
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [team]\n"
        "realizes: [P-X]\n"
        "sealed: false\n"
        "---\n"
        "\n"
        "# Foo\n",
    )
    write(repo_root / "gen" / "foo" / "foo.py", "VALUE = 1\n")

    # The capability with one generated-test scenario.
    write(
        repo_root / "specs" / "product" / "x.md",
        "---\n"
        "id: P-X\n"
        "title: X\n"
        "status: draft\n"
        "owners: [team]\n"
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
    return repo_root


def make_author(content):
    def test_author(bundle):
        return {"model_call_error": None,
                "file": {"path": TEST_PATH, "content": content}}
    return test_author


def run(repo_root, content):
    report = capability_scenario_verifier.run_capability_scenarios(
        ["comp-foo"], repo_root, judge=None, test_author=make_author(content)
    )
    cap = field(report, "P-X") if not isinstance(report, dict) else report["P-X"]
    scenarios = field(cap, "scenarios")
    assert len(scenarios) == 1
    entry = scenarios[0]
    assert field(entry, "id") == "CS-X-001"
    return cap, entry


def test_only_skipped_test_is_fail(tmp_path):
    repo_root = build_repo(tmp_path / "repo")
    content = (
        "import pytest\n"
        "\n"
        "\n"
        "def test_needs_browser():\n"
        "    pytest.skip(" + repr("no browser") + ")\n"
    )
    cap, entry = run(repo_root, content)
    assert field(entry, "result") == "fail"
    assert field(cap, "overall") == "fail"
    reason = opt_field(entry, "reason")
    assert reason is not None
    assert "skipped" in reason


def test_no_test_function_is_fail(tmp_path):
    repo_root = build_repo(tmp_path / "repo")
    content = "VALUE = 1\n"
    cap, entry = run(repo_root, content)
    assert field(entry, "result") == "fail"


def test_one_passing_one_skipped_is_pass(tmp_path):
    repo_root = build_repo(tmp_path / "repo")
    content = (
        "import pytest\n"
        "\n"
        "\n"
        "def test_passes():\n"
        "    assert True\n"
        "\n"
        "\n"
        "def test_skipped():\n"
        "    pytest.skip(" + repr("no browser") + ")\n"
    )
    cap, entry = run(repo_root, content)
    assert field(entry, "result") == "pass"
    if isinstance(entry, dict):
        assert entry.get("reason") is None
    else:
        assert getattr(entry, "reason", None) is None