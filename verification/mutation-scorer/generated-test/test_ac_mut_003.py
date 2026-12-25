# hotdocs-criterion: sha256:edc364c68eaf6031f690f377452f9f1a338f24e7c95ca0fe537c64c50adcf2f9
import importlib.util
import sys
import time
from pathlib import Path

import mutation_scorer


def load_module(path, module_name):
    spec = importlib.util.spec_from_file_location(module_name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


JS = "function f(a, b) { return a === b; }" + " " * 200


def load_run_environment():
    path = (
        Path(mutation_scorer.__file__).resolve().parents[1]
        / "run-environment"
        / "run_environment.py"
    )
    return load_module(path, "run_environment")


def write_fixture(base, code, test_source):
    repo_root = base / "repo"
    comp_dir = repo_root / "specs" / "components" / "qux"
    comp_dir.mkdir(parents=True)
    (comp_dir / "component.md").write_text(
        "---\n"
        + "id: comp-qux\n"
        + "title: Qux\n"
        + "status: draft\n"
        + "owners: [pipeline-team]\n"
        + "sealed: true\n"
        + "source_path: legacy/qux/\n"
        + "---\n"
        + "\n"
        + "# Qux\n"
    )
    code_dir = repo_root / "gen" / "qux"
    code_dir.mkdir(parents=True)
    (code_dir / "qux.py").write_text(code)
    tests_dir = base / "tests"
    tests_dir.mkdir(parents=True)
    test_file = tests_dir / "test_qux_behaviour.py"
    test_file.write_text(test_source)
    return repo_root, [str(test_file.resolve())]


def run_score(repo_root, tests):
    run_environment = load_run_environment()
    env = run_environment.prepare("comp-qux", repo_root)
    try:
        assert field(env, "ok") is True, field(env, "failure_message")
        return mutation_scorer.score("comp-qux", repo_root, tests, env)
    finally:
        env.close()


QUX_TEST = (
    "import qux\n"
    + "\n"
    + "\n"
    + "def test_qux():\n"
    + "    assert qux.qux() == 4\n"
)


def test_javascript_in_a_string_is_reported(tmp_path):
    code = (
        '"""Doc."""\n\nSCRIPT = '
        + repr(JS)
        + "\n\n\ndef qux():\n    return 4\n"
    )
    repo_root, tests = write_fixture(tmp_path, code, QUX_TEST)
    result = run_score(repo_root, tests)
    assert field(result, "mutation_score") is None
    assert field(result, "mutation_error") == (
        "javascript in a string at qux.py:3; declare it as an asset "
        "(specs/architecture/asset-kinds.md)"
    )


def test_javascript_in_a_docstring_is_not_reported(tmp_path):
    code = repr(JS) + "\n\n\ndef qux():\n    return 4\n"
    repo_root, tests = write_fixture(tmp_path, code, QUX_TEST)
    result = run_score(repo_root, tests)
    assert field(result, "mutation_error") is None
    assert field(result, "mutation_score") == 1.0


def test_never_terminating_mutant_is_killed_by_timeout(tmp_path):
    code = (
        "def qux(x):\n"
        + "    i = 0\n"
        + "    while i < x: i = i + 1\n"
        + "    return i\n"
    )
    test_source = (
        "import qux\n"
        + "\n"
        + "\n"
        + "def test_qux():\n"
        + "    assert qux.qux(3) == 3\n"
    )
    repo_root, tests = write_fixture(tmp_path, code, test_source)
    started = time.monotonic()
    result = run_score(repo_root, tests)
    elapsed = time.monotonic() - started
    assert elapsed < 60, elapsed
    assert field(result, "mutation_error") is None
    mutants = field(result, "mutants")
    assert mutants >= 1
    assert field(result, "killed") == mutants