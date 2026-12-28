# hotdocs-criterion: sha256:a609b1a3a04241d319a01fb51948246532f6bcf159eeb1a67601503af5ec5d72
import importlib.util
import sys
from pathlib import Path

import pytest

import mutation_scorer


LINE1_MESSAGE = (
    "javascript in a string at qux.py:1; declare it as an asset "
    "(specs/architecture/asset-kinds.md)"
)


def load_module(path, module_name):
    spec = importlib.util.spec_from_file_location(module_name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _write_fixture(tmp_path, script_value):
    repo_root = tmp_path / "repo"
    comp_dir = repo_root / "specs" / "components" / "qux"
    comp_dir.mkdir(parents=True)
    (comp_dir / "component.md").write_text(
        "---\n"
        "id: comp-qux\n"
        "title: Qux\n"
        "status: draft\n"
        "owners: [qux-team]\n"
        "sealed: true\n"
        "source_path: legacy/qux/\n"
        "---\n"
        "\n"
        "# Qux\n"
    )
    code_dir = repo_root / "gen" / "qux"
    code_dir.mkdir(parents=True)
    source = (
        "SCRIPT = " + repr(script_value) + "\n"
        + "\n"
        + "\n"
        + "def qux():\n"
        + "    return 4\n"
    )
    (code_dir / "qux.py").write_text(source)

    tests_dir = tmp_path / "tests"
    tests_dir.mkdir()
    test_file = tests_dir / "test_qux_value.py"
    test_file.write_text(
        "import qux\n"
        + "\n"
        + "\n"
        + "def test_qux():\n"
        + "    assert qux.qux() == 4\n"
    )
    return repo_root, test_file


def _load_run_environment():
    path = (
        Path(mutation_scorer.__file__).resolve().parents[1]
        / "run-environment"
        / "run_environment.py"
    )
    return load_module(path, "run_environment")


@pytest.mark.parametrize(
    "script_value, expected_error",
    [
        ("function f(a) { return a; }" + " " * 200, LINE1_MESSAGE),
        ("function f(a) ; return a" + " " * 200, LINE1_MESSAGE),
        ("function f(a) { return a; }" + " " * 100, None),
        ("plain words, no code here; {x}" + " " * 200, None),
        ("function f(a) return a" + " " * 200, None),
    ],
)
def test_ac_mut_006_javascript_in_string(tmp_path, script_value, expected_error):
    repo_root, test_file = _write_fixture(tmp_path, script_value)

    run_environment = _load_run_environment()
    environment = run_environment.prepare("comp-qux", repo_root)
    try:
        assert field(environment, "ok") is True, field(environment, "failure_message")
        result = mutation_scorer.score(
            "comp-qux", repo_root, [str(test_file.resolve())], environment
        )
    finally:
        environment.close()

    error = field(result, "mutation_error")
    score = field(result, "mutation_score")
    if expected_error is None:
        assert error is None, error
        assert score is not None
    else:
        assert error == expected_error
        assert score is None