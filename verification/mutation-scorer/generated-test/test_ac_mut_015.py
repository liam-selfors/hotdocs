# hotdocs-criterion: sha256:d5a7f58d2bf05f63feea6ae8ed29ba2e4b87775495d9a1b1f06a779204eda7ab
import importlib.util
import sys
import tempfile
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


QUX_SOURCE = (
    "import os\n"
    "import tempfile\n"
    "import uuid\n"
    "\n"
    "\n"
    "def fill():\n"
    "    i = 0\n"
    "    while i != 3:\n"
    "        path = os.path.join(tempfile.gettempdir(), str(uuid.uuid4()))\n"
    "        with open(path, " + repr("wb") + ") as f:\n"
    "            f.write(bytes(67108864))\n"
    "        i = i + 1\n"
    "    return i\n"
)

TEST_SOURCE = (
    "import time\n"
    "\n"
    "import qux\n"
    "\n"
    "\n"
    "def test_fill():\n"
    "    time.sleep(10)\n"
    "    assert qux.fill() == 3\n"
)


def _write_fixture(repo_root):
    comp_dir = repo_root / "specs" / "components" / "qux"
    comp_dir.mkdir(parents=True)
    (comp_dir / "component.md").write_text(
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
    gen_dir = repo_root / "gen" / "qux"
    gen_dir.mkdir(parents=True)
    (gen_dir / "qux.py").write_text(QUX_SOURCE)


def _line_of(source, text):
    for number, line in enumerate(source.splitlines(), start=1):
        if line.strip() == text:
            return number
    raise AssertionError("line not found: " + text)


def test_ac_mut_015_mutant_writing_without_end_is_stopped_at_cap_and_killed(tmp_path, monkeypatch):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    _write_fixture(repo_root)

    tests_dir = tmp_path / "tests"
    tests_dir.mkdir()
    test_file = tests_dir / "test_qux_fill.py"
    test_file.write_text(TEST_SOURCE)

    run_env_path = (
        Path(mutation_scorer.__file__).resolve().parents[1]
        / "run-environment"
        / "run_environment.py"
    )
    run_environment = load_module(run_env_path, "run_environment")
    environment = run_environment.prepare("comp-qux", repo_root)
    assert field(environment, "ok") is True

    # The scorer's own temporary folder: a fresh, empty directory, so that
    # anything it (or a run) leaves behind is visible after score returns.
    scorer_tmp = tmp_path / "scorer-tmp"
    scorer_tmp.mkdir()

    monkeypatch.setenv("HOTDOCS_MUTATION_JOBS", "1")
    monkeypatch.setattr(mutation_scorer.os, "getloadavg", lambda: (0.0, 0.0, 0.0))

    try:
        monkeypatch.setattr(tempfile, "tempdir", str(scorer_tmp))
        started = time.monotonic()
        result = mutation_scorer.score(
            "comp-qux", repo_root, [str(test_file.resolve())], environment
        )
        elapsed = time.monotonic() - started
        monkeypatch.setattr(tempfile, "tempdir", None)
    finally:
        monkeypatch.setattr(tempfile, "tempdir", None)
        environment.close()

    line = _line_of(QUX_SOURCE, "i = i + 1")
    description = "qux.py:" + str(line) + ": i + 1 -> i - 1"

    assert field(result, "mutation_error") is None
    mutants = field(result, "mutants")
    killed = field(result, "killed")
    survivors = list(field(result, "survivors"))
    assert mutants >= 1
    assert description not in survivors, survivors
    assert killed >= 1
    assert killed == mutants - len(survivors)

    assert elapsed < 90, "score took " + repr(elapsed) + " seconds"

    leftovers = sorted(str(p) for p in scorer_tmp.rglob("*"))
    assert leftovers == [], leftovers