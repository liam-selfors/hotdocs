# hotdocs-criterion: sha256:24fe7979f5b4e864f690358873b251a9425b9b2142b741f1ab2baf7be96bc958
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


def write_test_file(tmp_path, name, source):
    tests_dir = tmp_path / "tests"
    tests_dir.mkdir(parents=True, exist_ok=True)
    path = tests_dir / name
    path.write_text(source)
    return str(path.resolve())


def run_score(repo_root, tests):
    run_environment = load_run_environment()
    environment = run_environment.prepare("comp-qux", repo_root)
    try:
        assert field(environment, "ok") is True, field(environment, "failure_message")
        return mutation_scorer.score("comp-qux", repo_root, tests, environment)
    finally:
        environment.close()


def set_common_env(monkeypatch):
    monkeypatch.setenv("HOTDOCS_CONTAINED", "1")
    monkeypatch.setenv("HOTDOCS_MUTATION_JOBS", "1")
    monkeypatch.setattr(os, "getloadavg", lambda: (0.0, 0.0, 0.0))


def test_fast_test_own_limit_kills_mutant(tmp_path, monkeypatch):
    set_common_env(monkeypatch)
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
    test_path = write_test_file(tmp_path, "test_qux_fast_slow.py", source)

    result = run_score(repo_root, [test_path])

    assert field(result, "mutation_error") is None
    assert field(result, "mutants") == 1
    assert field(result, "killed") == 1
    assert field(result, "survivors") == []


def test_slow_test_inside_both_limits_survives(tmp_path, monkeypatch):
    set_common_env(monkeypatch)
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
    test_path = write_test_file(tmp_path, "test_qux_long.py", source)

    result = run_score(repo_root, [test_path])

    assert field(result, "mutation_error") is None
    assert field(result, "mutants") == 1
    assert field(result, "killed") == 0
    assert field(result, "survivors") == ["qux.py:2: x + 1 -> x - 1"]


def test_timed_out_mutant_under_low_load_not_rerun(tmp_path, monkeypatch):
    set_common_env(monkeypatch)
    monkeypatch.setattr(os, "cpu_count", lambda: 4)
    monkeypatch.setattr(os, "getloadavg", lambda: (1.5, 0.0, 0.0))
    repo_root = make_repo(tmp_path)
    marker = (tmp_path / "outside" / "marker.txt").resolve()
    marker.parent.mkdir(parents=True)
    source = (
        "import time\n"
        "import qux\n"
        "\n"
        "MARKER = " + repr(str(marker)) + "\n"
        "\n"
        "\n"
        "def test_marks():\n"
        "    with open(MARKER, 'a') as handle:\n"
        "        handle.write('run\\n')\n"
        "    if qux.a(1) == 0:\n"
        "        time.sleep(60)\n"
        "    assert qux.a(1) in (2, 0)\n"
    )
    test_path = write_test_file(tmp_path, "test_qux_marker.py", source)

    result = run_score(repo_root, [test_path])

    assert field(result, "mutation_error") is None
    assert field(result, "killed") == 1
    lines = marker.read_text().splitlines()
    assert len(lines) == 3, lines