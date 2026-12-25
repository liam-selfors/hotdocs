# hotdocs-criterion: sha256:2568694f5e36b4e49a707f924e89193997a85dd526879dfb5c03c0889bf77d0d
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


def make_repo(base):
    repo_root = base / "repo"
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
    gen_dir = repo_root / "gen" / "qux"
    gen_dir.mkdir(parents=True)
    (gen_dir / "qux.py").write_text(QUX_SOURCE)
    return repo_root


def write_test(base, name, source):
    tests_dir = base / "tests"
    tests_dir.mkdir(parents=True, exist_ok=True)
    path = tests_dir / name
    path.write_text(source)
    return path.resolve()


def run_score(repo_root, test_paths):
    run_environment = load_run_environment()
    env = run_environment.prepare("comp-qux", repo_root)
    try:
        assert field(env, "ok"), field(env, "failure_message")
        start = time.monotonic()
        result = mutation_scorer.score(
            "comp-qux", repo_root, [str(p) for p in test_paths], env
        )
        elapsed = time.monotonic() - start
    finally:
        env.close()
    return result, elapsed


def setup_load(monkeypatch, load):
    monkeypatch.setenv("HOTDOCS_MUTATION_JOBS", "1")
    monkeypatch.setattr(mutation_scorer.os, "getloadavg", lambda: load)


def test_hang_caught_at_per_test_limit(tmp_path, monkeypatch):
    setup_load(monkeypatch, (0.0, 0.0, 0.0))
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
    test_path = write_test(tmp_path, "test_qux_hang.py", source)

    result, elapsed = run_score(repo_root, [test_path])

    detail = repr(field(result, "mutation_error"))
    assert elapsed < 30, "took " + repr(elapsed) + " seconds; error " + detail
    assert field(result, "mutants") == 1, detail
    assert field(result, "killed") == 1, detail
    assert field(result, "survivors") == [], detail


def test_loaded_timeout_reruns_alone_and_survives(tmp_path, monkeypatch):
    setup_load(monkeypatch, (os.cpu_count() + 1.0, 0.0, 0.0))
    repo_root = make_repo(tmp_path)
    marker = (tmp_path / "marker.txt").resolve()
    source = (
        "import os\n"
        "import time\n"
        "import qux\n"
        "\n"
        "MARKER = " + repr(str(marker)) + "\n"
        "\n"
        "\n"
        "def test_one():\n"
        "    assert qux.a(1) in (2, 0)\n"
        "    if qux.a(1) == 0 and not os.path.exists(MARKER):\n"
        "        with open(MARKER, 'w') as handle:\n"
        "            handle.write('hung\\n')\n"
        "        time.sleep(60)\n"
    )
    test_path = write_test(tmp_path, "test_qux_loaded.py", source)

    result, elapsed = run_score(repo_root, [test_path])

    detail = repr(field(result, "mutation_error"))
    assert elapsed < 60, "took " + repr(elapsed) + " seconds; error " + detail
    assert field(result, "mutants") == 1, detail
    assert field(result, "killed") == 0, detail
    assert field(result, "survivors") == [SURVIVOR], detail


def test_unloaded_timeout_never_rerun(tmp_path, monkeypatch):
    setup_load(monkeypatch, (0.0, 0.0, 0.0))
    repo_root = make_repo(tmp_path)
    marker = (tmp_path / "marker.txt").resolve()
    source = (
        "import time\n"
        "import qux\n"
        "\n"
        "MARKER = " + repr(str(marker)) + "\n"
        "\n"
        "\n"
        "def test_one():\n"
        "    assert qux.a(1) in (2, 0)\n"
        "    with open(MARKER, 'a') as handle:\n"
        "        handle.write('run\\n')\n"
        "    if qux.a(1) == 0:\n"
        "        time.sleep(60)\n"
    )
    test_path = write_test(tmp_path, "test_qux_unloaded.py", source)

    result, elapsed = run_score(repo_root, [test_path])

    detail = repr(field(result, "mutation_error"))
    assert field(result, "mutants") == 1, detail
    assert field(result, "killed") == 1, detail
    assert field(result, "survivors") == [], detail
    assert marker.exists(), detail
    lines = marker.read_text().splitlines()
    assert len(lines) == 3, repr(lines)