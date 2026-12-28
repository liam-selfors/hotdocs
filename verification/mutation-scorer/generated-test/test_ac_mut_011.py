# hotdocs-criterion: sha256:7e8068bde56d5143541c54ede6d5013c61e92f0167c7c635cc474179d175b0a0
import importlib.util
import os
import sys
import time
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


QUX_SOURCE = "def a(x):\n    return x + 1\n"


def build_repo(tmp_path):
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
    tests_dir.mkdir(exist_ok=True)
    path = tests_dir / name
    path.write_text(source)
    return path.resolve()


def load_run_environment():
    path = (
        Path(mutation_scorer.__file__).resolve().parents[1]
        / "run-environment"
        / "run_environment.py"
    )
    return load_module(path, "run_environment")


def setup_env(monkeypatch, load):
    monkeypatch.setenv("HOTDOCS_MUTATION_JOBS", "1")
    monkeypatch.setenv("HOTDOCS_CONTAINED", "1")
    monkeypatch.setattr(mutation_scorer.os, "getloadavg", lambda: load)


def run_score(repo_root, tests):
    run_environment = load_run_environment()
    environment = run_environment.prepare("comp-qux", repo_root)
    try:
        assert field(environment, "ok") is True
        start = time.monotonic()
        result = mutation_scorer.score("comp-qux", repo_root, [str(t) for t in tests], environment)
        elapsed = time.monotonic() - start
    finally:
        environment.close()
    return result, elapsed


def test_hang_caught_at_test_limit(tmp_path, monkeypatch):
    repo_root = build_repo(tmp_path)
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
        "    time.sleep(2)\n"
    )
    test_file = write_test(tmp_path, "test_qux_hang.py", source)
    setup_env(monkeypatch, (0.0, 0.0, 0.0))

    result, elapsed = run_score(repo_root, [test_file])

    assert field(result, "mutation_error") is None
    assert field(result, "mutants") == 1
    assert field(result, "killed") == 1
    assert list(field(result, "survivors")) == []
    assert elapsed < 15, "score took " + repr(elapsed) + " seconds"


def test_loaded_timeout_rerun_alone_survives(tmp_path, monkeypatch):
    repo_root = build_repo(tmp_path)
    marker = (tmp_path / "marker.txt").resolve()
    source = (
        "import os\n"
        "import time\n"
        "import qux\n"
        "\n"
        "MARKER = " + repr(str(marker)) + "\n"
        "\n"
        "\n"
        "def test_it():\n"
        "    assert qux.a(1) in (2, 0)\n"
        "    if qux.a(1) == 0 and not os.path.exists(MARKER):\n"
        "        with open(MARKER, 'w') as handle:\n"
        "            handle.write('x\\n')\n"
        "        time.sleep(60)\n"
    )
    test_file = write_test(tmp_path, "test_qux_loaded.py", source)
    cpu = os.cpu_count()
    setup_env(monkeypatch, (cpu + 1.0, 0.0, 0.0))

    result, elapsed = run_score(repo_root, [test_file])

    assert field(result, "mutation_error") is None
    assert field(result, "mutants") == 1
    assert field(result, "killed") == 0
    assert list(field(result, "survivors")) == ["qux.py:2: x + 1 -> x - 1"]
    assert elapsed < 60, "score took " + repr(elapsed) + " seconds"
    assert marker.exists()


def test_unloaded_timeout_never_rerun(tmp_path, monkeypatch):
    repo_root = build_repo(tmp_path)
    marker = (tmp_path / "marker.txt").resolve()
    source = (
        "import time\n"
        "import qux\n"
        "\n"
        "MARKER = " + repr(str(marker)) + "\n"
        "\n"
        "\n"
        "def test_it():\n"
        "    assert qux.a(1) in (2, 0)\n"
        "    with open(MARKER, 'a') as handle:\n"
        "        handle.write('run\\n')\n"
        "    if qux.a(1) == 0:\n"
        "        time.sleep(60)\n"
    )
    test_file = write_test(tmp_path, "test_qux_unloaded.py", source)
    setup_env(monkeypatch, (0.0, 0.0, 0.0))

    result, _elapsed = run_score(repo_root, [test_file])

    assert field(result, "mutation_error") is None
    assert field(result, "mutants") == 1
    assert field(result, "killed") == 1
    assert list(field(result, "survivors")) == []
    lines = marker.read_text().splitlines()
    assert len(lines) == 3, "marker lines: " + repr(lines)