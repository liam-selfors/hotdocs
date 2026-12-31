# hotdocs-criterion: sha256:d3d9d268c4bc600a06c676991f3273c9db079d9742152ec1bdb8319316b3fae9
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


def _run_environment():
    path = (
        Path(mutation_scorer.__file__).resolve().parents[1]
        / "run-environment"
        / "run_environment.py"
    )
    return load_module(path, "run_environment")


def _make_repo(root):
    repo_root = root / "repo"
    comp = repo_root / "specs" / "components" / "qux"
    comp.mkdir(parents=True)
    (comp / "component.md").write_text(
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
    code = repo_root / "gen" / "qux"
    code.mkdir(parents=True)
    (code / "qux.py").write_text("def qux():\n    return 2 * 2\n")
    return repo_root


def _write_test(tests_dir, name, source):
    tests_dir.mkdir(parents=True, exist_ok=True)
    path = tests_dir / name
    path.write_text(source)
    return str(path.resolve())


def _score(repo_root, tests):
    run_environment = _run_environment()
    env = run_environment.prepare("comp-qux", repo_root)
    try:
        assert field(env, "ok") is True, field(env, "failure_message")
        return mutation_scorer.score("comp-qux", repo_root, tests, env)
    finally:
        env.close()


def _output_text(value):
    if isinstance(value, (list, tuple)):
        return "\n".join(str(v) for v in value)
    return str(value)


def _contained_by_caller(monkeypatch):
    # The marker lies outside the sandbox copy; a run contained by the
    # caller has no write box, so a test may create it.
    monkeypatch.setenv("HOTDOCS_CONTAINED", "1")


def test_test_failing_only_in_sandbox_is_faulty(tmp_path, monkeypatch):
    _contained_by_caller(monkeypatch)
    repo_root = _make_repo(tmp_path)
    tests_dir = tmp_path / "tests"
    first = _write_test(
        tests_dir,
        "test_first.py",
        "import qux\n"
        "\n"
        "\n"
        "def test_first():\n"
        "    assert qux.qux() == 4\n",
    )
    second = _write_test(
        tests_dir,
        "test_second.py",
        "from pathlib import Path\n"
        "\n"
        "import qux\n"
        "\n"
        "\n"
        "def test_second():\n"
        "    print(" + repr("SANDBOX-SAYS-HELLO") + ")\n"
        "    assert qux.qux() == 4\n"
        "    assert (Path.cwd() / " + repr("specs") + ").is_dir()\n",
    )

    result = _score(repo_root, [first, second])

    assert [str(p) for p in field(result, "faulty_tests")] == [second]
    faulty_output = {str(k): v for k, v in field(result, "faulty_output").items()}
    assert second in faulty_output
    assert "SANDBOX-SAYS-HELLO" in _output_text(faulty_output[second])
    assert field(result, "mutation_error") is None


def test_baseline_ended_by_signal_runs_once_more(tmp_path, monkeypatch):
    _contained_by_caller(monkeypatch)
    repo_root = _make_repo(tmp_path)
    marker = tmp_path / "marker-outside-repo"
    tests_dir = tmp_path / "tests"
    test = _write_test(
        tests_dir,
        "test_signal_once.py",
        "import os\n"
        "import signal\n"
        "from pathlib import Path\n"
        "\n"
        "import qux\n"
        "\n"
        "MARKER = Path(" + repr(str(marker)) + ")\n"
        "\n"
        "\n"
        "def test_signal_once():\n"
        "    if not MARKER.exists():\n"
        "        MARKER.write_text(" + repr("seen") + ")\n"
        "        os.kill(os.getpid(), signal.SIGKILL)\n"
        "    assert qux.qux() == 4\n",
    )

    result = _score(repo_root, [test])

    assert field(result, "mutation_error") is None
    assert list(field(result, "faulty_tests")) == []
    assert field(result, "mutation_score") == 1.0
    assert marker.exists()


def test_only_test_failing_alone_leaves_no_score(tmp_path, monkeypatch):
    _contained_by_caller(monkeypatch)
    repo_root = _make_repo(tmp_path)
    tests_dir = tmp_path / "tests"
    test = _write_test(
        tests_dir,
        "test_loud.py",
        "import qux\n"
        "\n"
        "\n"
        "def test_loud():\n"
        "    print(" + repr("LOUD-FAILURE") + ")\n"
        "    assert False\n",
    )

    result = _score(repo_root, [test])

    assert [str(p) for p in field(result, "faulty_tests")] == [test]
    faulty_output = {str(k): v for k, v in field(result, "faulty_output").items()}
    assert test in faulty_output
    assert "LOUD-FAILURE" in _output_text(faulty_output[test])
    assert field(result, "mutation_score") is None
    assert field(result, "mutation_error") is None