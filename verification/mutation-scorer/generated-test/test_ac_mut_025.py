# hotdocs-criterion: sha256:45531eb24646f372d7db832ddb26e883156383a119e1837193b7b7eee0575efb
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


def real_run_environment_path():
    return (
        Path(mutation_scorer.__file__).resolve().parents[1]
        / "run-environment"
        / "run_environment.py"
    )


def write_fixture(base, qux_source, test_source):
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
    (code_dir / "qux.py").write_text(qux_source)

    log_path = repo_root / "kill_tree.log"
    stand_in_dir = repo_root / "gen" / "run-environment"
    stand_in_dir.mkdir(parents=True)
    stand_in = (
        "import importlib.util as _ilu\n"
        "import sys as _sys\n"
        "\n"
        "_REAL_PATH = " + repr(str(real_run_environment_path())) + "\n"
        "_LOG_PATH = " + repr(str(log_path)) + "\n"
        "_REAL_NAME = 'hotdocs_real_run_environment_for_ac_mut_025'\n"
        "_spec = _ilu.spec_from_file_location(_REAL_NAME, _REAL_PATH)\n"
        "_real = _ilu.module_from_spec(_spec)\n"
        "_sys.modules[_REAL_NAME] = _real\n"
        "_spec.loader.exec_module(_real)\n"
        "for _name in dir(_real):\n"
        "    if not _name.startswith('_'):\n"
        "        globals()[_name] = getattr(_real, _name)\n"
        "\n"
        "\n"
        "def kill_tree(pid):\n"
        "    with open(_LOG_PATH, 'a') as _f:\n"
        "        _f.write(str(pid) + '\\n')\n"
        "    return _real.kill_tree(pid)\n"
    )
    (stand_in_dir / "run_environment.py").write_text(stand_in)

    tests_dir = base / "tests"
    tests_dir.mkdir()
    test_file = tests_dir / "test_qux_behaviour.py"
    test_file.write_text(test_source)
    return repo_root, test_file, log_path


def run_score(repo_root, test_file):
    run_environment = load_module(
        real_run_environment_path(), "run_environment_real_for_ac_mut_025"
    )
    environment = run_environment.prepare("comp-qux", repo_root)
    assert field(environment, "ok") is True, field(environment, "failure_message")
    try:
        return mutation_scorer.score(
            "comp-qux", repo_root, [str(test_file.resolve())], environment
        )
    finally:
        environment.close()


def log_lines(log_path):
    if not log_path.exists():
        return []
    return [line for line in log_path.read_text().splitlines() if line.strip()]


def test_runs_that_end_by_themselves_are_never_given_to_kill_tree(tmp_path, monkeypatch):
    monkeypatch.setenv("HOTDOCS_CONTAINED", "1")
    monkeypatch.setenv("HOTDOCS_MUTATION_JOBS", "1")
    qux_source = "def a(x):\n    return x + 1\n"
    test_source = (
        "import qux\n"
        "\n"
        "\n"
        "def test_a():\n"
        "    assert qux.a(1) == 2\n"
    )
    repo_root, test_file, log_path = write_fixture(tmp_path, qux_source, test_source)

    result = run_score(repo_root, test_file)

    assert field(result, "mutation_error") is None
    assert field(result, "mutants") == 1
    assert field(result, "killed") == 1
    assert (not log_path.exists()) or log_path.read_text() == ""


def test_only_mutant_runs_ended_by_their_limit_are_given_to_kill_tree(tmp_path, monkeypatch):
    monkeypatch.setenv("HOTDOCS_CONTAINED", "1")
    monkeypatch.setenv("HOTDOCS_MUTATION_JOBS", "1")
    qux_source = "def n():\n    return 1 + 1\n"
    test_source = (
        "import time\n"
        "\n"
        "import qux\n"
        "\n"
        "\n"
        "def test_n():\n"
        "    if qux.n() == 2:\n"
        "        time.sleep(1)\n"
        "    else:\n"
        "        time.sleep(600)\n"
    )
    repo_root, test_file, log_path = write_fixture(tmp_path, qux_source, test_source)

    result = run_score(repo_root, test_file)

    assert field(result, "mutation_error") is None
    assert field(result, "killed") == 1
    lines = log_lines(log_path)
    assert len(lines) in (1, 2), lines
    for line in lines:
        assert line.strip().isdigit(), lines
        assert int(line.strip()) > 1, lines