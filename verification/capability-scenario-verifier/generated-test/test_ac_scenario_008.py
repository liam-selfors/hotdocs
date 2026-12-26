# hotdocs-criterion: sha256:a8842eaa924d8e5ac1a4af83047d7fb20c3edff94d0e05458f11112aa9d49849
import os
import sys
from pathlib import Path

import pytest

import capability_scenario_verifier


SCENARIO_ID = "CS-X-001"
CAPABILITY_ID = "P-X"
GOOD_PATH = "verification/capabilities/P-X/generated-test/test_cs_x_001.py"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def build_repo(repo_root):
    repo_root.mkdir(parents=True, exist_ok=True)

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

    # The realizing component and its code.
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
        repo_root / "gen" / "foo" / "foo_mod.py",
        "def value():\n"
        "    return 7\n",
    )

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
        "Given a foo module\n"
        "When value is called\n"
        "Then it returns 7\n"
        "```\n",
    )

    # Small fake dependency modules, at the documented paths.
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
        "        \"file\": {\"path\": " + repr(GOOD_PATH) + ",\n"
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
    return repo_root


def make_author(log_path, file_value, model_call_error=None):
    def test_author(bundle):
        try:
            sid = bundle["scenario_id"] if isinstance(bundle, dict) else getattr(bundle, "scenario_id")
        except (KeyError, AttributeError):
            sid = None
        with open(log_path, "a", encoding="utf-8") as fh:
            fh.write(repr(sid) + "\n")
        return {
            "component_id": "comp-foo",
            "criterion_id": sid,
            "model": "m",
            "seed": 0,
            "prompt_version": "v1",
            "cache_hit": False,
            "file": file_value,
            "model_call_error": model_call_error,
            "repair_attempts": 0,
            "probe_findings": [],
        }

    return test_author


def run(repo_root, author):
    report = capability_scenario_verifier.run_capability_scenarios(
        ["comp-foo"], repo_root, judge=None, test_author=author
    )
    cap = field(report, CAPABILITY_ID)
    scenarios = field(cap, "scenarios")
    matching = [s for s in scenarios if field(s, "id") == SCENARIO_ID]
    assert len(matching) == 1, scenarios
    return cap, matching[0]


def test_failing_test_fails_and_is_written(tmp_path):
    repo_root = build_repo(tmp_path / "repo")
    log = tmp_path / "author.log"
    content = "def test_x():\n    assert False\n"
    author = make_author(log, {"path": GOOD_PATH, "content": content})

    cap, scenario = run(repo_root, author)

    assert log.is_file() and log.read_text(encoding="utf-8").strip() != ""
    assert field(scenario, "result") == "fail"
    assert field(cap, "overall") == "fail"
    written = repo_root / GOOD_PATH
    assert written.is_file()
    assert written.read_text(encoding="utf-8") == content


@pytest.mark.parametrize("which", ["dotdot", "absolute", "notverification"])
def test_bad_path_fails_and_writes_nothing(tmp_path, tmp_path_factory, which):
    repo_root = build_repo(tmp_path / "repo")
    log = tmp_path / "author.log"
    if which == "dotdot":
        returned = "../escape.py"
        target = (repo_root / returned).resolve()
    elif which == "absolute":
        outside = tmp_path_factory.mktemp("outside")
        target = outside / "escape.py"
        returned = str(target)
    else:
        returned = "notverification/x.py"
        target = repo_root / returned
    assert not target.exists()

    author = make_author(
        log, {"path": returned, "content": "def test_x():\n    assert True\n"}
    )
    cap, scenario = run(repo_root, author)

    assert field(scenario, "result") == "fail"
    assert not target.exists()
    assert not os.path.lexists(str(target))


def test_model_call_error_fails(tmp_path):
    repo_root = build_repo(tmp_path / "repo")
    log = tmp_path / "author.log"
    author = make_author(
        log,
        {"path": GOOD_PATH, "content": "def test_x():\n    assert True\n"},
        model_call_error={"category": "network", "message": "connection refused"},
    )
    cap, scenario = run(repo_root, author)
    assert field(scenario, "result") == "fail"


def test_no_file_fails(tmp_path):
    repo_root = build_repo(tmp_path / "repo")
    log = tmp_path / "author.log"
    author = make_author(log, None)
    cap, scenario = run(repo_root, author)
    assert field(scenario, "result") == "fail"


def test_realizing_code_dir_on_pythonpath_passes(tmp_path):
    repo_root = build_repo(tmp_path / "repo")
    log = tmp_path / "author.log"
    content = (
        "import foo_mod\n"
        "\n"
        "\n"
        "def test_x():\n"
        "    assert foo_mod.value() == 7\n"
    )
    author = make_author(log, {"path": GOOD_PATH, "content": content})

    cap, scenario = run(repo_root, author)

    assert field(scenario, "result") == "pass", scenario
    assert (repo_root / GOOD_PATH).is_file()