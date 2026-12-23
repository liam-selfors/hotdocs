# hotdocs-criterion: sha256:1302f934b90f8842dff93b12b501763f88ad81a19b1ed2d7347a8d6c07db146e
import importlib.util
import sys
import time
from pathlib import Path

import mutation_scorer


JS = "function f(a, b) { return a === b; }" + " " * 200


def load_module(path, module_name):
    spec = importlib.util.spec_from_file_location(module_name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _run_environment_module():
    path = (
        Path(mutation_scorer.__file__).resolve().parents[1]
        / "run-environment"
        / "run_environment.py"
    )
    return load_module(path, "run_environment")


def _write_fixture(tmp_path, qux_source, test_source):
    repo_root = tmp_path / "repo"
    comp_dir = repo_root / "specs" / "components" / "qux"
    comp_dir.mkdir(parents=True)
    (comp_dir / "component.md").write_text(
        "---\n"
        + "id: comp-qux\n"
        + "title: Qux\n"
        + "status: draft\n"
        + "owners: [team]\n"
        + "sealed: true\n"
        + "source_path: legacy/qux/\n"
        + "---\n"
        + "\n"
        + "# Qux\n"
    )
    code_dir = repo_root / "gen" / "qux"
    code_dir.mkdir(parents=True)
    (code_dir / "qux.py").write_text(qux_source)

    tests_dir = tmp_path / "tests"
    tests_dir.mkdir()
    test_file = tests_dir / "test_qux_value.py"
    test_file.write_text(test_source)
    return repo_root, [str(test_file.resolve())]


def _score(repo_root, tests):
    run_environment = _run_environment_module()
    env = run_environment.prepare("comp-qux", repo_root)
    try:
        assert field(env, "ok") is True, field(env, "failure_message")
        return mutation_scorer.score("comp-qux", repo_root, tests, env)
    finally:
        env.close()


SIMPLE_TEST = (
    "import qux\n"
    + "\n"
    + "\n"
    + "def test_qux_returns_four():\n"
    + "    assert qux.qux() == 4\n"
)


def test_javascript_in_string_ends_scoring(tmp_path):
    qux_source = (
        '"""Doc."""\n'
        + "\n"
        + "SCRIPT = "
        + repr(JS)
        + "\n"
        + "\n"
        + "\n"
        + "def qux():\n"
        + "    return 4\n"
    )
    repo_root, tests = _write_fixture(tmp_path, qux_source, SIMPLE_TEST)

    result = _score(repo_root, tests)

    assert field(result, "mutation_score") is None
    assert field(result, "mutation_error") == (
        "javascript in a string at qux.py:3; declare it as an asset "
        "(specs/architecture/asset-kinds.md)"
    )


def test_javascript_in_module_docstring_is_not_checked(tmp_path):
    qux_source = (
        repr(JS)
        + "\n"
        + "\n"
        + "\n"
        + "def qux():\n"
        + "    return 4\n"
    )
    repo_root, tests = _write_fixture(tmp_path, qux_source, SIMPLE_TEST)

    result = _score(repo_root, tests)

    assert field(result, "mutation_error") is None
    assert field(result, "mutation_score") == 1.0


def test_non_terminating_mutant_is_killed_by_timeout(tmp_path):
    qux_source = (
        "def qux(x):\n"
        + "    i = 0\n"
        + "    while i < x:\n"
        + "        i = i + 1\n"
        + "    return i\n"
    )
    test_source = (
        "import qux\n"
        + "\n"
        + "\n"
        + "def test_qux_counts_up():\n"
        + "    assert qux.qux(3) == 3\n"
    )
    repo_root, tests = _write_fixture(tmp_path, qux_source, test_source)

    started = time.monotonic()
    result = _score(repo_root, tests)
    elapsed = time.monotonic() - started

    assert elapsed < 60, elapsed
    assert field(result, "mutation_error") is None
    assert field(result, "mutants") >= 1
    assert field(result, "killed") == field(result, "mutants")