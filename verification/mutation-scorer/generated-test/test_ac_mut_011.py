# hotdocs-criterion: sha256:c3b344d2e9de9b6fe6300dc881540c50ba695363f91b34a3ffba5dc23d67e7dd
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


def write_test_file(tmp_path, name, source):
    tests_dir = tmp_path / "tests"
    tests_dir.mkdir(parents=True, exist_ok=True)
    path = tests_dir / name
    path.write_text(source)
    return str(path.resolve())


def common_setup(monkeypatch, load):
    monkeypatch.setenv("HOTDOCS_MUTATION_JOBS", "1")
    # The marker lies outside the sandbox; the scenarios rely on the runs
    # being able to write it, which a mutation run's sandbox-exec write
    # profile would forbid. Containment is not what this criterion tests.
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


def test_hang_caught_at_per_test_limit(tmp_path, monkeypatch):
    common_setup(monkeypatch, (0.0, 0.0, 0.0))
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
    test_path = write_test_file(tmp_path, "test_qux_hang.py", source)

    result, elapsed = run_score(repo_root, [test_path])

    assert field(result, "mutation_error") is None
    assert elapsed < 30, elapsed
    assert field(result, "mutants") == 1
    assert field(result, "killed") == 1
    assert list(field(result, "survivors")) == []


def test_timeout_under_load_reruns_alone_and_survives(tmp_path, monkeypatch):
    common_setup(monkeypatch, (float(os.cpu_count()) + 1.0, 0.0, 0.0))
    repo_root = make_repo(tmp_path)
    marker = tmp_path / "marker_loaded.txt"
    source = (
        "import time\n"
        "from pathlib import Path\n"
        "import qux\n"
        "\n"
        "MARKER = Path(" + repr(str(marker)) + ")\n"
        "\n"
        "\n"
        "def test_first():\n"
        "    assert qux.a(1) in (2, 0)\n"
        "    if qux.a(1) == 0 and not MARKER.exists():\n"
        "        MARKER.write_text('x\\n')\n"
        "        time.sleep(60)\n"
    )
    test_path = write_test_file(tmp_path, "test_qux_loaded.py", source)

    result, elapsed = run_score(repo_root, [test_path])

    assert field(result, "mutation_error") is None
    assert elapsed < 60, elapsed
    assert field(result, "mutants") == 1
    assert field(result, "killed") == 0
    assert list(field(result, "survivors")) == [SURVIVOR]
    assert marker.exists()


def test_timeout_unloaded_is_killed_without_rerun(tmp_path, monkeypatch):
    common_setup(monkeypatch, (0.0, 0.0, 0.0))
    repo_root = make_repo(tmp_path)
    marker = tmp_path / "marker_runs.txt"
    source = (
        "import time\n"
        "from pathlib import Path\n"
        "import qux\n"
        "\n"
        "MARKER = Path(" + repr(str(marker)) + ")\n"
        "\n"
        "\n"
        "def test_first():\n"
        "    assert qux.a(1) in (2, 0)\n"
        "    with open(MARKER, 'a') as handle:\n"
        "        handle.write('run\\n')\n"
        "    if qux.a(1) == 0:\n"
        "        time.sleep(60)\n"
    )
    test_path = write_test_file(tmp_path, "test_qux_runs.py", source)

    result, _elapsed = run_score(repo_root, [test_path])

    assert field(result, "mutation_error") is None
    assert field(result, "mutants") == 1
    assert field(result, "killed") == 1
    assert list(field(result, "survivors")) == []
    lines = marker.read_text().splitlines()
    assert len(lines) == 3, lines