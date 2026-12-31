# hotdocs-criterion: sha256:fc0d98854ca2b671eb849780b098c63e80d40da84566ce893d2d4da667949514
import importlib.util
import os
import stat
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
    "def b(x):\n"
    "    return x * 3\n"
    "\n"
    "\n"
    "def c(x):\n"
    "    return x - 2\n"
)


STAND_IN_SANDBOX_EXEC = (
    "#!/bin/sh\n"
    "d=\"$(dirname \"$0\")\"\n"
    "printf 'cwd=%s\\t%s\\n' \"$(pwd -P)\" \"$*\" >> \"$d/sandbox-exec.log\"\n"
    "last=\"\"\n"
    "for arg in \"$@\"; do last=\"$arg\"; done\n"
    "if [ \"$last\" = \"/usr/bin/true\" ]; then\n"
    "  exit 0\n"
    "fi\n"
    "shift 2\n"
    "exec \"$@\"\n"
)


def write_fixture(tmp_path, extra_frontmatter):
    repo_root = tmp_path / "repo"
    comp_dir = repo_root / "specs" / "components" / "qux"
    comp_dir.mkdir(parents=True)
    frontmatter = (
        "---\n"
        "id: comp-qux\n"
        "title: Qux\n"
        "status: draft\n"
        "owners: [team]\n"
        "sealed: true\n"
        "source_path: legacy/qux/\n"
        + extra_frontmatter
        + "---\n"
        "\n"
        "# Qux\n"
    )
    (comp_dir / "component.md").write_text(frontmatter)
    code_dir = repo_root / "gen" / "qux"
    code_dir.mkdir(parents=True)
    (code_dir / "qux.py").write_text(QUX_SOURCE)

    log_dir = tmp_path / "logs"
    log_dir.mkdir()
    log_path = log_dir / "cwd.log"

    tests_dir = tmp_path / "tests"
    tests_dir.mkdir()
    test_file = tests_dir / "test_qux_jobs.py"
    test_source = (
        "import os\n"
        "import qux\n"
        "\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "\n"
        "\n"
        "def test_qux():\n"
        "    with open(LOG, 'a') as f:\n"
        "        f.write(os.getcwd() + " + repr("\n") + ")\n"
        "    assert qux.a(1) == 2\n"
        "    assert qux.b(2) == 6\n"
        "    assert qux.c(5) == 3\n"
    )
    test_file.write_text(test_source)
    return repo_root, test_file, log_path


def install_stand_in_box(tmp_path, monkeypatch):
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    tool = bin_dir / "sandbox-exec"
    tool.write_text(STAND_IN_SANDBOX_EXEC)
    tool.chmod(tool.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    monkeypatch.setenv("PATH", str(bin_dir) + os.pathsep + os.environ.get("PATH", ""))
    monkeypatch.delenv("HOTDOCS_CONTAINED", raising=False)
    monkeypatch.setattr(sys, "platform", "darwin")


def load_run_environment():
    path = (
        Path(mutation_scorer.__file__).resolve().parents[1]
        / "run-environment"
        / "run_environment.py"
    )
    return load_module(path, "run_environment")


def run_score(repo_root, test_file):
    run_environment = load_run_environment()
    environment = run_environment.prepare("comp-qux", repo_root)
    assert field(environment, "ok") is True, field(environment, "failure_message")
    try:
        return mutation_scorer.score("comp-qux", repo_root, [str(test_file)], environment)
    finally:
        environment.close()


def logged_directories(log_path):
    assert log_path.is_file(), "no test run wrote to the log"
    lines = [line for line in log_path.read_text().splitlines() if line.strip()]
    return set(lines)


def is_under(path, root):
    resolved = Path(path).resolve()
    root_resolved = Path(root).resolve()
    return resolved == root_resolved or root_resolved in resolved.parents


def test_two_jobs_use_two_sandbox_copies(tmp_path, monkeypatch):
    install_stand_in_box(tmp_path, monkeypatch)
    monkeypatch.setenv("HOTDOCS_MUTATION_JOBS", "2")
    repo_root, test_file, log_path = write_fixture(tmp_path, "")

    result = run_score(repo_root, test_file)

    assert field(result, "mutation_error") is None
    assert field(result, "mutation_score") == 1.0
    assert field(result, "mutants") == 3
    assert list(field(result, "survivors")) == []

    directories = logged_directories(log_path)
    assert len(directories) == 2, sorted(directories)
    for directory in directories:
        assert not is_under(directory, repo_root), directory


def test_mutation_jobs_one_in_frontmatter_uses_one_copy(tmp_path, monkeypatch):
    install_stand_in_box(tmp_path, monkeypatch)
    monkeypatch.setenv("HOTDOCS_MUTATION_JOBS", "2")
    repo_root, test_file, log_path = write_fixture(tmp_path, "mutation_jobs: 1\n")

    result = run_score(repo_root, test_file)

    assert field(result, "mutation_error") is None
    assert field(result, "mutation_score") == 1.0
    assert field(result, "mutants") == 3

    directories = logged_directories(log_path)
    assert len(directories) == 1, sorted(directories)