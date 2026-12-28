# hotdocs-criterion: sha256:1d0df4125fed1a5ffedc93e38795c3001cdce05eb0debac33bdd39ef3807fbf0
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
    path = Path(mutation_scorer.__file__).resolve().parents[1] / "run-environment" / "run_environment.py"
    return load_module(path, "run_environment")


QUX_SOURCE = "def qux():\n    return 2 * 2\n"


def make_repo(base):
    repo_root = base / "repo"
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
    (code_dir / "qux.py").write_text(QUX_SOURCE)
    return repo_root


def make_test_files_dir(base):
    d = base / "suite"
    d.mkdir()
    return d


def run_score(repo_root, files):
    run_environment = load_run_environment()
    environment = run_environment.prepare("comp-qux", repo_root)
    try:
        assert field(environment, "ok") is True
        return mutation_scorer.score("comp-qux", repo_root, [str(t) for t in files], environment)
    finally:
        environment.close()


def contain_by_caller(monkeypatch):
    # The marker lies outside every sandbox's writable area; as when hotdocs
    # itself runs this test, the caller is taken to contain the runs.
    monkeypatch.setenv("HOTDOCS_CONTAINED", "1")


def test_a_test_failing_only_in_the_sandbox_is_faulty_and_the_rest_score(tmp_path, monkeypatch):
    contain_by_caller(monkeypatch)
    repo_root = make_repo(tmp_path)
    tdir = make_test_files_dir(tmp_path)

    first = tdir / "test_qux_first.py"
    first.write_text(
        "import qux\n"
        "\n"
        "\n"
        "def test_qux_first():\n"
        "    assert qux.qux() == 4\n"
    )
    second = tdir / "test_qux_second.py"
    second.write_text(
        "from pathlib import Path\n"
        "\n"
        "import qux\n"
        "\n"
        "\n"
        "def test_qux_second():\n"
        "    print(" + repr("SANDBOX-SAYS-HELLO") + ", flush=True)\n"
        "    assert qux.qux() == 4\n"
        "    assert (Path.cwd() / " + repr("specs") + ").is_dir()\n"
    )

    result = run_score(repo_root, [first, second])

    faulty_tests = [str(p) for p in field(result, "faulty_tests")]
    assert faulty_tests == [str(second)]
    faulty_output = field(result, "faulty_output")
    outputs = {str(k): v for k, v in dict(faulty_output).items()}
    assert str(second) in outputs
    assert "SANDBOX-SAYS-HELLO" in outputs[str(second)]
    assert field(result, "mutation_error") is None


def test_a_baseline_ending_from_a_signal_runs_once_more_and_passes(tmp_path, monkeypatch):
    contain_by_caller(monkeypatch)
    repo_root = make_repo(tmp_path)
    tdir = make_test_files_dir(tmp_path)
    marker = tmp_path / "marker"
    assert not marker.exists()

    test_file = tdir / "test_qux_signal.py"
    test_file.write_text(
        "import os\n"
        "import signal\n"
        "from pathlib import Path\n"
        "\n"
        "import qux\n"
        "\n"
        "\n"
        "def test_qux_signal():\n"
        "    marker = Path(" + repr(str(marker)) + ")\n"
        "    if not marker.exists():\n"
        "        marker.write_text(" + repr("seen") + ")\n"
        "        os.kill(os.getpid(), signal.SIGKILL)\n"
        "    assert qux.qux() == 4\n"
    )

    result = run_score(repo_root, [test_file])

    assert marker.exists()
    assert field(result, "mutation_error") is None
    assert list(field(result, "faulty_tests")) == []
    assert field(result, "mutation_score") == 1.0


def test_a_lone_always_failing_test_is_faulty_and_nothing_is_scored(tmp_path, monkeypatch):
    contain_by_caller(monkeypatch)
    repo_root = make_repo(tmp_path)
    tdir = make_test_files_dir(tmp_path)

    test_file = tdir / "test_qux_loud.py"
    test_file.write_text(
        "import qux\n"
        "\n"
        "\n"
        "def test_qux_loud():\n"
        "    print(" + repr("LOUD-FAILURE") + ", flush=True)\n"
        "    assert False\n"
    )

    result = run_score(repo_root, [test_file])

    faulty_tests = [str(p) for p in field(result, "faulty_tests")]
    assert faulty_tests == [str(test_file)]
    outputs = {str(k): v for k, v in dict(field(result, "faulty_output")).items()}
    assert str(test_file) in outputs
    assert "LOUD-FAILURE" in outputs[str(test_file)]
    assert field(result, "mutation_score") is None
    assert field(result, "mutation_error") is None