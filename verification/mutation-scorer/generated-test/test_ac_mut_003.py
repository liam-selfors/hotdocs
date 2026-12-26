# hotdocs-criterion: sha256:4c1957831421363c0009751a02f9105bd872b3db2a0e0dd0cd20985d473ba905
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


def load_run_environment():
    path = (
        Path(mutation_scorer.__file__).resolve().parents[1]
        / "run-environment"
        / "run_environment.py"
    )
    return load_module(path, "run_environment")


JS = "function f(a, b) { return a === b; }" + " " * 200


def make_fixture(tmp_path, code, test_source):
    repo_root = tmp_path / "repo"
    comp_dir = repo_root / "specs" / "components" / "qux"
    comp_dir.mkdir(parents=True)
    component_md = (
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
    (comp_dir / "component.md").write_text(component_md, encoding="utf-8")
    code_dir = repo_root / "gen" / "qux"
    code_dir.mkdir(parents=True)
    (code_dir / "qux.py").write_text(code, encoding="utf-8")
    tests_dir = tmp_path / "tests_outside"
    tests_dir.mkdir()
    test_file = tests_dir / "test_qux_ac_mut_003.py"
    test_file.write_text(test_source, encoding="utf-8")
    return repo_root, test_file.resolve()


def run_score(repo_root, test_file):
    run_environment = load_run_environment()
    environment = run_environment.prepare("comp-qux", repo_root)
    assert field(environment, "ok") is True
    try:
        return mutation_scorer.score(
            "comp-qux", repo_root, [str(test_file)], environment
        )
    finally:
        environment.close()


TEST_RETURNS_4 = (
    "import qux\n"
    + "\n"
    + "\n"
    + "def test_qux_returns_4():\n"
    + "    assert qux.qux() == 4\n"
)


def test_javascript_in_string_ends_scoring(tmp_path):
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
    repo_root, test_file = make_fixture(tmp_path, code, TEST_RETURNS_4)
    result = run_score(repo_root, test_file)
    assert field(result, "mutation_score") is None
    assert field(result, "mutation_error") == (
        "javascript in a string at qux.py:3; declare it as an asset "
        + "(specs/architecture/asset-kinds.md)"
    )


def test_javascript_in_docstring_is_not_checked(tmp_path):
    code = (
        repr(JS)
        + "\n"
        + "\n"
        + "\n"
        + "def qux():\n"
        + "    return 4\n"
    )
    repo_root, test_file = make_fixture(tmp_path, code, TEST_RETURNS_4)
    result = run_score(repo_root, test_file)
    assert field(result, "mutation_error") is None
    assert field(result, "mutation_score") == 1.0


def test_non_terminating_mutant_is_killed_in_time(tmp_path):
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
        + "def test_qux_counts_to_x():\n"
        + "    assert qux.qux(3) == 3\n"
    )
    repo_root, test_file = make_fixture(tmp_path, code, test_source)
    started = time.monotonic()
    result = run_score(repo_root, test_file)
    elapsed = time.monotonic() - started
    assert elapsed < 60, elapsed
    assert field(result, "mutation_error") is None
    assert field(result, "mutants") >= 1
    assert field(result, "killed") == field(result, "mutants")