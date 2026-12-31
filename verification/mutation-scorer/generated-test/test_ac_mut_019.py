# hotdocs-criterion: sha256:5a169ad38ba9dcd3f45c16e283e6c9269897f1b23f9fdcca392386fcce8d0192
import importlib.util
import os
import stat
import sys
from pathlib import Path

import pytest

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

TEST_SOURCE = (
    "import qux\n"
    "\n"
    "\n"
    "def test_all_three():\n"
    "    assert qux.a(1) == 2\n"
    "    assert qux.b(2) == 6\n"
    "    assert qux.c(5) == 3\n"
)


def write_fixture(tmp_path, mutation_jobs_one):
    repo_root = tmp_path / "repo"
    comp_dir = repo_root / "specs" / "components" / "qux"
    comp_dir.mkdir(parents=True)
    frontmatter = (
        "---\n"
        "id: comp-qux\n"
        "title: Qux\n"
        "status: draft\n"
        "owners: [qux-team]\n"
        "sealed: true\n"
        "source_path: legacy/qux/\n"
    )
    if mutation_jobs_one:
        frontmatter = frontmatter + "mutation_jobs: 1\n"
    frontmatter = frontmatter + "---\n\n# Qux\n"
    (comp_dir / "component.md").write_text(frontmatter)

    gen_dir = repo_root / "gen" / "qux"
    gen_dir.mkdir(parents=True)
    (gen_dir / "qux.py").write_text(QUX_SOURCE)

    tests_dir = tmp_path / "tests"
    tests_dir.mkdir()
    test_file = tests_dir / "test_qux_all.py"
    test_file.write_text(TEST_SOURCE)
    return repo_root, test_file


def make_stand_in(tmp_path, monkeypatch):
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    log_path = bin_dir / "sandbox-exec.log"
    script = (
        "#!/bin/sh\n"
        "printf 'cwd=%s\\t%s\\n' \"$(pwd -P)\" \"$*\" >> " + repr(str(log_path)) + "\n"
        "last=\n"
        "for arg in \"$@\"; do last=\"$arg\"; done\n"
        "if [ \"$last\" = \"/usr/bin/true\" ]; then\n"
        "    exit 0\n"
        "fi\n"
        "shift 2\n"
        "exec \"$@\"\n"
    )
    script_path = bin_dir / "sandbox-exec"
    script_path.write_text(script)
    script_path.chmod(
        script_path.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH
    )
    monkeypatch.setenv("PATH", str(bin_dir) + os.pathsep + os.environ.get("PATH", ""))
    monkeypatch.delenv("HOTDOCS_CONTAINED", raising=False)
    monkeypatch.setattr(sys, "platform", "darwin")
    return log_path


def run_dirs(log_path, repo_root):
    dirs = set()
    if not log_path.exists():
        return dirs
    real_repo = os.path.realpath(str(repo_root))
    for line in log_path.read_text().splitlines():
        if not line.startswith("cwd="):
            continue
        cwd_part, _, args = line.partition("\t")
        if args.rstrip().endswith("/usr/bin/true"):
            continue
        cwd = cwd_part[len("cwd="):]
        p = Path(cwd)
        if p.name != "qux" or p.parent.name != "gen":
            continue
        if cwd == real_repo or cwd.startswith(real_repo + os.sep):
            continue
        dirs.add(cwd)
    return dirs


@pytest.mark.parametrize(
    "jobs_env, mutation_jobs_one, expected_dirs, check_counts",
    [
        ("0", False, 2, True),
        ("3", False, 3, False),
        ("3", True, 1, False),
    ],
)
def test_ac_mut_019(tmp_path, monkeypatch, jobs_env, mutation_jobs_one, expected_dirs, check_counts):
    repo_root, test_file = write_fixture(tmp_path, mutation_jobs_one)
    log_path = make_stand_in(tmp_path, monkeypatch)
    monkeypatch.setenv("HOTDOCS_MUTATION_JOBS", jobs_env)

    re_path = (
        Path(mutation_scorer.__file__).resolve().parents[1]
        / "run-environment"
        / "run_environment.py"
    )
    run_environment = load_module(re_path, "run_environment")
    environment = run_environment.prepare("comp-qux", repo_root)
    try:
        assert field(environment, "ok") is True
        result = mutation_scorer.score(
            "comp-qux", repo_root, [str(test_file.resolve())], environment
        )
    finally:
        environment.close()

    assert field(result, "mutation_error") is None

    if check_counts:
        assert field(result, "mutants") == 3
        assert field(result, "killed") == 3

    dirs = run_dirs(log_path, repo_root)
    assert len(dirs) == expected_dirs, (
        "expected "
        + repr(expected_dirs)
        + " distinct working directories, got "
        + repr(sorted(dirs))
    )