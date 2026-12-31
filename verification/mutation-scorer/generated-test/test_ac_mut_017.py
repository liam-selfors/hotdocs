# hotdocs-criterion: sha256:40a5ee295f7367b4958e293d2e1499880918e1ca400fb8ec1fbafef8738ec4c1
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

TEST_SOURCE = "\n".join([
    "import os",
    "import tempfile",
    "from pathlib import Path",
    "",
    "import qux",
    "",
    "ROOT = Path(qux.__file__).resolve().parents[2]",
    "",
    "",
    "def test_copy_is_fresh_and_a_works():",
    "    assert (ROOT / " + repr("data/keep.txt") + ").read_text() == " + repr("x"),
    "    assert (ROOT / " + repr("data/gone.txt") + ").exists()",
    "    assert not (ROOT / " + repr("data/new.txt") + ").exists()",
    "    assert not (ROOT / " + repr("data/made") + ").exists()",
    "    (ROOT / " + repr("data/keep.txt") + ").write_text(" + repr("y") + ")",
    "    (ROOT / " + repr("data/gone.txt") + ").unlink()",
    "    (ROOT / " + repr("data/new.txt") + ").write_text(" + repr("n") + ")",
    "    (ROOT / " + repr("data/made") + ").mkdir()",
    "    (ROOT / " + repr("data/made/f.txt") + ").write_text(" + repr("f") + ")",
    "    fd, p = tempfile.mkstemp()",
    "    with os.fdopen(fd, " + repr("wb") + ") as fh:",
    "        fh.write(b" + repr("\0")[0:0] + "'\\x00' * (1024 * 1024))",
    "    assert qux.a(1) == 2",
    "",
])

COMPONENT_MD = (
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


def build(tmp_path, many=0):
    repo_root = tmp_path / "repo"
    comp = repo_root / "specs" / "components" / "qux"
    comp.mkdir(parents=True)
    (comp / "component.md").write_text(COMPONENT_MD)
    code = repo_root / "gen" / "qux"
    code.mkdir(parents=True)
    (code / "qux.py").write_text(QUX_SOURCE)
    data = repo_root / "data"
    data.mkdir()
    (data / "keep.txt").write_text("x")
    (data / "gone.txt").write_text("g")
    if many:
        many_dir = data / "many"
        many_dir.mkdir()
        for i in range(many):
            (many_dir / ("f" + str(i) + ".txt")).write_bytes(b"")
    tests_dir = tmp_path / "tests"
    tests_dir.mkdir()
    test_file = tests_dir / "test_keep_copy.py"
    test_file.write_text(TEST_SOURCE)
    return repo_root, test_file


def run_score(monkeypatch, repo_root, test_file):
    monkeypatch.setenv("HOTDOCS_MUTATION_JOBS", "1")
    monkeypatch.setattr(mutation_scorer.os, "getloadavg", lambda: (0.0, 0.0, 0.0))
    run_env_path = (
        Path(mutation_scorer.__file__).resolve().parents[1]
        / "run-environment" / "run_environment.py"
    )
    run_environment = load_module(run_env_path, "run_environment")
    env = run_environment.prepare("comp-qux", repo_root)
    try:
        assert field(env, "ok") is True, field(env, "failure_message")
        return mutation_scorer.score("comp-qux", repo_root, [str(test_file)], env)
    finally:
        env.close()


def check_source_untouched(repo_root):
    assert (repo_root / "data" / "keep.txt").read_text() == "x"
    assert (repo_root / "data" / "gone.txt").exists()
    assert (repo_root / "data" / "gone.txt").read_text() == "g"
    assert not (repo_root / "data" / "new.txt").exists()
    assert not (repo_root / "data" / "made").exists()


def test_each_run_starts_on_a_fresh_copy(tmp_path, monkeypatch):
    repo_root, test_file = build(tmp_path)
    result = run_score(monkeypatch, repo_root, test_file)

    assert field(result, "mutation_error") is None
    assert field(result, "faulty_tests") == []
    assert field(result, "survivors") == [SPARE_SITE]
    mutants = field(result, "mutants")
    assert mutants == 2
    assert field(result, "killed") == mutants - 1
    check_source_untouched(repo_root)


def test_copy_files_not_counted_against_entry_cap(tmp_path, monkeypatch):
    repo_root, test_file = build(tmp_path, many=26000)
    result = run_score(monkeypatch, repo_root, test_file)

    assert field(result, "mutation_error") is None
    assert field(result, "survivors") == [SPARE_SITE]
    mutants = field(result, "mutants")
    assert mutants == 2
    assert field(result, "killed") == mutants - 1
    check_source_untouched(repo_root)