# hotdocs-criterion: sha256:cb5dc93f35a97381fc1e7932d42f13d8f59a4ede11140aa5015f9239d0b26ff0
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


UUID_NAME = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$")


def leftover_uuid_files(root):
    found = []
    for dirpath, dirnames, filenames in os.walk(root):
        for name in filenames:
            if UUID_NAME.match(name):
                found.append(os.path.join(dirpath, name))
    return found


def write_fixture(repo_root):
    comp_dir = repo_root / "specs" / "components" / "qux"
    comp_dir.mkdir(parents=True)
    (comp_dir / "component.md").write_text(
        "---\n"
        + "id: comp-qux\n"
        + "title: Qux\n"
        + "status: draft\n"
        + "owners: [qux-team]\n"
        + "sealed: true\n"
        + "source_path: legacy/qux/\n"
        + "---\n"
        + "\n"
        + "# Qux\n"
    )
    code_dir = repo_root / "gen" / "qux"
    code_dir.mkdir(parents=True)
    source = (
        "import os\n"
        + "import tempfile\n"
        + "import uuid\n"
        + "\n"
        + "\n"
        + "def fill():\n"
        + "    i = 0\n"
        + "    while i != 3:\n"
        + "        path = os.path.join(tempfile.gettempdir(), str(uuid.uuid4()))\n"
        + "        with open(path, " + repr("wb") + ") as handle:\n"
        + "            handle.write(bytes(" + repr(64 * 1024 * 1024) + "))\n"
        + "        i = i + 1\n"
        + "    return i\n"
    )
    (code_dir / "qux.py").write_text(source)
    lines = source.splitlines()
    line_no = next(n for n, text in enumerate(lines, start=1) if text.strip() == "i = i + 1")
    return line_no


def test_ac_mut_015_runaway_writer_is_capped_and_killed(tmp_path, monkeypatch):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    line_no = write_fixture(repo_root)

    tests_dir = tmp_path / "tests"
    tests_dir.mkdir()
    test_file = tests_dir / "test_qux_fill.py"
    test_file.write_text(
        "import time\n"
        + "\n"
        + "import qux\n"
        + "\n"
        + "\n"
        + "def test_fill():\n"
        + "    time.sleep(10)\n"
        + "    assert qux.fill() == 3\n"
    )

    scratch = tmp_path / "scratch"
    scratch.mkdir()
    monkeypatch.setenv("TMPDIR", str(scratch))
    monkeypatch.setattr(tempfile, "tempdir", str(scratch))

    monkeypatch.setenv("HOTDOCS_MUTATION_JOBS", "1")
    monkeypatch.setattr(mutation_scorer.os, "getloadavg", lambda: (0.0, 0.0, 0.0))

    run_env_path = (
        Path(mutation_scorer.__file__).resolve().parents[1]
        / "run-environment"
        / "run_environment.py"
    )
    run_environment = load_module(run_env_path, "run_environment")
    environment = run_environment.prepare("comp-qux", repo_root)
    assert field(environment, "ok") is True
    try:
        started = time.monotonic()
        result = mutation_scorer.score(
            "comp-qux", repo_root, [str(test_file.resolve())], environment
        )
        elapsed = time.monotonic() - started
    finally:
        environment.close()

    description = "qux.py:" + str(line_no) + ": i + 1 -> i - 1"

    assert field(result, "mutation_error") is None
    assert field(result, "mutants") >= 1
    assert field(result, "killed") >= 1
    survivors = field(result, "survivors")
    assert description not in survivors, survivors
    assert field(result, "killed") == field(result, "mutants") - len(survivors)
    assert elapsed < 90, "score took " + repr(elapsed) + " seconds"

    left = leftover_uuid_files(scratch)
    assert left == [], left
    assert leftover_uuid_files(repo_root) == []