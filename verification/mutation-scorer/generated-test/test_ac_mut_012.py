# hotdocs-criterion: sha256:cce11fe94a1ce986f03d1e26de816025130a4c41d2dd473489e8043e2a71c5be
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


def _run_environment():
    path = (
        Path(mutation_scorer.__file__).resolve().parents[1]
        / "run-environment"
        / "run_environment.py"
    )
    return load_module(path, "run_environment")


def _install_stand_in_sandbox(tmp_path, monkeypatch):
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    log = bin_dir / "sandbox-exec.log"
    script = (
        "#!/bin/sh\n"
        "printf 'cwd=%s\\t%s\\n' \"$(pwd -P)\" \"$*\" >> " + repr(str(log)) + "\n"
        "for last in \"$@\"; do :; done\n"
        "if [ \"$last\" = /usr/bin/true ]; then\n"
        "  exit 0\n"
        "fi\n"
        "shift 2\n"
        "exec \"$@\"\n"
    )
    tool = bin_dir / "sandbox-exec"
    tool.write_text(script)
    tool.chmod(tool.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    monkeypatch.setenv("PATH", str(bin_dir) + os.pathsep + os.environ.get("PATH", ""))
    monkeypatch.delenv("HOTDOCS_CONTAINED", raising=False)
    monkeypatch.setattr(sys, "platform", "darwin")


def _build_fixture(tmp_path, extra_frontmatter):
    repo_root = tmp_path / "repo"
    comp_dir = repo_root / "specs" / "components" / "qux"
    comp_dir.mkdir(parents=True)
    frontmatter = (
        "---\n"
        "id: comp-qux\n"
        "title: Qux\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "sealed: true\n"
        "source_path: legacy/qux/\n"
        + extra_frontmatter
        + "---\n"
    )
    (comp_dir / "component.md").write_text(frontmatter + "\n# Qux\n")

    code_dir = repo_root / "gen" / "qux"
    code_dir.mkdir(parents=True)
    (code_dir / "qux.py").write_text(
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

    log_path = tmp_path / "outside" / "cwd.log"
    log_path.parent.mkdir(parents=True)

    tests_dir = tmp_path / "tests"
    tests_dir.mkdir()
    test_file = tests_dir / "test_qux_cwd.py"
    test_file.write_text(
        "import os\n"
        "\n"
        "import qux\n"
        "\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "\n"
        "\n"
        "def test_qux():\n"
        "    with open(LOG, 'a') as handle:\n"
        "        handle.write(os.getcwd() + '\\n')\n"
        "    assert qux.a(1) == 2\n"
        "    assert qux.b(2) == 6\n"
        "    assert qux.c(5) == 3\n"
    )
    return repo_root, test_file, log_path


def _score(repo_root, test_file):
    run_environment = _run_environment()
    environment = run_environment.prepare("comp-qux", repo_root)
    try:
        assert field(environment, "ok") is True, field(environment, "failure_message")
        return mutation_scorer.score(
            "comp-qux", repo_root, [str(test_file.resolve())], environment
        )
    finally:
        environment.close()


def _distinct_dirs(log_path):
    assert log_path.is_file(), "the test never wrote its log"
    lines = [line.strip() for line in log_path.read_text().splitlines()]
    return {line for line in lines if line}


def _is_under(path, root):
    try:
        Path(path).resolve().relative_to(root.resolve())
        return True
    except ValueError:
        return False


def test_two_jobs_use_two_sandbox_copies_outside_repo_root(tmp_path, monkeypatch):
    _install_stand_in_sandbox(tmp_path, monkeypatch)
    monkeypatch.setenv("HOTDOCS_MUTATION_JOBS", "2")
    repo_root, test_file, log_path = _build_fixture(tmp_path, "")

    result = _score(repo_root, test_file)

    assert field(result, "mutation_error") is None
    assert field(result, "mutation_score") == 1.0
    assert field(result, "mutants") == 3
    assert list(field(result, "survivors")) == []

    dirs = _distinct_dirs(log_path)
    assert len(dirs) == 2, dirs
    for d in dirs:
        assert not _is_under(d, repo_root), d


def test_mutation_jobs_one_in_frontmatter_uses_one_copy(tmp_path, monkeypatch):
    _install_stand_in_sandbox(tmp_path, monkeypatch)
    monkeypatch.setenv("HOTDOCS_MUTATION_JOBS", "2")
    repo_root, test_file, log_path = _build_fixture(tmp_path, "mutation_jobs: 1\n")

    result = _score(repo_root, test_file)

    assert field(result, "mutation_error") is None
    assert field(result, "mutation_score") == 1.0
    assert field(result, "mutants") == 3

    dirs = _distinct_dirs(log_path)
    assert len(dirs) == 1, dirs