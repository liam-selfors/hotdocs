# hotdocs-criterion: sha256:dd0c05d7494443c7eaf5481aedef727e7fa5791eeee4c8263f6c0a0a200e2534
import sys
from pathlib import Path

import pytest

import capability_scenario_verifier


CAP_ID = "P-X"
SCENARIO_ID = "CS-X-001"
GOOD_PATH = "verification/capabilities/P-X/generated-test/test_cs_x_001.py"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def _build_repo(repo_root):
    repo_root.mkdir(parents=True, exist_ok=True)

    # Planted python adapter, so no criterion depends on the tool's own.
    _write(
        repo_root / "gen" / "kind-python" / "kind_python.py",
        "import sys\n"
        "\n"
        "\n"
        "def provision(repo_root):\n"
        "    return {\"ok\": True, \"reason\": \"\", \"versions\": {}, \"lockfile_sha256\": None,\n"
        "            \"interpreter\": sys.executable}\n",
    )

    # Fake test-author module (matches author_test's documented signature/shape).
    _write(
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

    # Fake llm-endpoint module.
    _write(
        repo_root / "gen" / "llm-endpoint" / "llm_endpoint.py",
        "def complete(prompt, model, *, backend=None, **params):\n"
        "    return {\"text\": \"ok\", \"model\": model, \"backend\": \"fake\",\n"
        "            \"model_call_error\": None}\n",
    )

    # Realizing component, unsealed, with its code under gen/foo/.
    _write(
        repo_root / "specs" / "components" / "foo" / "component.md",
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [team]\n"
        "realizes: [" + CAP_ID + "]\n"
        "sealed: false\n"
        "---\n"
        "\n"
        "# Foo\n",
    )
    _write(
        repo_root / "gen" / "foo" / "foo_mod.py",
        "def value():\n"
        "    return 7\n",
    )

    # Capability with one generated-test scenario.
    _write(
        repo_root / "specs" / "product" / "x.md",
        "---\n"
        "id: " + CAP_ID + "\n"
        "title: X\n"
        "status: draft\n"
        "owners: [team]\n"
        "---\n"
        "\n"
        "# X\n"
        "\n"
        "### " + SCENARIO_ID + "\n"
        "\n"
        "Covers: " + CAP_ID + "\n"
        "Kind: generated-test\n"
        "\n"
        "```gherkin\n"
        "Given a foo component\n"
        "When its value is read\n"
        "Then it is seven\n"
        "```\n",
    )


def _make_author(file_value, model_call_error=None, calls=None):
    def author(bundle):
        if calls is not None:
            calls.append(bundle)
        return {"model_call_error": model_call_error, "file": file_value}
    return author


def _run(repo_root, author):
    return capability_scenario_verifier.run_capability_scenarios(
        ["comp-foo"], repo_root, judge=None, test_author=author
    )


def _scenario(report):
    cap = field(report, CAP_ID)
    scenarios = field(cap, "scenarios")
    matches = [s for s in scenarios if field(s, "id") == SCENARIO_ID]
    assert len(matches) == 1, scenarios
    return cap, matches[0]


def test_failing_generated_test_is_fail_and_written(tmp_path):
    repo_root = tmp_path / "repo"
    _build_repo(repo_root)
    calls = []
    author = _make_author(
        {"path": GOOD_PATH, "content": "def test_x():\n    assert False\n"},
        calls=calls,
    )

    report = _run(repo_root, author)

    cap, scenario = _scenario(report)
    assert calls, "test_author was never called"
    assert field(scenario, "result") == "fail"
    assert field(cap, "overall") == "fail"
    written = repo_root / GOOD_PATH
    assert written.is_file()
    assert written.read_text() == "def test_x():\n    assert False\n"


@pytest.mark.parametrize("which", ["dotdot", "absolute", "notverification"])
def test_bad_returned_path_is_fail_and_nothing_written(tmp_path, tmp_path_factory, which):
    repo_root = tmp_path / "repo"
    _build_repo(repo_root)

    if which == "dotdot":
        returned = "../escape.py"
        target = (repo_root / ".." / "escape.py").resolve()
    elif which == "absolute":
        elsewhere = tmp_path_factory.mktemp("elsewhere")
        target = elsewhere / "escape.py"
        returned = str(target)
    else:
        returned = "notverification/x.py"
        target = repo_root / "notverification" / "x.py"

    assert not target.exists()
    calls = []
    author = _make_author(
        {"path": returned, "content": "def test_x():\n    assert True\n"},
        calls=calls,
    )

    report = _run(repo_root, author)

    cap, scenario = _scenario(report)
    assert calls, "test_author was never called"
    assert field(scenario, "result") == "fail"
    assert not target.exists()


@pytest.mark.parametrize("which", ["model_call_error", "no_file"])
def test_model_call_error_or_no_file_is_fail(tmp_path, which):
    repo_root = tmp_path / "repo"
    _build_repo(repo_root)

    if which == "model_call_error":
        author = _make_author(None, model_call_error={"category": "network",
                                                      "message": "connection refused"})
    else:
        author = _make_author(None, model_call_error=None)

    report = _run(repo_root, author)

    cap, scenario = _scenario(report)
    assert field(scenario, "result") == "fail"


def test_passing_test_runs_with_component_code_dir_on_pythonpath(tmp_path):
    repo_root = tmp_path / "repo"
    _build_repo(repo_root)
    content = (
        "import foo_mod\n"
        "\n"
        "\n"
        "def test_x():\n"
        "    assert foo_mod.value() == 7\n"
    )
    author = _make_author({"path": GOOD_PATH, "content": content})

    report = _run(repo_root, author)

    cap, scenario = _scenario(report)
    assert field(scenario, "result") == "pass", scenario
    assert (repo_root / GOOD_PATH).is_file()