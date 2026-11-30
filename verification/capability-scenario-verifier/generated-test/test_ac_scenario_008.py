# hotdocs-criterion: sha256:44868b31bb9303dfa83e1ebfde75fac6a50f472c252b92c5f4aa711149f9804a
import os
import tempfile
from pathlib import Path

import pytest

import capability_scenario_verifier


CAP_ID = "P-X"
SCENARIO_ID = "CS-X-001"
GOOD_PATH = "verification/capabilities/P-X/generated-test/test_cs_x_001.py"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _write(path, text):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def _build_repo(repo_root, foo_code=None):
    repo_root = Path(repo_root)
    repo_root.mkdir(parents=True, exist_ok=True)

    # The planted python adapter.
    _write(
        repo_root / "gen" / "kind-python" / "kind_python.py",
        "import sys\n"
        "\n"
        "\n"
        "def provision(repo_root):\n"
        "    return {\"ok\": True, \"reason\": \"\", \"versions\": {}, \"lockfile_sha256\": None,\n"
        "            \"interpreter\": sys.executable}\n",
    )

    # Fake test-author module (flat shape).
    _write(
        repo_root / "gen" / "test-author" / "test_author.py",
        "GATE_VERSION = " + repr("generated_test@3.0.0") + "\n"
        "\n"
        "\n"
        "def author_test(bundle, model, seed=0, *, repo_root=None, llm_backend=None):\n"
        "    return {\n"
        "        \"component_id\": " + repr("comp-foo") + ",\n"
        "        \"criterion_id\": bundle[\"criterion_id\"],\n"
        "        \"model\": model,\n"
        "        \"seed\": seed,\n"
        "        \"prompt_version\": " + repr("v1") + ",\n"
        "        \"cache_hit\": False,\n"
        "        \"file\": {\"path\": " + repr(GOOD_PATH) + ", \"content\": "
        + repr("def test_x():\n    assert True\n") + "},\n"
        "        \"model_call_error\": None,\n"
        "        \"repair_attempts\": 0,\n"
        "        \"probe_findings\": [],\n"
        "    }\n",
    )

    # Fake llm-endpoint module (flat shape).
    _write(
        repo_root / "gen" / "llm-endpoint" / "llm_endpoint.py",
        "def complete(prompt, model, *, backend=None, **params):\n"
        "    return {\"text\": " + repr("ok") + ", \"model\": model, \"backend\": "
        + repr("fake") + ", \"model_call_error\": None}\n",
    )

    # A realizing component.
    _write(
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
    if foo_code is None:
        foo_code = "def value():\n    return 1\n"
    _write(repo_root / "gen" / "foo" / "foo_mod.py", foo_code)

    # The capability.
    _write(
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
    return repo_root


def _result(file, model_call_error=None):
    return {
        "component_id": "comp-foo",
        "criterion_id": SCENARIO_ID,
        "model": "fake-model",
        "seed": 0,
        "prompt_version": "v1",
        "cache_hit": False,
        "file": file,
        "model_call_error": model_call_error,
        "repair_attempts": 0,
        "probe_findings": [],
    }


def _author_returning(outcome):
    def test_author(bundle):
        return outcome
    return test_author


def _run(repo_root, test_author):
    report = capability_scenario_verifier.run_capability_scenarios(
        ["comp-foo"], Path(repo_root), judge=None, test_author=test_author
    )
    entry = field(report, CAP_ID)
    scenarios = list(field(entry, "scenarios"))
    matching = [s for s in scenarios if field(s, "id") == SCENARIO_ID]
    assert len(matching) == 1, scenarios
    return entry, matching[0]


def test_failing_generated_test_is_fail_and_file_written(tmp_path):
    repo_root = _build_repo(tmp_path / "repo")
    author = _author_returning(
        _result({"path": GOOD_PATH, "content": "def test_x():\n    assert False\n"})
    )
    entry, scenario = _run(repo_root, author)
    assert field(scenario, "result") == "fail"
    assert field(entry, "overall") == "fail"
    written = repo_root / GOOD_PATH
    assert written.is_file()
    assert written.read_text() == "def test_x():\n    assert False\n"


@pytest.mark.parametrize("variant", ["dotdot", "absolute", "notverification"])
def test_bad_path_is_fail_and_nothing_written(tmp_path, variant):
    repo_root = _build_repo(tmp_path / "repo")
    if variant == "dotdot":
        returned = "../escape.py"
        target = (repo_root / returned).resolve()
    elif variant == "absolute":
        outside = Path(tempfile.mkdtemp(dir=str(tmp_path), prefix="outside_"))
        target = outside / "escape.py"
        returned = str(target)
    else:
        returned = "notverification/x.py"
        target = repo_root / returned
    assert not target.exists()

    author = _author_returning(
        _result({"path": returned, "content": "def test_x():\n    assert True\n"})
    )
    entry, scenario = _run(repo_root, author)
    assert field(scenario, "result") == "fail"
    assert not target.exists()
    assert not os.path.lexists(str(target))


@pytest.mark.parametrize("variant", ["model_call_error", "no_file"])
def test_model_call_error_or_no_file_is_fail(tmp_path, variant):
    repo_root = _build_repo(tmp_path / "repo")
    if variant == "model_call_error":
        outcome = _result(None, {"category": "network", "message": "backend unreachable"})
    else:
        outcome = _result(None, None)
    entry, scenario = _run(repo_root, _author_returning(outcome))
    assert field(scenario, "result") == "fail"


def test_passing_test_runs_with_component_code_on_pythonpath(tmp_path):
    repo_root = _build_repo(
        tmp_path / "repo", foo_code="def value():\n    return 7\n"
    )
    content = (
        "import foo_mod\n"
        "\n"
        "\n"
        "def test_x():\n"
        "    assert foo_mod.value() == 7\n"
    )
    author = _author_returning(_result({"path": GOOD_PATH, "content": content}))
    entry, scenario = _run(repo_root, author)
    assert field(scenario, "result") == "pass"
    assert (repo_root / GOOD_PATH).is_file()