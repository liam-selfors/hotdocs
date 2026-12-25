# hotdocs-criterion: sha256:80baa0d20b5286389ea223f4012b3ce5cab01bc7471f58199e3b364f5f076ac0
import importlib.util
import sys
from pathlib import Path

import pytest

import mutation_scorer


LINE_1_MESSAGE = (
    "javascript in a string at qux.py:1; "
    "declare it as an asset (specs/architecture/asset-kinds.md)"
)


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


def write_fixture(repo_root, s):
    comp_dir = repo_root / "specs" / "components" / "qux"
    comp_dir.mkdir(parents=True)
    (comp_dir / "component.md").write_text(
        "---\n"
        + "id: comp-qux\n"
        + "title: Qux\n"
        + "status: draft\n"
        + "owners: [qux-team]\n"
        + "sealed: true\n"
        + "source_path: legacy/qux/\n"
        + "---\n"
        + "\n"
        + "# Qux\n"
    )
    code_dir = repo_root / "gen" / "qux"
    code_dir.mkdir(parents=True)
    source = "SCRIPT = " + repr(s) + "\n\n\ndef qux():\n    return 4\n"
    (code_dir / "qux.py").write_text(source)


def write_test_file(tests_dir):
    tests_dir.mkdir(parents=True, exist_ok=True)
    test_file = tests_dir / "test_qux_four.py"
    test_file.write_text(
        "import qux\n"
        + "\n"
        + "\n"
        + "def test_qux_returns_four():\n"
        + "    assert qux.qux() == 4\n"
    )
    return test_file


CASES = [
    ("function f(a) { return a; }" + " " * 200, LINE_1_MESSAGE),
    ("function f(a) ; return a" + " " * 200, LINE_1_MESSAGE),
    ("function f(a) { return a; }" + " " * 100, None),
    ("plain words, no code here; {x}" + " " * 200, None),
    ("function f(a) return a" + " " * 200, None),
]


@pytest.mark.parametrize(
    "s, expected_error",
    CASES,
    ids=["js-braces-200", "js-semicolon-200", "js-short-100", "no-code-200", "js-no-punct-200"],
)
def test_javascript_in_a_string_check(tmp_path, s, expected_error):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    write_fixture(repo_root, s)

    tests_dir = tmp_path / "outside_tests"
    test_file = write_test_file(tests_dir)

    run_environment = load_run_environment()
    env = run_environment.prepare("comp-qux", repo_root)
    try:
        assert field(env, "ok") is True, field(env, "failure_message")
        result = mutation_scorer.score(
            "comp-qux", repo_root, [str(test_file.resolve())], env
        )
    finally:
        env.close()

    error = field(result, "mutation_error")
    score = field(result, "mutation_score")
    if expected_error is None:
        assert error is None, error
        assert score is not None
    else:
        assert error == expected_error
        assert score is None