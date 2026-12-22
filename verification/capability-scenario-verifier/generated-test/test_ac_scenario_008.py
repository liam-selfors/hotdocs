# hotdocs-criterion: sha256:0d0ba902a29b3f66b174bbb293b6edf621435336e2b07b613a8cb31eeb9f21de
import sys
from pathlib import Path

import pytest

import capability_scenario_verifier


GOOD_PATH = "verification/capabilities/P-X/generated-test/test_cs_x_001.py"
PASSING_TEST = "def test_x():\n    assert True\n"
FAILING_TEST = "def test_x():\n    assert False\n"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def capability_entry(report, capability_id):
    if isinstance(report, dict):
        return report[capability_id]
    try:
        return report[capability_id]
    except (TypeError, KeyError):
        return getattr(report, capability_id)


def scenario_entry(entry, scenario_id):
    scenarios = field(entry, "scenarios")
    matches = [s for s in scenarios if field(s, "id") == scenario_id]
    assert len(matches) == 1, scenarios
    return matches[0]


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


KIND_PYTHON_SOURCE = (
    "import sys\n"
    "\n"
    "\n"
    "def provision(repo_root):\n"
    "    return {\"ok\": True, \"reason\": \"\", \"versions\": {}, \"lockfile_sha256\": None,\n"
    "            \"interpreter\": sys.executable}\n"
)


def build_repo(repo_root, foo_mod_source=None):
    repo_root.mkdir(parents=True, exist_ok=True)
    write(repo_root / "gen" / "kind-python" / "kind_python.py", KIND_PYTHON_SOURCE)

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
        "A component realizing P-X.\n",
    )
    if foo_mod_source is None:
        foo_mod_source = "def value():\n    return 7\n"
    write(repo_root / "gen" / "foo" / "foo_mod.py", foo_mod_source)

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
        "Given a foo component\n"
        "When its value is read\n"
        "Then the value is seven\n"
        "```\n",
    )
    return repo_root


def make_author(result):
    def test_author(bundle):
        return result

    return test_author


def run(repo_root, result):
    return capability_scenario_verifier.run_capability_scenarios(
        ["comp-foo"], repo_root, judge=None, test_author=make_author(result)
    )


def test_failing_test_is_fail_and_file_written(tmp_path):
    repo_root = build_repo(tmp_path / "repo")
    result = {
        "model_call_error": None,
        "file": {"path": GOOD_PATH, "content": FAILING_TEST},
    }
    report = run(repo_root, result)
    entry = capability_entry(report, "P-X")
    scenario = scenario_entry(entry, "CS-X-001")
    assert field(scenario, "result") == "fail"
    assert field(entry, "overall") == "fail"
    written = repo_root / GOOD_PATH
    assert written.is_file()
    assert written.read_text(encoding="utf-8") == FAILING_TEST


def test_parent_escape_path_is_fail_and_not_written(tmp_path):
    repo_root = build_repo(tmp_path / "repo")
    result = {
        "model_call_error": None,
        "file": {"path": "../escape.py", "content": PASSING_TEST},
    }
    report = run(repo_root, result)
    entry = capability_entry(report, "P-X")
    scenario = scenario_entry(entry, "CS-X-001")
    assert field(scenario, "result") == "fail"
    assert not (repo_root / ".." / "escape.py").exists()
    assert not (tmp_path / "escape.py").exists()


def test_absolute_path_is_fail_and_not_written(tmp_path, tmp_path_factory):
    repo_root = build_repo(tmp_path / "repo")
    outside = tmp_path_factory.mktemp("outside_escape")
    target = (outside / "escape.py").resolve()
    assert target.is_absolute()
    result = {
        "model_call_error": None,
        "file": {"path": str(target), "content": PASSING_TEST},
    }
    report = run(repo_root, result)
    entry = capability_entry(report, "P-X")
    scenario = scenario_entry(entry, "CS-X-001")
    assert field(scenario, "result") == "fail"
    assert not target.exists()


def test_path_not_under_verification_is_fail_and_not_written(tmp_path):
    repo_root = build_repo(tmp_path / "repo")
    result = {
        "model_call_error": None,
        "file": {"path": "notverification/x.py", "content": PASSING_TEST},
    }
    report = run(repo_root, result)
    entry = capability_entry(report, "P-X")
    scenario = scenario_entry(entry, "CS-X-001")
    assert field(scenario, "result") == "fail"
    assert not (repo_root / "notverification" / "x.py").exists()


@pytest.mark.parametrize(
    "result",
    [
        {
            "model_call_error": {"category": "network", "message": "backend unreachable"},
            "file": None,
        },
        {"model_call_error": None, "file": None},
    ],
    ids=["model_call_error", "no_file"],
)
def test_model_call_error_or_no_file_is_fail(tmp_path, result):
    repo_root = build_repo(tmp_path / "repo")
    report = run(repo_root, result)
    entry = capability_entry(report, "P-X")
    scenario = scenario_entry(entry, "CS-X-001")
    assert field(scenario, "result") == "fail"


def test_realizing_component_code_dir_is_on_pythonpath(tmp_path):
    repo_root = build_repo(
        tmp_path / "repo", foo_mod_source="def value():\n    return 7\n"
    )
    content = (
        "import foo_mod\n"
        "\n"
        "\n"
        "def test_x():\n"
        "    assert foo_mod.value() == 7\n"
    )
    result = {
        "model_call_error": None,
        "file": {"path": GOOD_PATH, "content": content},
    }
    report = run(repo_root, result)
    entry = capability_entry(report, "P-X")
    scenario = scenario_entry(entry, "CS-X-001")
    assert field(scenario, "result") == "pass"
    assert (repo_root / GOOD_PATH).is_file()