# hotdocs-criterion: sha256:3231af866d35924043fe8e8963d22200f3234af4402df9111b1370b01fc13655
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
    path.write_text(text, encoding="utf-8")


def build_repo(repo_root):
    # The planted python adapter (test spec).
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
        "realizes: [P-X]\n"
        "sealed: false\n"
        "---\n"
        "\n"
        "# Foo\n"
        "\n"
        "A component.\n",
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
        "# P-X\n"
        "\n"
        "### CS-X-001\n"
        "\n"
        "Covers: P-X\n"
        "Kind: generated-test\n"
        "\n"
        "```gherkin\n"
        "Given a foo\n"
        "When it is used\n"
        "Then it works\n"
        "```\n",
    )

    # Fake test-author and llm-endpoint modules (fixtures doc).
    write(
        repo_root / "gen" / "test-author" / "test_author.py",
        "def author_test(bundle, model, seed=0, repo_root=None, llm_backend=None):\n"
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
        "def complete(prompt, model, backend=None, **params):\n"
        "    return {\"text\": \"pass\", \"model\": model, \"backend\": \"fake\",\n"
        "            \"model_call_error\": None}\n",
    )


def make_author(content, log_path):
    def test_author(bundle):
        with open(log_path, "a", encoding="utf-8") as fh:
            fh.write("called\n")
        return {
            "model_call_error": None,
            "file": {"path": TEST_PATH, "content": content},
        }

    return test_author


def run(tmp_path, content):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_repo(repo_root)
    log_path = tmp_path / "author.log"
    report = capability_scenario_verifier.run_capability_scenarios(
        ["comp-foo"], repo_root, judge=None, test_author=make_author(content, log_path)
    )
    assert log_path.is_file(), "the injected test_author was never called"
    cap = field(report, "P-X")
    scenarios = list(field(cap, "scenarios"))
    assert len(scenarios) == 1
    entry = scenarios[0]
    assert field(entry, "id") == "CS-X-001"
    assert field(entry, "kind") == "generated-test"
    return cap, entry


def test_all_skipped_is_fail(tmp_path):
    content = (
        "import pytest\n"
        "\n"
        "\n"
        "def test_x():\n"
        "    pytest.skip(" + repr("no browser") + ")\n"
    )
    cap, entry = run(tmp_path, content)
    assert field(entry, "result") == "fail"
    assert field(cap, "overall") == "fail"
    reason = opt_field(entry, "reason")
    assert reason is not None
    assert "skipped" in reason


def test_no_test_function_is_fail(tmp_path):
    content = "VALUE = 1\n"
    cap, entry = run(tmp_path, content)
    assert field(entry, "result") == "fail"


def test_one_passed_one_skipped_is_pass(tmp_path):
    content = (
        "import pytest\n"
        "\n"
        "\n"
        "def test_passes():\n"
        "    assert True\n"
        "\n"
        "\n"
        "def test_skips():\n"
        "    pytest.skip(" + repr("no browser") + ")\n"
    )
    cap, entry = run(tmp_path, content)
    assert field(entry, "result") == "pass"
    if isinstance(entry, dict):
        assert entry.get("reason") is None
    else:
        assert getattr(entry, "reason", None) is None