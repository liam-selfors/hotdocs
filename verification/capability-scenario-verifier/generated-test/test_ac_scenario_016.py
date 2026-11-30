# hotdocs-criterion: sha256:aee2fb942c74f022fd39d96fe31d72ef5ba836cfe97415c0237c46cf7676d72b
"""AC-SCENARIO-016: a generated-test scenario is decided by what its test
actually ran. A run whose tests were all skipped, or that collected none,
checked nothing and is a fail; a run with at least one passing test is a
pass even when another test in it was skipped (R-SCENARIO-005, D402)."""

import sys
from pathlib import Path

import capability_scenario_verifier


TEST_PATH = "verification/capabilities/P-X/generated-test/test_cs_x_001.py"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def optional_field(value, name):
    if isinstance(value, dict):
        return value.get(name)
    return getattr(value, name, None)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def build_repo(repo_root):
    # The component realizing P-X, unsealed, with its code under gen/foo/.
    write(
        repo_root / "specs" / "components" / "foo" / "component.md",
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [team-a]\n"
        "realizes: [P-X]\n"
        "sealed: false\n"
        "---\n"
        "\n"
        "# Foo\n"
        "\n"
        "A fixture component.\n",
    )
    write(repo_root / "gen" / "foo" / "foo.py", "VALUE = 1\n")

    # The capability, with one generated-test scenario.
    write(
        repo_root / "specs" / "product" / "x.md",
        "---\n"
        "id: P-X\n"
        "title: Capability X\n"
        "status: draft\n"
        "owners: [team-a]\n"
        "---\n"
        "\n"
        "# Capability X\n"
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

    # The planted python kind adapter, so nothing depends on the tool's own.
    write(
        repo_root / "gen" / "kind-python" / "kind_python.py",
        "import sys\n"
        "\n"
        "\n"
        "def provision(repo_root):\n"
        "    return {\"ok\": True, \"reason\": \"\", \"versions\": {}, \"lockfile_sha256\": None,\n"
        "            \"interpreter\": sys.executable}\n",
    )

    # Small fakes for test-author and llm-endpoint; the injected callable
    # below is what this run uses, but the fakes keep the run off any model.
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
        "    return {\"text\": \"PASS\", \"model\": model, \"backend\": \"fake\",\n"
        "            \"model_call_error\": None}\n",
    )


def make_test_author(content, calls):
    def test_author(bundle):
        calls.append(bundle)
        return {"model_call_error": None, "file": {"path": TEST_PATH, "content": content}}

    return test_author


def run_with(tmp_path, content):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_repo(repo_root)
    calls = []
    report = capability_scenario_verifier.run_capability_scenarios(
        ["comp-foo"], repo_root, judge=None, test_author=make_test_author(content, calls)
    )
    assert len(calls) >= 1, "the injected test_author was never called"
    capability = field(report, "P-X")
    scenarios = list(field(capability, "scenarios"))
    matching = [s for s in scenarios if field(s, "id") == "CS-X-001"]
    assert len(matching) == 1, "expected exactly one CS-X-001 entry, got " + repr(scenarios)
    return repo_root, capability, matching[0]


def test_all_skipped_test_is_a_fail_with_skipped_reason(tmp_path):
    content = (
        "import pytest\n"
        "\n"
        "\n"
        "def test_needs_browser():\n"
        "    pytest.skip(\"no browser\")\n"
    )
    repo_root, capability, entry = run_with(tmp_path, content)

    # The runner wrote the test it ran.
    assert (repo_root / TEST_PATH).is_file()

    assert field(entry, "kind") == "generated-test"
    assert field(entry, "result") == "fail"
    assert field(capability, "overall") == "fail"
    reason = optional_field(entry, "reason")
    assert reason is not None, "a fail entry must carry a reason"
    assert "skipped" in str(reason)


def test_file_with_no_test_function_is_a_fail(tmp_path):
    content = (
        "VALUE = 1\n"
        "\n"
        "\n"
        "def helper():\n"
        "    return VALUE\n"
    )
    _repo_root, capability, entry = run_with(tmp_path, content)

    assert field(entry, "result") == "fail"
    assert field(capability, "overall") == "fail"


def test_one_passing_and_one_skipped_is_a_pass_without_reason(tmp_path):
    content = (
        "import pytest\n"
        "\n"
        "\n"
        "def test_works():\n"
        "    assert 1 + 1 == 2\n"
        "\n"
        "\n"
        "def test_needs_browser():\n"
        "    pytest.skip(\"no browser\")\n"
    )
    _repo_root, capability, entry = run_with(tmp_path, content)

    assert field(entry, "result") == "pass"
    assert field(capability, "overall") == "pass"
    if isinstance(entry, dict):
        assert "reason" not in entry or entry["reason"] is None
    else:
        assert getattr(entry, "reason", None) is None