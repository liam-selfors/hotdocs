# hotdocs-criterion: sha256:b22c53819cda90c4f78126d7724dfd5990595382397683133bfac94d6bbd6c3f
import importlib.util
import sys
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


def _write_fixture(repo_root):
    comp_dir = repo_root / "specs" / "components" / "qux"
    comp_dir.mkdir(parents=True)
    (comp_dir / "component.md").write_text(
        "---\n"
        "id: comp-qux\n"
        "title: Qux\n"
        "status: draft\n"
        "owners: [test-team]\n"
        "sealed: true\n"
        "source_path: legacy/qux/\n"
        "---\n"
        "\n"
        "# Qux\n"
    )
    code_dir = repo_root / "gen" / "qux"
    code_dir.mkdir(parents=True)
    (code_dir / "qux.py").write_text(
        "def a(x):\n"
        "    return x + 1\n"
        "\n"
        "\n"
        "def b(x):\n"
        "    return x * 3\n"
    )


def _test_source(name, log_path, assertion):
    return (
        "import qux\n"
        "\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "\n"
        "\n"
        "def " + name + "():\n"
        "    with open(LOG, 'a') as handle:\n"
        "        handle.write(" + repr(name + "\n") + ")\n"
        "    assert " + assertion + "\n"
    )


def test_ac_mut_010_each_mutant_runs_covering_tests_first_with_x(tmp_path, monkeypatch):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    _write_fixture(repo_root)

    tests_dir = tmp_path / "tests"
    tests_dir.mkdir()
    log_path = tmp_path / "log" / "runs.log"
    log_path.parent.mkdir()

    test_b = tests_dir / "test_b.py"
    test_b.write_text(_test_source("test_b", log_path, "qux.b(2) == 6"))
    test_a = tests_dir / "test_a.py"
    test_a.write_text(_test_source("test_a", log_path, "qux.a(1) == 2"))

    monkeypatch.setenv("HOTDOCS_MUTATION_JOBS", "1")
    # The log lies outside the sandbox; keep runs from being boxed with a
    # write-denying profile (as when hotdocs itself already contains this run).
    monkeypatch.setenv("HOTDOCS_CONTAINED", "1")

    run_env_path = (
        Path(mutation_scorer.__file__).resolve().parents[1]
        / "run-environment"
        / "run_environment.py"
    )
    run_environment = load_module(run_env_path, "run_environment")
    environment = run_environment.prepare("comp-qux", repo_root)
    try:
        assert field(environment, "ok") is True
        result = mutation_scorer.score(
            "comp-qux",
            repo_root,
            [str(test_b.resolve()), str(test_a.resolve())],
            environment,
        )
    finally:
        environment.close()

    assert field(result, "mutation_error") is None
    assert field(result, "mutation_score") == 1.0
    assert field(result, "mutants") == 2
    assert list(field(result, "survivors")) == []

    lines = log_path.read_text().splitlines()
    assert lines == ["test_b", "test_a", "test_b", "test_a", "test_a", "test_b"]