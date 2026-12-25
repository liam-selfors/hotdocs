# hotdocs-criterion: sha256:d21928cf367cf56881011f23298872ada3cd2f70a4c69199ad8e15dfea8191b4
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


def _run_environment_module():
    path = (
        Path(mutation_scorer.__file__).resolve().parents[1]
        / "run-environment"
        / "run_environment.py"
    )
    return load_module(path, "run_environment")


def _make_repo(repo_root):
    comp_dir = repo_root / "specs" / "components" / "qux"
    comp_dir.mkdir(parents=True)
    (comp_dir / "component.md").write_text(
        "---\n"
        "id: comp-qux\n"
        "title: Qux\n"
        "status: draft\n"
        "owners: [test-team]\n"
        "---\n"
        "\n"
        "# Qux\n"
    )
    code_dir = repo_root / "gen" / "qux"
    code_dir.mkdir(parents=True)
    (code_dir / "qux.py").write_text("def qux():\n    return 2 * 2\n")


def _score(repo_root, tests):
    run_environment = _run_environment_module()
    env = run_environment.prepare("comp-qux", repo_root)
    try:
        assert field(env, "ok") is True
        result = mutation_scorer.score(
            "comp-qux", repo_root, [str(t) for t in tests], env
        )
    finally:
        env.close()
    return result


def _output_for(faulty_output, path):
    key = str(path)
    if key in faulty_output:
        return faulty_output[key]
    for k, v in faulty_output.items():
        if str(k) == key:
            return v
    raise AssertionError(
        "no faulty_output entry for " + key + ": " + repr(faulty_output)
    )


def test_cwd_dependent_test_is_faulty_with_its_output(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    _make_repo(repo_root)
    tests_dir = tmp_path / "tests"
    tests_dir.mkdir()

    first = tests_dir / "test_qux_first.py"
    first.write_text(
        "import qux\n"
        "\n"
        "\n"
        "def test_first():\n"
        "    assert qux.qux() == 4\n"
    )
    second = tests_dir / "test_qux_second.py"
    second.write_text(
        "from pathlib import Path\n"
        "\n"
        "import qux\n"
        "\n"
        "\n"
        "def test_second():\n"
        "    print(" + repr("SANDBOX-SAYS-HELLO") + ")\n"
        "    assert qux.qux() == 4\n"
        "    assert (Path.cwd() / " + repr("specs") + ").is_dir()\n"
    )

    result = _score(repo_root, [first, second])

    assert [str(p) for p in field(result, "faulty_tests")] == [str(second)]
    faulty_output = field(result, "faulty_output")
    assert len(faulty_output) == 1
    assert "SANDBOX-SAYS-HELLO" in _output_for(faulty_output, second)
    assert field(result, "mutation_error") is None


def test_baseline_ended_by_signal_runs_once_more_and_passes(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    _make_repo(repo_root)
    tests_dir = tmp_path / "tests"
    tests_dir.mkdir()
    marker = tmp_path / "marker-outside-repo"

    test_file = tests_dir / "test_qux_signal.py"
    test_file.write_text(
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
        "    assert qux.qux() == 4\n"
    )

    result = _score(repo_root, [test_file])

    assert marker.exists()
    assert field(result, "mutation_error") is None
    assert list(field(result, "faulty_tests")) == []
    assert field(result, "mutation_score") == 1.0


def test_always_failing_test_leaves_no_score_and_no_error(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    _make_repo(repo_root)
    tests_dir = tmp_path / "tests"
    tests_dir.mkdir()

    test_file = tests_dir / "test_qux_loud.py"
    test_file.write_text(
        "import qux\n"
        "\n"
        "\n"
        "def test_loud():\n"
        "    print(" + repr("LOUD-FAILURE") + ")\n"
        "    assert False\n"
    )

    result = _score(repo_root, [test_file])

    assert [str(p) for p in field(result, "faulty_tests")] == [str(test_file)]
    faulty_output = field(result, "faulty_output")
    assert len(faulty_output) == 1
    assert "LOUD-FAILURE" in _output_for(faulty_output, test_file)
    assert field(result, "mutation_score") is None
    assert field(result, "mutation_error") is None