# hotdocs-criterion: sha256:4d95be03fd82ed2c28b12aa40912ccba9ea95e5b8d3f7871587202cf0215f47a
import importlib.util
import os
import sys
from pathlib import Path

import mutation_scorer


QUX_SOURCE = "def a(x):\n    return x + 1\n"
MUTANT = "qux.py:2: x + 1 -> x - 1"

COMPONENT_MD = (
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
    (comp_dir / "component.md").write_text(COMPONENT_MD)
    code_dir = repo_root / "gen" / "qux"
    code_dir.mkdir(parents=True)
    (code_dir / "qux.py").write_text(QUX_SOURCE)
    return repo_root


def write_test_file(tmp_path, source):
    tests_dir = tmp_path / "tests"
    tests_dir.mkdir(parents=True)
    test_file = tests_dir / "test_qux_cases.py"
    test_file.write_text(source)
    return test_file.resolve()


def run_score(repo_root, test_file):
    run_environment = load_run_environment()
    environment = run_environment.prepare("comp-qux", repo_root)
    try:
        assert field(environment, "ok") is True, field(environment, "failure_message")
        return mutation_scorer.score("comp-qux", repo_root, [str(test_file)], environment)
    finally:
        environment.close()


def set_env(monkeypatch):
    monkeypatch.setenv("HOTDOCS_CONTAINED", "1")
    monkeypatch.setenv("HOTDOCS_MUTATION_JOBS", "1")


def assert_killed(result):
    assert field(result, "mutation_error") is None
    assert field(result, "mutants") == 1
    assert field(result, "killed") == 1
    assert list(field(result, "survivors")) == []


def test_uncovering_test_runs_after_covering_test_against_mutant(tmp_path, monkeypatch):
    set_env(monkeypatch)
    monkeypatch.setattr(os, "getloadavg", lambda: (0.0, 0.0, 0.0))

    repo_root = make_repo(tmp_path)
    test_source = (
        "from pathlib import Path\n"
        "\n"
        "import qux\n"
        "\n"
        "\n"
        "def test_covers():\n"
        "    assert isinstance(qux.a(1), int)\n"
        "\n"
        "\n"
        "def test_reads():\n"
        "    assert " + repr("x + 1") + " in Path(qux.__file__).read_text()\n"
    )
    test_file = write_test_file(tmp_path, test_source)

    result = run_score(repo_root, test_file)

    assert_killed(result)


def test_timed_out_mutant_under_high_load_reruns_alone_and_is_killed(tmp_path, monkeypatch):
    set_env(monkeypatch)
    monkeypatch.setattr(os, "cpu_count", lambda: 4)
    monkeypatch.setattr(os, "getloadavg", lambda: (100.0, 100.0, 100.0))

    repo_root = make_repo(tmp_path)
    test_source = (
        "import time\n"
        "from pathlib import Path\n"
        "\n"
        "import qux\n"
        "\n"
        "\n"
        "def test_covers():\n"
        "    assert isinstance(qux.a(1), int)\n"
        "\n"
        "\n"
        "def test_reads():\n"
        "    if " + repr("x - 1") + " in Path(qux.__file__).read_text():\n"
        "        time.sleep(60)\n"
        "    assert True\n"
    )
    test_file = write_test_file(tmp_path, test_source)

    result = run_score(repo_root, test_file)

    assert_killed(result)