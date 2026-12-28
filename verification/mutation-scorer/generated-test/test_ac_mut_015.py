# hotdocs-criterion: sha256:3334c6c168aceb8d1db29293ff9b2de271ad78f61e829af51fac501776d5eabc
import importlib.util
import os
import re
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


UUID_RE = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$")


def uuid_entries(directory):
    found = set()
    try:
        names = os.listdir(directory)
    except OSError:
        return found
    for name in names:
        if UUID_RE.match(name):
            found.add(name)
    return found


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
    "        with open(path, 'wb') as handle:\n"
    "            handle.write(bytes(67108864))\n"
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
    "    time.sleep(3)\n"
    "    assert qux.fill() == 3\n"
)


def build_repo(repo_root):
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


def test_ac_mut_015_run_writing_without_end_is_stopped_at_cap(tmp_path, monkeypatch):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_repo(repo_root)

    tests_dir = tmp_path / "tests_outside"
    tests_dir.mkdir()
    test_file = tests_dir / "test_qux_fill.py"
    test_file.write_text(TEST_SOURCE)

    line_of_increment = None
    for number, line in enumerate(QUX_SOURCE.splitlines(), start=1):
        if line.strip() == "i = i + 1":
            line_of_increment = number
            break
    assert line_of_increment is not None
    expected_mutant = "qux.py:" + str(line_of_increment) + ": i + 1 -> i - 1"

    monkeypatch.setenv("HOTDOCS_MUTATION_JOBS", "1")
    monkeypatch.setattr(mutation_scorer.os, "getloadavg", lambda: (0.0, 0.0, 0.0))

    run_env_path = (
        Path(mutation_scorer.__file__).resolve().parents[1]
        / "run-environment"
        / "run_environment.py"
    )
    run_environment = load_module(run_env_path, "run_environment")

    temp_root = tempfile.gettempdir()
    before_entries = uuid_entries(temp_root)
    repo_code_before = sorted(
        str(p.relative_to(repo_root)) for p in (repo_root / "gen" / "qux").rglob("*")
    )

    environment = run_environment.prepare("comp-qux", repo_root)
    try:
        assert field(environment, "ok") is True, field(environment, "failure_message")

        start = time.monotonic()
        result = mutation_scorer.score(
            "comp-qux", repo_root, [str(test_file.resolve())], environment
        )
        elapsed = time.monotonic() - start
    finally:
        environment.close()

    assert field(result, "mutation_error") is None
    assert field(result, "mutants") >= 1
    survivors = field(result, "survivors")
    assert expected_mutant not in survivors, survivors
    assert field(result, "killed") >= 1
    assert elapsed < 30, "score took " + repr(elapsed) + " seconds"

    after_entries = uuid_entries(temp_root)
    left_over = sorted(after_entries - before_entries)
    assert left_over == [], left_over

    repo_code_after = sorted(
        str(p.relative_to(repo_root)) for p in (repo_root / "gen" / "qux").rglob("*")
        if "__pycache__" not in p.parts
    )
    repo_code_before_filtered = [p for p in repo_code_before if "__pycache__" not in p]
    assert repo_code_after == repo_code_before_filtered
    assert (repo_root / "gen" / "qux" / "qux.py").read_text() == QUX_SOURCE