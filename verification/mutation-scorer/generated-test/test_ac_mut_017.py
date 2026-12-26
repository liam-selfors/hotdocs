# hotdocs-criterion: sha256:3d4c817c92fe45371f219d23b2a885260eda2059930a0bb9e0ea73f9941dc2c2
import importlib.util
import sys
from pathlib import Path

import mutation_scorer


SPARE_SITE = "qux.py:6: a + b -> a - b"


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


QUX_SOURCE = (
    "def a(x):\n"
    "    return x + 1\n"
    "\n"
    "\n"
    "def spare(a, b):\n"
    "    return a + b\n"
)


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
    "def test_writes_into_the_repo():\n"
    "    assert (ROOT / " + repr("data/keep.txt") + ").read_text() == " + repr("x") + "\n"
    "    assert (ROOT / " + repr("data/gone.txt") + ").exists()\n"
    "    assert not (ROOT / " + repr("data/new.txt") + ").exists()\n"
    "    assert not (ROOT / " + repr("data/made") + ").exists()\n"
    "    (ROOT / " + repr("data/keep.txt") + ").write_text(" + repr("y") + ")\n"
    "    (ROOT / " + repr("data/gone.txt") + ").unlink()\n"
    "    (ROOT / " + repr("data/new.txt") + ").write_text(" + repr("new") + ")\n"
    "    (ROOT / " + repr("data/made") + ").mkdir()\n"
    "    (ROOT / " + repr("data/made/f.txt") + ").write_text(" + repr("f") + ")\n"
    "    fd, name = tempfile.mkstemp()\n"
    "    with os.fdopen(fd, " + repr("wb") + ") as handle:\n"
    "        handle.write(b" + repr("\0")[1:-1].join(["'", "'"]) + " * (1024 * 1024))\n"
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
        "owners: [team]\n"
        "sealed: true\n"
        "source_path: legacy/qux/\n"
        "---\n"
        "\n"
        "# Qux\n"
    )
    code_dir = repo_root / "gen" / "qux"
    code_dir.mkdir(parents=True)
    (code_dir / "qux.py").write_text(QUX_SOURCE)

    data_dir = repo_root / "data"
    data_dir.mkdir()
    (data_dir / "keep.txt").write_text("x")
    (data_dir / "gone.txt").write_text("g")
    if many:
        many_dir = data_dir / "many"
        many_dir.mkdir()
        for index in range(26000):
            open(many_dir / ("f" + str(index) + ".txt"), "wb").close()

    tests_dir = tmp_path / "tests"
    tests_dir.mkdir()
    test_file = tests_dir / "test_scenario.py"
    test_file.write_text(TEST_SOURCE)
    return repo_root, test_file


def run_score(monkeypatch, repo_root, test_file):
    monkeypatch.setenv("HOTDOCS_MUTATION_JOBS", "1")
    monkeypatch.setattr(mutation_scorer.os, "getloadavg", lambda: (0.0, 0.0, 0.0))
    run_environment = load_run_environment()
    environment = run_environment.prepare("comp-qux", repo_root)
    try:
        assert field(environment, "ok") is True, field(environment, "failure_message")
        return mutation_scorer.score(
            "comp-qux", repo_root, [str(test_file.resolve())], environment
        )
    finally:
        environment.close()


def assert_repo_untouched(repo_root):
    assert (repo_root / "data" / "keep.txt").read_text() == "x"
    assert (repo_root / "data" / "gone.txt").exists()
    assert (repo_root / "data" / "gone.txt").read_text() == "g"
    assert not (repo_root / "data" / "new.txt").exists()
    assert not (repo_root / "data" / "made").exists()


def test_each_run_starts_on_the_restored_copy(tmp_path, monkeypatch):
    repo_root, test_file = build_fixture(tmp_path)

    result = run_score(monkeypatch, repo_root, test_file)

    assert field(result, "mutation_error") is None
    assert field(result, "survivors") == [SPARE_SITE]
    assert field(result, "mutants") == 2
    assert field(result, "killed") == 1
    assert_repo_untouched(repo_root)


def test_copy_files_are_not_counted_against_the_entry_cap(tmp_path, monkeypatch):
    repo_root, test_file = build_fixture(tmp_path, many=True)

    result = run_score(monkeypatch, repo_root, test_file)

    assert field(result, "mutation_error") is None
    assert field(result, "survivors") == [SPARE_SITE]
    assert field(result, "mutants") == 2
    assert field(result, "killed") == 1
    assert_repo_untouched(repo_root)