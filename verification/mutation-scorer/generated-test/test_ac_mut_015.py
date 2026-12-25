# hotdocs-criterion: sha256:19fee989ac10e495a6b8c9e2293e13d57385783c46826ecf1b278a3242c332e6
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


UUID_RE = re.compile(
    r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$"
)


def _uuid_files(root):
    found = []
    for dirpath, dirnames, filenames in os.walk(root):
        for name in filenames:
            if UUID_RE.match(name):
                found.append(os.path.join(dirpath, name))
    return found


def _big_files(root, size):
    found = []
    for dirpath, dirnames, filenames in os.walk(root):
        for name in filenames:
            p = os.path.join(dirpath, name)
            try:
                if os.lstat(p).st_size >= size:
                    found.append(p)
            except OSError:
                pass
    return found


def test_ac_mut_015_run_writing_without_end_is_capped_and_killed(tmp_path, monkeypatch):
    repo_root = tmp_path / "repo"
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

    qux_lines = [
        "import os",
        "import tempfile",
        "import uuid",
        "",
        "",
        "def fill():",
        "    i = 0",
        "    while i != 3:",
        "        path = os.path.join(tempfile.gettempdir(), str(uuid.uuid4()))",
        "        with open(path, " + repr("wb") + ") as f:",
        "            f.write(bytes(" + repr(67108864) + "))",
        "        i = i + 1",
        "    return i",
        "",
    ]
    code_dir = repo_root / "gen" / "qux"
    code_dir.mkdir(parents=True)
    (code_dir / "qux.py").write_text("\n".join(qux_lines))
    inc_line = qux_lines.index("        i = i + 1") + 1
    target = "qux.py:" + str(inc_line) + ": i + 1 -> i - 1"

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
        + "    time.sleep(3)\n"
        + "    assert qux.fill() == 3\n"
    )

    run_env_path = (
        Path(mutation_scorer.__file__).resolve().parents[1]
        / "run-environment"
        / "run_environment.py"
    )
    run_environment = load_module(run_env_path, "run_environment")
    environment = run_environment.prepare("comp-qux", repo_root)
    try:
        assert field(environment, "ok") is True

        watched = tmp_path / "scorer-tmp"
        watched.mkdir()
        monkeypatch.setenv("TMPDIR", str(watched))
        monkeypatch.setenv("TMP", str(watched))
        monkeypatch.setenv("TEMP", str(watched))
        monkeypatch.setattr(tempfile, "tempdir", None)
        monkeypatch.setenv("HOTDOCS_MUTATION_JOBS", "1")
        monkeypatch.setattr(
            mutation_scorer.os, "getloadavg", lambda: (0.0, 0.0, 0.0)
        )

        start = time.monotonic()
        result = mutation_scorer.score(
            "comp-qux", repo_root, [str(test_file)], environment
        )
        elapsed = time.monotonic() - start

        assert field(result, "mutation_error") is None
        assert field(result, "mutants") >= 1
        assert field(result, "killed") >= 1
        survivors = field(result, "survivors")
        assert target not in survivors
        assert elapsed < 25, "score took " + repr(elapsed) + " seconds"

        assert _uuid_files(watched) == []
        assert _big_files(watched, 67108864) == []
        assert _uuid_files(repo_root) == []
    finally:
        environment.close()