# hotdocs-criterion: sha256:8f5373dbcfbe63ecac7a3fbc65b2b3b579f0564a80cfc3c9be18f98c5ac69612
import sys
from pathlib import Path

import pytest

import capability_scenario_verifier


TEST_PATH = "verification/capabilities/P-X/generated-test/test_cs_x_001.py"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def has_field(value, name):
    if isinstance(value, dict):
        return name in value
    return hasattr(value, name)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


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

    # A realizing, unsealed component.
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
        "A fixture component.\n",
    )
    write(repo_root / "gen" / "foo" / "foo.py", "def foo():\n    return 1\n")

    # The capability with one generated-test scenario.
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


def make_test_author(content, log_path):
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
        ["comp-foo"], repo_root, test_author=make_test_author(content, log_path)
    )
    assert log_path.is_file(), "test_author was never called"
    cap = field(report, "P-X") if not isinstance(report, dict) else report["P-X"]
    scenarios = field(cap, "scenarios")
    assert len(scenarios) == 1
    entry = scenarios[0]
    assert field(entry, "id") == "CS-X-001"
    assert field(entry, "kind") == "generated-test"
    return cap, entry


def test_all_skipped_test_is_fail(tmp_path):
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
    assert has_field(entry, "reason")
    reason = field(entry, "reason")
    assert reason is not None
    assert "skipped" in str(reason)


def test_no_test_function_is_fail(tmp_path):
    content = "x = 1\n"
    cap, entry = run(tmp_path, content)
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
    cap, entry = run(tmp_path, content)
    assert field(entry, "result") == "pass"
    if has_field(entry, "reason"):
        assert field(entry, "reason") is None