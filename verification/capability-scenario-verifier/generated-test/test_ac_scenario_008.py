# hotdocs-criterion: sha256:d95255031b22227d71b6894d30c7460da3d8ca476794c7b70948696c4bb22ad4
import sys
from pathlib import Path

import pytest

import capability_scenario_verifier


VALID_PATH = "verification/capabilities/P-X/generated-test/test_cs_x_001.py"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def entry(report, key):
    if isinstance(report, dict):
        return report[key]
    try:
        return report[key]
    except (TypeError, KeyError):
        return getattr(report, key)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def build_repo(repo_root, with_foo_mod=False):
    repo_root.mkdir(parents=True, exist_ok=True)

    # planted python kind adapter
    write(
        repo_root / "gen" / "kind-python" / "kind_python.py",
        "import sys\n"
        "\n"
        "\n"
        "def provision(repo_root):\n"
        "    return {\"ok\": True, \"reason\": \"\", \"versions\": {}, \"lockfile_sha256\": None,\n"
        "            \"interpreter\": sys.executable}\n",
    )

    # fake test-author (never used: a test_author callable is injected)
    write(
        repo_root / "gen" / "test-author" / "test_author.py",
        "def author_test(bundle, model, seed=0, *, repo_root=None, llm_backend=None):\n"
        "    cid = bundle[" + repr("criterion_id") + "]\n"
        "    return {\n"
        "        \"component_id\": \"comp-foo\",\n"
        "        \"criterion_id\": cid,\n"
        "        \"model\": model,\n"
        "        \"seed\": seed,\n"
        "        \"prompt_version\": \"v1\",\n"
        "        \"cache_hit\": False,\n"
        "        \"file\": {\"path\": " + repr(VALID_PATH) + ", \"content\": "
        + repr("def test_x():\n    assert True\n") + "},\n"
        "        \"model_call_error\": None,\n"
        "        \"repair_attempts\": 0,\n"
        "        \"probe_findings\": [],\n"
        "    }\n",
    )

    # fake llm-endpoint
    write(
        repo_root / "gen" / "llm-endpoint" / "llm_endpoint.py",
        "def complete(prompt, model, *, backend=None, **params):\n"
        "    return {\"text\": \"ok\", \"model\": model, \"backend\": \"fake\",\n"
        "            \"model_call_error\": None}\n",
    )

    # realizing component
    write(
        repo_root / "specs" / "components" / "foo" / "component.md",
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [a]\n"
        "realizes: [P-X]\n"
        "sealed: false\n"
        "---\n"
        "\n"
        "# Foo\n",
    )
    (repo_root / "gen" / "foo").mkdir(parents=True, exist_ok=True)
    if with_foo_mod:
        write(
            repo_root / "gen" / "foo" / "foo_mod.py",
            "def value():\n    return 7\n",
        )
    else:
        write(repo_root / "gen" / "foo" / "foo_mod.py", "def value():\n    return 0\n")

    # capability
    write(
        repo_root / "specs" / "product" / "x.md",
        "---\n"
        "id: P-X\n"
        "title: X\n"
        "status: draft\n"
        "owners: [a]\n"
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


def make_author(outcome):
    def test_author(bundle):
        return outcome
    return test_author


def run(repo_root, outcome):
    report = capability_scenario_verifier.run_capability_scenarios(
        ["comp-foo"], repo_root, judge=None, test_author=make_author(outcome)
    )
    cap = entry(report, "P-X")
    scenarios = list(field(cap, "scenarios"))
    sc = next(s for s in scenarios if field(s, "id") == "CS-X-001")
    return cap, sc


def test_failing_test_is_fail_and_written(tmp_path):
    repo_root = build_repo(tmp_path / "repo")
    content = "def test_x():\n    assert False\n"
    outcome = {"model_call_error": None, "file": {"path": VALID_PATH, "content": content}}
    cap, sc = run(repo_root, outcome)
    assert field(sc, "result") == "fail"
    assert field(cap, "overall") == "fail"
    written = repo_root / VALID_PATH
    assert written.is_file()
    assert written.read_text() == content


@pytest.mark.parametrize("kind", ["dotdot", "absolute", "notverification"])
def test_bad_path_is_fail_and_nothing_written(tmp_path, tmp_path_factory, kind):
    repo_root = build_repo(tmp_path / "repo")
    if kind == "dotdot":
        returned = "../escape.py"
        target = (repo_root / returned).resolve()
    elif kind == "absolute":
        outside = tmp_path_factory.mktemp("outside")
        target = outside / "escape_abs.py"
        returned = str(target)
    else:
        returned = "notverification/x.py"
        target = repo_root / returned
    assert not target.exists()
    outcome = {
        "model_call_error": None,
        "file": {"path": returned, "content": "def test_x():\n    assert True\n"},
    }
    cap, sc = run(repo_root, outcome)
    assert field(sc, "result") == "fail"
    assert not target.exists()


@pytest.mark.parametrize("kind", ["model_call_error", "no_file"])
def test_error_or_no_file_is_fail(tmp_path, kind):
    repo_root = build_repo(tmp_path / "repo")
    if kind == "model_call_error":
        outcome = {"model_call_error": {"category": "network", "message": "boom"}, "file": None}
    else:
        outcome = {"model_call_error": None, "file": None}
    cap, sc = run(repo_root, outcome)
    assert field(sc, "result") == "fail"


def test_component_code_dir_on_pythonpath(tmp_path):
    repo_root = build_repo(tmp_path / "repo", with_foo_mod=True)
    content = (
        "import foo_mod\n"
        "\n"
        "\n"
        "def test_x():\n"
        "    assert foo_mod.value() == 7\n"
    )
    outcome = {"model_call_error": None, "file": {"path": VALID_PATH, "content": content}}
    cap, sc = run(repo_root, outcome)
    assert field(sc, "result") == "pass"