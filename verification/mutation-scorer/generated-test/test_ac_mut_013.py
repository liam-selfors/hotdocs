# hotdocs-criterion: sha256:6e2952dd719e2b7cf0e784c07a0ee57e07a363aca2f7e5831d3327794e074d80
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


def load_run_environment():
    path = (
        Path(mutation_scorer.__file__).resolve().parents[1]
        / "run-environment"
        / "run_environment.py"
    )
    return load_module(path, "run_environment")


def make_repo(tmp_path):
    repo_root = tmp_path / "repo"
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
    (code_dir / "qux.py").write_text("def qux():\n    return 2 * 2\n")
    return repo_root


def tests_dir(tmp_path):
    d = tmp_path / "tests"
    d.mkdir(parents=True, exist_ok=True)
    return d


def run_score(repo_root, tests):
    run_environment = load_run_environment()
    environment = run_environment.prepare("comp-qux", repo_root)
    assert field(environment, "ok") is True, field(environment, "failure_message")
    try:
        return mutation_scorer.score(
            "comp-qux", repo_root, [str(t) for t in tests], environment
        )
    finally:
        environment.close()


def test_test_failing_only_in_sandbox_is_faulty_with_its_output(tmp_path):
    repo_root = make_repo(tmp_path)
    tdir = tests_dir(tmp_path)

    first = tdir / "test_qux_value.py"
    first.write_text(
        "import qux\n"
        + "\n"
        + "\n"
        + "def test_qux_value():\n"
        + "    assert qux.qux() == 4\n"
    )
    second = tdir / "test_qux_cwd.py"
    second.write_text(
        "from pathlib import Path\n"
        + "\n"
        + "import qux\n"
        + "\n"
        + "\n"
        + "def test_qux_cwd():\n"
        + "    print(" + repr("SANDBOX-SAYS-HELLO") + ")\n"
        + "    assert qux.qux() == 4\n"
        + "    assert (Path.cwd() / " + repr("specs") + ").is_dir()\n"
    )

    result = run_score(repo_root, [first, second])

    assert field(result, "faulty_tests") == [str(second)]
    faulty_output = field(result, "faulty_output")
    assert list(faulty_output.keys()) == [str(second)]
    assert "SANDBOX-SAYS-HELLO" in faulty_output[str(second)]
    assert field(result, "mutation_error") is None


def test_baseline_ended_by_signal_runs_once_more_and_passes(tmp_path, monkeypatch):
    # The marker lives outside repo_root and outside the scorer's sandbox.
    # A sandbox-exec box for mutation runs denies writes outside the job's
    # <tmp>, so this criterion is run as when hotdocs already contains the
    # process (as a criterion run under hotdocs does): HOTDOCS_CONTAINED=1.
    monkeypatch.setenv("HOTDOCS_CONTAINED", "1")

    repo_root = make_repo(tmp_path)
    tdir = tests_dir(tmp_path)
    marker_dir = tmp_path / "markers"
    marker_dir.mkdir()
    marker = marker_dir / "killed-once"
    assert not marker.exists()

    test_file = tdir / "test_qux_signal.py"
    test_file.write_text(
        "import os\n"
        + "import signal\n"
        + "from pathlib import Path\n"
        + "\n"
        + "import qux\n"
        + "\n"
        + "MARKER = Path(" + repr(str(marker)) + ")\n"
        + "\n"
        + "\n"
        + "def test_qux_signal():\n"
        + "    if not MARKER.exists():\n"
        + "        MARKER.write_text(" + repr("x") + ")\n"
        + "        os.kill(os.getpid(), signal.SIGKILL)\n"
        + "    assert qux.qux() == 4\n"
    )

    result = run_score(repo_root, [test_file])

    assert marker.exists()
    assert field(result, "mutation_error") is None
    assert field(result, "faulty_tests") == []
    assert field(result, "mutation_score") == 1.0


def test_only_test_failing_alone_leaves_no_score_and_no_error(tmp_path):
    repo_root = make_repo(tmp_path)
    tdir = tests_dir(tmp_path)

    test_file = tdir / "test_qux_loud.py"
    test_file.write_text(
        "import qux\n"
        + "\n"
        + "\n"
        + "def test_qux_loud():\n"
        + "    print(" + repr("LOUD-FAILURE") + ")\n"
        + "    assert False\n"
    )

    result = run_score(repo_root, [test_file])

    assert field(result, "faulty_tests") == [str(test_file)]
    faulty_output = field(result, "faulty_output")
    assert list(faulty_output.keys()) == [str(test_file)]
    assert "LOUD-FAILURE" in faulty_output[str(test_file)]
    assert field(result, "mutation_score") is None
    assert field(result, "mutation_error") is None