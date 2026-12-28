# hotdocs-criterion: sha256:e5bfc0a888cecd977104268086ed70be77d8825356e7c5526f63d4aa8a5c4faa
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


def load_run_environment():
    path = (
        Path(mutation_scorer.__file__).resolve().parents[1]
        / "run-environment"
        / "run_environment.py"
    )
    return load_module(path, "run_environment")


def make_stand_in_sandbox_exec(base):
    bin_dir = base / "bin"
    bin_dir.mkdir()
    log = bin_dir / "sandbox-exec.log"
    script = (
        "#!/bin/sh\n"
        + "printf 'cwd=%s\\t%s\\n' \"$(pwd -P)\" \"$*\" >> '"
        + str(log)
        + "'\n"
        + "for last; do :; done\n"
        + "if [ \"$last\" = \"/usr/bin/true\" ]; then exit 0; fi\n"
        + "shift 2\n"
        + "exec \"$@\"\n"
    )
    tool = bin_dir / "sandbox-exec"
    tool.write_text(script)
    tool.chmod(tool.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    return bin_dir


def build_fixture(base, mutation_jobs_line):
    repo_root = base / "repo"
    comp_dir = repo_root / "specs" / "components" / "qux"
    comp_dir.mkdir(parents=True)
    frontmatter = (
        "---\n"
        + "id: comp-qux\n"
        + "title: Qux\n"
        + "status: draft\n"
        + "owners: [a]\n"
        + "sealed: true\n"
        + "source_path: legacy/qux/\n"
        + (mutation_jobs_line + "\n" if mutation_jobs_line else "")
        + "---\n"
        + "\n"
        + "# Qux\n"
    )
    (comp_dir / "component.md").write_text(frontmatter)

    code_dir = repo_root / "gen" / "qux"
    code_dir.mkdir(parents=True)
    (code_dir / "qux.py").write_text(
        "def a(x):\n"
        + "    return x + 1\n"
        + "\n"
        + "\n"
        + "def b(x):\n"
        + "    return x * 3\n"
        + "\n"
        + "\n"
        + "def c(x):\n"
        + "    return x - 2\n"
    )

    log = base / "cwd-log" / "cwd.log"
    log.parent.mkdir()
    log.write_text("")

    tests_dir = base / "tests"
    tests_dir.mkdir()
    test_file = tests_dir / "test_qux.py"
    test_file.write_text(
        "import os\n"
        + "\n"
        + "import qux\n"
        + "\n"
        + "LOG = " + repr(str(log)) + "\n"
        + "\n"
        + "\n"
        + "def test_qux():\n"
        + "    with open(LOG, 'a') as handle:\n"
        + "        handle.write(os.getcwd() + '\\n')\n"
        + "    assert qux.a(1) == 2\n"
        + "    assert qux.b(2) == 6\n"
        + "    assert qux.c(5) == 3\n"
    )
    return repo_root, test_file, log


def setup_containment(monkeypatch, base):
    bin_dir = make_stand_in_sandbox_exec(base)
    monkeypatch.setenv("PATH", str(bin_dir) + os.pathsep + os.environ.get("PATH", ""))
    monkeypatch.delenv("HOTDOCS_CONTAINED", raising=False)
    monkeypatch.setattr(sys, "platform", "darwin")
    monkeypatch.setenv("HOTDOCS_MUTATION_JOBS", "2")


def distinct_dirs(log):
    return {line.strip() for line in log.read_text().splitlines() if line.strip()}


def is_under(path, root):
    try:
        Path(path).resolve().relative_to(root.resolve())
        return True
    except ValueError:
        return False


def run_score(repo_root, test_file):
    run_environment = load_run_environment()
    environment = run_environment.prepare("comp-qux", repo_root)
    try:
        assert field(environment, "ok") is True
        return mutation_scorer.score("comp-qux", repo_root, [str(test_file)], environment)
    finally:
        environment.close()


def test_two_jobs_use_two_sandbox_copies_outside_repo_root(tmp_path, monkeypatch):
    setup_containment(monkeypatch, tmp_path)
    repo_root, test_file, log = build_fixture(tmp_path, None)

    result = run_score(repo_root, test_file)

    assert field(result, "mutation_error") is None
    assert field(result, "mutation_score") == 1.0
    assert field(result, "mutants") == 3
    assert field(result, "survivors") == []

    dirs = distinct_dirs(log)
    assert len(dirs) == 2, dirs
    for d in dirs:
        assert not is_under(d, repo_root), d


def test_mutation_jobs_one_in_frontmatter_uses_one_copy(tmp_path, monkeypatch):
    setup_containment(monkeypatch, tmp_path)
    repo_root, test_file, log = build_fixture(tmp_path, "mutation_jobs: 1")

    result = run_score(repo_root, test_file)

    assert field(result, "mutation_error") is None
    assert field(result, "mutation_score") == 1.0
    assert field(result, "mutants") == 3

    dirs = distinct_dirs(log)
    assert len(dirs) == 1, dirs
    for d in dirs:
        assert not is_under(d, repo_root), d