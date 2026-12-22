# hotdocs-criterion: sha256:128a46472706d8d75df181fcf17084167c131166f3ea758f3d43a60be67c46e8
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
    path.write_text(text, encoding="utf-8")


def build_repo(repo_root):
    # Planted python adapter, so no criterion depends on the tool's own.
    write(
        repo_root / "gen" / "kind-python" / "kind_python.py",
        "import sys\n"
        "\n"
        "\n"
        "def provision(repo_root):\n"
        "    return {\"ok\": True, \"reason\": \"\", \"versions\": {}, \"lockfile_sha256\": None,\n"
        "            \"interpreter\": sys.executable}\n",
    )

    # A realizing, non-sealed component.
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
        "Given a foo\n"
        "When it runs\n"
        "Then it works\n"
        "```\n",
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
    assert log_path.is_file()
    assert log_path.read_text(encoding="utf-8").count("called") >= 1
    entry = capability_entry(report, "P-X")
    scenarios = list(field(entry, "scenarios"))
    matching = [s for s in scenarios if field(s, "id") == "CS-X-001"]
    assert len(matching) == 1
    return entry, matching[0], repo_root


def test_all_skipped_test_is_fail_with_skipped_reason(tmp_path):
    content = (
        "import pytest\n"
        "\n"
        "\n"
        "def test_x():\n"
        "    pytest.skip(" + repr("no browser") + ")\n"
    )
    entry, scenario, repo_root = run(tmp_path, content)
    assert field(scenario, "result") == "fail"
    assert field(entry, "overall") == "fail"
    assert has_field(scenario, "reason")
    assert "skipped" in field(scenario, "reason")
    # The runner wrote the test itself.
    assert (repo_root / TEST_PATH).read_text(encoding="utf-8") == content


def test_no_test_function_is_fail(tmp_path):
    content = "VALUE = 1\n"
    entry, scenario, _ = run(tmp_path, content)
    assert field(scenario, "result") == "fail"
    assert field(entry, "overall") == "fail"


def test_one_passing_one_skipped_is_pass_without_reason(tmp_path):
    content = (
        "import pytest\n"
        "\n"
        "\n"
        "def test_ok():\n"
        "    assert True\n"
        "\n"
        "\n"
        "def test_skipped():\n"
        "    pytest.skip(" + repr("no browser") + ")\n"
    )
    entry, scenario, _ = run(tmp_path, content)
    assert field(scenario, "result") == "pass"
    assert not has_field(scenario, "reason")
    assert field(entry, "overall") == "pass"