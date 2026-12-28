# hotdocs-criterion: sha256:7da9331ab63ebe932deba257afb9b7b53ec418ea7fb43dac8183ed25898baf02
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


QUX_SOURCE = (
    "def a(x):\n"
    "    return x + 1\n"
    "\n"
    "\n"
    "def spare(a, b):\n"
    "    return a + b\n"
)

SPARE_SITE = "qux.py:6: a + b -> a - b"

TEST_SOURCE = (
    "import os\n"
    "import tempfile\n"
    "from pathlib import Path\n"
    "\n"
    "import qux\n"
    "\n"
    "ROOT = Path(qux.__file__).resolve().parents[2]\n"
    "\n"
    "\n"
    "def test_writes_then_checks_a():\n"
    "    assert (ROOT / 'data/keep.txt').read_text() == 'x'\n"
    "    assert (ROOT / 'data/gone.txt').exists()\n"
    "    assert not (ROOT / 'data/new.txt').exists()\n"
    "    assert not (ROOT / 'data/made').exists()\n"
    "    (ROOT / 'data/keep.txt').write_text('y')\n"
    "    (ROOT / 'data/gone.txt').unlink()\n"
    "    (ROOT / 'data/new.txt').write_text('n')\n"
    "    (ROOT / 'data/made').mkdir()\n"
    "    (ROOT / 'data/made/f.txt').write_text('f')\n"
    "    fd, path = tempfile.mkstemp()\n"
    "    with os.fdopen(fd, 'wb') as handle:\n"
    "        handle.write(b'\\0' * (1024 * 1024))\n"
    "    assert qux.a(1) == 2\n"
)


def build_fixture(tmp_path, many=False):
    repo_root = tmp_path / "repo"
    component_dir = repo_root / "specs" / "components" / "qux"
    component_dir.mkdir(parents=True)
    (component_dir / "component.md").write_text(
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
    data = repo_root / "data"
    data.mkdir()
    (data / "keep.txt").write_text("x")
    (data / "gone.txt").write_text("g")
    if many:
        many_dir = data / "many"
        many_dir.mkdir()
        for i in range(26000):
            open(many_dir / ("f" + repr(i) + ".txt"), "w").close()
    tests_dir = tmp_path / "tests"
    tests_dir.mkdir()
    test_path = tests_dir / "test_writes.py"
    test_path.write_text(TEST_SOURCE)
    return repo_root, test_path


def run_score(repo_root, test_path):
    run_environment = load_module(
        Path(mutation_scorer.__file__).resolve().parents[1]
        / "run-environment"
        / "run_environment.py",
        "run_environment",
    )
    env = run_environment.prepare("comp-qux", repo_root)
    try:
        assert field(env, "ok") is True, field(env, "failure_message")
        return mutation_scorer.score(
            "comp-qux", repo_root, [str(test_path.resolve())], env
        )
    finally:
        env.close()


def setup_env(monkeypatch):
    monkeypatch.setenv("HOTDOCS_MUTATION_JOBS", "1")
    monkeypatch.setattr(
        mutation_scorer.os, "getloadavg", lambda: (0.0, 0.0, 0.0)
    )


def test_each_run_starts_on_the_restored_copy(tmp_path, monkeypatch):
    setup_env(monkeypatch)
    repo_root, test_path = build_fixture(tmp_path)

    result = run_score(repo_root, test_path)

    assert field(result, "mutation_error") is None
    assert list(field(result, "survivors")) == [SPARE_SITE]
    assert field(result, "mutants") == 2
    assert field(result, "killed") == 1
    assert field(result, "mutation_score") == 0.5
    assert (repo_root / "data" / "keep.txt").read_text() == "x"
    assert (repo_root / "data" / "gone.txt").exists()
    assert not (repo_root / "data" / "new.txt").exists()
    assert not (repo_root / "data" / "made").exists()


def test_copy_files_not_counted_against_entry_cap(tmp_path, monkeypatch):
    setup_env(monkeypatch)
    repo_root, test_path = build_fixture(tmp_path, many=True)

    result = run_score(repo_root, test_path)

    assert field(result, "mutation_error") is None
    assert list(field(result, "survivors")) == [SPARE_SITE]
    assert field(result, "mutants") == 2
    assert field(result, "killed") == 1
    assert (repo_root / "data" / "keep.txt").read_text() == "x"
    assert (repo_root / "data" / "gone.txt").exists()