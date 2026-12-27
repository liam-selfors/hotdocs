# hotdocs-criterion: sha256:7c97aa42d6c0e2bc1958d160da499c5be006da7c6cea9c6d63f7fe0fa5a552e7
import sys
from pathlib import Path

import pytest

import capability_scenario_verifier


CAP_ID = "P-X"
SCENARIO_ID = "CS-X-001"
DEFAULT_PATH = "verification/capabilities/P-X/generated-test/test_cs_x_001.py"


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

    # A realizing, unsealed component with its code under gen/foo/.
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
        "owners: [team-a]\n"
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
        "When its value is read\n"
        "Then the value is seven\n"
        "```\n",
    )

    # Small fake dependency modules at the documented paths.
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
        "        \"file\": {\"path\": " + repr(DEFAULT_PATH) + ",\n"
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


def make_author(file_value, model_call_error=None):
    def test_author(bundle):
        return {
            "component_id": "comp-foo",
            "criterion_id": SCENARIO_ID,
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
    return capability_scenario_verifier.run_capability_scenarios(
        ["comp-foo"], repo_root, judge=None, test_author=author
    )


def scenario_entry(report):
    cap = field(report, CAP_ID)
    scenarios = list(field(cap, "scenarios"))
    matching = [s for s in scenarios if field(s, "id") == SCENARIO_ID]
    assert len(matching) == 1, scenarios
    return cap, matching[0]


def test_failing_test_is_fail_and_file_written(tmp_path):
    repo_root = build_repo(tmp_path / "repo")
    content = "def test_x():\n    assert False\n"
    report = run(repo_root, make_author({"path": DEFAULT_PATH, "content": content}))
    cap, entry = scenario_entry(report)
    assert field(entry, "result") == "fail"
    assert field(cap, "overall") == "fail"
    written = repo_root / DEFAULT_PATH
    assert written.is_file()
    assert written.read_text(encoding="utf-8") == content


@pytest.mark.parametrize("which", ["dotdot", "absolute", "notverification"])
def test_bad_path_is_fail_and_nothing_written(tmp_path, which):
    repo_root = build_repo(tmp_path / "repo")
    outside = tmp_path / "outside"
    outside.mkdir()
    if which == "dotdot":
        returned = "../escape.py"
        target = tmp_path / "escape.py"
    elif which == "absolute":
        target = outside / "escape.py"
        returned = str(target)
    else:
        returned = "notverification/x.py"
        target = repo_root / "notverification" / "x.py"
    assert not target.exists()
    content = "def test_x():\n    assert True\n"
    report = run(repo_root, make_author({"path": returned, "content": content}))
    cap, entry = scenario_entry(report)
    assert field(entry, "result") == "fail"
    assert field(cap, "overall") == "fail"
    assert not target.exists()


@pytest.mark.parametrize("which", ["model_call_error", "no_file"])
def test_model_call_error_or_no_file_is_fail(tmp_path, which):
    repo_root = build_repo(tmp_path / "repo")
    if which == "model_call_error":
        author = make_author(None, {"category": "network", "message": "backend unreachable"})
    else:
        author = make_author(None, None)
    report = run(repo_root, author)
    cap, entry = scenario_entry(report)
    assert field(entry, "result") == "fail"
    assert field(cap, "overall") == "fail"


def test_component_code_dir_is_on_pythonpath(tmp_path):
    repo_root = build_repo(tmp_path / "repo")
    content = (
        "import foo_mod\n"
        "\n"
        "\n"
        "def test_x():\n"
        "    assert foo_mod.value() == 7\n"
    )
    report = run(repo_root, make_author({"path": DEFAULT_PATH, "content": content}))
    cap, entry = scenario_entry(report)
    assert field(entry, "result") == "pass", entry
    assert field(cap, "overall") == "pass"
    assert (repo_root / DEFAULT_PATH).is_file()