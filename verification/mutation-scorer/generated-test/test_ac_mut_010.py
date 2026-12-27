# hotdocs-criterion: sha256:d7ba94c68a8d42a693d817dd773b733f8141f21b3af3ff8bfdbef4b899afc75f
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


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def test_ac_mut_010_each_mutant_runs_covering_tests_first_and_stops_at_first_failure(tmp_path, monkeypatch):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    tests_dir = tmp_path / "tests"
    tests_dir.mkdir()
    log_path = tmp_path / "outside" / "log.txt"
    log_path.parent.mkdir()

    _write(
        repo_root / "specs" / "components" / "qux" / "component.md",
        "---\n"
        "id: comp-qux\n"
        "title: Qux\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "sealed: true\n"
        "source_path: legacy/qux/\n"
        "---\n"
        "\n"
        "# Qux\n",
    )
    _write(
        repo_root / "gen" / "qux" / "qux.py",
        "def a(x):\n"
        "    return x + 1\n"
        "\n"
        "\n"
        "def b(x):\n"
        "    return x * 3\n",
    )

    test_b = tests_dir / "test_b.py"
    _write(
        test_b,
        "import qux\n"
        "\n"
        "\n"
        "def test_b():\n"
        "    with open(" + repr(str(log_path)) + ", 'a') as handle:\n"
        "        handle.write(" + repr("test_b\n") + ")\n"
        "    assert qux.b(2) == 6\n",
    )
    test_a = tests_dir / "test_a.py"
    _write(
        test_a,
        "import qux\n"
        "\n"
        "\n"
        "def test_a():\n"
        "    with open(" + repr(str(log_path)) + ", 'a') as handle:\n"
        "        handle.write(" + repr("test_a\n") + ")\n"
        "    assert qux.a(1) == 2\n",
    )

    monkeypatch.setenv("HOTDOCS_MUTATION_JOBS", "1")
    # The log lives outside the sandbox: run without a write-restricting box,
    # as a caller that already contains this process would.
    monkeypatch.setenv("HOTDOCS_CONTAINED", "1")

    run_environment = load_module(
        Path(mutation_scorer.__file__).resolve().parents[1] / "run-environment" / "run_environment.py",
        "run_environment",
    )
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
    assert field(result, "survivors") == []

    lines = log_path.read_text().splitlines()
    assert lines == ["test_b", "test_a", "test_b", "test_a", "test_a", "test_b"]