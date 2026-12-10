# hotdocs-criterion: sha256:e4c51f8d609038e3b3c43facee7710537f4f55509e5ff5862d4d10856395329d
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


def _write_fixture(base, code, test_sources):
    repo_root = base / "repo"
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
    gen_dir = repo_root / "gen" / "qux"
    gen_dir.mkdir(parents=True)
    (gen_dir / "qux.py").write_text(code)

    tests_dir = base / "tests_outside"
    tests_dir.mkdir(parents=True)
    tests = []
    for index, source in enumerate(test_sources):
        test_file = tests_dir / ("test_qux_case_" + str(index) + ".py")
        test_file.write_text(source)
        tests.append(str(test_file.resolve()))
    return repo_root.resolve(), tests


def _score(repo_root, tests):
    run_environment = _run_environment_module()
    environment = run_environment.prepare("comp-qux", repo_root)
    try:
        assert field(environment, "ok") is True
        return mutation_scorer.score("comp-qux", repo_root, tests, environment)
    finally:
        environment.close()


TEST_RETURNS_4 = (
    "import qux\n"
    + "\n"
    + "\n"
    + "def test_qux_returns_4():\n"
    + "    assert qux.qux() == 4\n"
)


def test_javascript_in_string_constant_ends_scoring(tmp_path):
    code = (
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
    repo_root, tests = _write_fixture(tmp_path, code, [TEST_RETURNS_4])

    result = _score(repo_root, tests)

    assert field(result, "mutation_score") is None
    assert field(result, "mutation_error") == (
        "javascript in a string at qux.py:3; "
        "declare it as an asset (specs/architecture/asset-kinds.md)"
    )


def test_javascript_in_module_docstring_is_not_checked(tmp_path):
    code = (
        repr(JS)
        + "\n"
        + "\n"
        + "\n"
        + "def qux():\n"
        + "    return 4\n"
    )
    repo_root, tests = _write_fixture(tmp_path, code, [TEST_RETURNS_4])

    result = _score(repo_root, tests)

    assert field(result, "mutation_error") is None
    assert field(result, "mutation_score") == 1.0


def test_non_terminating_mutant_times_out_and_is_killed(tmp_path):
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
        + "def test_qux_counts_up():\n"
        + "    assert qux.qux(3) == 3\n"
    )
    repo_root, tests = _write_fixture(tmp_path, code, [test_source])

    started = time.monotonic()
    result = _score(repo_root, tests)
    elapsed = time.monotonic() - started

    assert elapsed < 60
    assert field(result, "mutation_error") is None
    mutants = field(result, "mutants")
    killed = field(result, "killed")
    assert mutants >= 1
    assert killed == mutants