# hotdocs-criterion: sha256:49556a0250b15ad1dd6356449c99da835c35e471e7c9a3fc18cb3130c32dbd27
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


def load_run_environment():
    path = (
        Path(mutation_scorer.__file__).resolve().parents[1]
        / "run-environment"
        / "run_environment.py"
    )
    return load_module(path, "run_environment")


def write_fixture(base, qux_source, test_source):
    repo_root = base / "repo"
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
    (code_dir / "qux.py").write_text(qux_source)

    tests_dir = base / "tests_outside"
    tests_dir.mkdir()
    test_path = tests_dir / "test_qux.py"
    test_path.write_text(test_source)
    return repo_root, str(test_path.resolve())


def run_score(repo_root, test_path):
    run_environment = load_run_environment()
    environment = run_environment.prepare("comp-qux", repo_root)
    try:
        assert field(environment, "ok") is True, field(environment, "failure_message")
        start = time.monotonic()
        result = mutation_scorer.score("comp-qux", repo_root, [test_path], environment)
        elapsed = time.monotonic() - start
    finally:
        environment.close()
    return result, elapsed


TEST_RETURNS_FOUR = (
    "import qux\n"
    + "\n"
    + "\n"
    + "def test_qux():\n"
    + "    assert qux.qux() == 4\n"
)


def test_javascript_in_string_is_reported(tmp_path):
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
    repo_root, test_path = write_fixture(tmp_path, qux_source, TEST_RETURNS_FOUR)

    result, _ = run_score(repo_root, test_path)

    assert field(result, "mutation_score") is None
    assert field(result, "mutation_error") == (
        "javascript in a string at qux.py:3; declare it as an asset "
        "(specs/architecture/asset-kinds.md)"
    )


def test_javascript_in_docstring_is_ignored(tmp_path):
    qux_source = (
        repr(JS)
        + "\n"
        + "\n"
        + "\n"
        + "def qux():\n"
        + "    return 4\n"
    )
    repo_root, test_path = write_fixture(tmp_path, qux_source, TEST_RETURNS_FOUR)

    result, _ = run_score(repo_root, test_path)

    assert field(result, "mutation_error") is None
    assert field(result, "mutation_score") == 1.0


def test_non_terminating_mutant_is_killed_within_time(tmp_path):
    qux_source = (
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
    repo_root, test_path = write_fixture(tmp_path, qux_source, test_source)

    result, elapsed = run_score(repo_root, test_path)

    assert elapsed < 60, elapsed
    assert field(result, "mutation_error") is None
    mutants = field(result, "mutants")
    assert mutants >= 1
    assert field(result, "killed") == mutants