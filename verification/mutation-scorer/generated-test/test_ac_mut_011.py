# hotdocs-criterion: sha256:9e8823587a13443f3700eaf334f1e8511f4133fa90125a37cb2f5048168051b4
import importlib.util
import os
import sys
import time
from pathlib import Path

import mutation_scorer


QUX_SOURCE = "def a(x):\n    return x + 1\n"
SURVIVOR = "qux.py:2: x + 1 -> x - 1"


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


def write_test(tmp_path, name, source):
    tests_dir = tmp_path / "tests"
    tests_dir.mkdir(parents=True, exist_ok=True)
    path = tests_dir / name
    path.write_text(source)
    return str(path.resolve())


def setup_env(monkeypatch, load):
    monkeypatch.setenv("HOTDOCS_MUTATION_JOBS", "1")
    # The marker lies outside the sandbox: the runs must be able to write it.
    monkeypatch.setenv("HOTDOCS_CONTAINED", "1")
    monkeypatch.setattr(mutation_scorer.os, "getloadavg", lambda: load)


def run_score(repo_root, tests):
    run_environment = load_run_environment()
    environment = run_environment.prepare("comp-qux", repo_root)
    try:
        assert field(environment, "ok") is True, field(environment, "failure_message")
        start = time.monotonic()
        result = mutation_scorer.score("comp-qux", repo_root, tests, environment)
        elapsed = time.monotonic() - start
    finally:
        environment.close()
    return result, elapsed


def test_hang_caught_at_the_tests_own_limit(tmp_path, monkeypatch):
    setup_env(monkeypatch, (0.0, 0.0, 0.0))
    repo_root = make_repo(tmp_path)
    source = (
        "import time\n"
        "import qux\n"
        "\n"
        "\n"
        "def test_first():\n"
        "    assert qux.a(1) in (2, 0)\n"
        "    if qux.a(1) == 0:\n"
        "        time.sleep(60)\n"
        "\n"
        "\n"
        "def test_second():\n"
        "    assert True\n"
        "    time.sleep(5)\n"
    )
    test_path = write_test(tmp_path, "test_qux_limit_one.py", source)

    result, elapsed = run_score(repo_root, [test_path])

    assert field(result, "mutation_error") is None
    assert elapsed < 30, elapsed
    assert field(result, "mutants") == 1
    assert field(result, "killed") == 1
    assert field(result, "survivors") == []


def test_timeout_under_load_reruns_alone_and_survives(tmp_path, monkeypatch):
    setup_env(monkeypatch, (os.cpu_count() + 1.0, 0.0, 0.0))
    repo_root = make_repo(tmp_path)
    marker = str((tmp_path / "marker_loaded.txt").resolve())
    source = (
        "import os\n"
        "import time\n"
        "import qux\n"
        "\n"
        "MARKER = " + repr(marker) + "\n"
        "\n"
        "\n"
        "def test_one():\n"
        "    assert qux.a(1) in (2, 0)\n"
        "    if qux.a(1) == 0 and not os.path.exists(MARKER):\n"
        "        with open(MARKER, 'w') as handle:\n"
        "            handle.write('hung\\n')\n"
        "        time.sleep(60)\n"
    )
    test_path = write_test(tmp_path, "test_qux_limit_two.py", source)

    result, elapsed = run_score(repo_root, [test_path])

    assert field(result, "mutation_error") is None
    assert elapsed < 60, elapsed
    assert field(result, "mutants") == 1
    assert field(result, "killed") == 0
    assert field(result, "survivors") == [SURVIVOR]
    assert Path(marker).exists()


def test_timeout_unloaded_is_killed_without_rerun(tmp_path, monkeypatch):
    setup_env(monkeypatch, (0.0, 0.0, 0.0))
    repo_root = make_repo(tmp_path)
    marker = str((tmp_path / "marker_runs.txt").resolve())
    source = (
        "import time\n"
        "import qux\n"
        "\n"
        "MARKER = " + repr(marker) + "\n"
        "\n"
        "\n"
        "def test_one():\n"
        "    assert qux.a(1) in (2, 0)\n"
        "    with open(MARKER, 'a') as handle:\n"
        "        handle.write('run\\n')\n"
        "    if qux.a(1) == 0:\n"
        "        time.sleep(60)\n"
    )
    test_path = write_test(tmp_path, "test_qux_limit_three.py", source)

    result, elapsed = run_score(repo_root, [test_path])

    assert field(result, "mutation_error") is None
    assert field(result, "mutants") == 1
    assert field(result, "killed") == 1
    assert field(result, "survivors") == []
    lines = Path(marker).read_text().splitlines()
    assert len(lines) == 3, lines