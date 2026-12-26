# hotdocs-criterion: sha256:4280baf687feed5e48bf25d488e34785fa9946d6470ec105f25ec9d086b42d25
import importlib.util
import os
import sys
from pathlib import Path

import mutation_scorer


QUX_SOURCE = "def a(x):\n    return x + 1\n"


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
        "id: comp-qux\n"
        "title: Qux\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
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


def write_test_file(tmp_path, source):
    tests_dir = tmp_path / "tests"
    tests_dir.mkdir(parents=True, exist_ok=True)
    test_file = tests_dir / "test_qux_limits.py"
    test_file.write_text(source)
    return test_file


def common_env(monkeypatch):
    monkeypatch.setenv("HOTDOCS_CONTAINED", "1")
    monkeypatch.setenv("HOTDOCS_MUTATION_JOBS", "1")
    monkeypatch.setattr(os, "getloadavg", lambda: (0.0, 0.0, 0.0))


def run_score(repo_root, test_file):
    run_environment = load_run_environment()
    environment = run_environment.prepare("comp-qux", repo_root)
    try:
        assert field(environment, "ok") is True, field(environment, "failure_message")
        return mutation_scorer.score(
            "comp-qux", repo_root, [str(test_file.resolve())], environment
        )
    finally:
        environment.close()


def test_fast_test_over_its_own_limit_kills_mutant(tmp_path, monkeypatch):
    common_env(monkeypatch)
    repo_root = make_repo(tmp_path)
    source = (
        "import time\n"
        "import qux\n"
        "\n"
        "\n"
        "def test_fast():\n"
        "    if qux.a(1) == 0:\n"
        "        time.sleep(5)\n"
        "    assert qux.a(1) in (2, 0)\n"
        "\n"
        "\n"
        "def test_slow():\n"
        "    time.sleep(1)\n"
        "    assert True\n"
    )
    test_file = write_test_file(tmp_path, source)

    result = run_score(repo_root, test_file)

    assert field(result, "mutation_error") is None
    assert field(result, "mutants") == 1
    assert field(result, "killed") == 1
    assert list(field(result, "survivors")) == []


def test_slow_mutant_inside_both_limits_survives(tmp_path, monkeypatch):
    common_env(monkeypatch)
    repo_root = make_repo(tmp_path)
    source = (
        "import time\n"
        "import qux\n"
        "\n"
        "\n"
        "def test_long():\n"
        "    time.sleep(6)\n"
        "    if qux.a(1) == 0:\n"
        "        time.sleep(6)\n"
        "    assert qux.a(1) in (2, 0)\n"
    )
    test_file = write_test_file(tmp_path, source)

    result = run_score(repo_root, test_file)

    assert field(result, "mutation_error") is None
    assert field(result, "mutants") == 1
    assert field(result, "killed") == 0
    assert list(field(result, "survivors")) == ["qux.py:2: x + 1 -> x - 1"]


def test_timed_out_mutant_not_rerun_when_load_not_high(tmp_path, monkeypatch):
    common_env(monkeypatch)
    monkeypatch.setattr(os, "cpu_count", lambda: 4)
    monkeypatch.setattr(os, "getloadavg", lambda: (1.5, 0.0, 0.0))
    repo_root = make_repo(tmp_path)
    marker = tmp_path / "marker.txt"
    source = (
        "import time\n"
        "import qux\n"
        "\n"
        "MARKER = " + repr(str(marker)) + "\n"
        "\n"
        "\n"
        "def test_marked():\n"
        "    with open(MARKER, 'a') as handle:\n"
        "        handle.write('run\\n')\n"
        "    if qux.a(1) == 0:\n"
        "        time.sleep(60)\n"
        "    assert qux.a(1) in (2, 0)\n"
    )
    test_file = write_test_file(tmp_path, source)

    result = run_score(repo_root, test_file)

    assert field(result, "mutation_error") is None
    assert field(result, "killed") == 1
    assert marker.is_file()
    lines = marker.read_text().splitlines()
    assert len(lines) == 3, lines