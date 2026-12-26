# hotdocs-criterion: sha256:18f82fce30965299b5509cf0f4a86fbb52d5f75c876f6fe16fec60071466ac05
import importlib.util
import os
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


def write_fixture(root, mutation_jobs_line):
    repo_root = root / "repo"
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
    )
    if mutation_jobs_line:
        frontmatter += "mutation_jobs: 1\n"
    frontmatter += "---\n\n# Qux\n"
    (comp_dir / "component.md").write_text(frontmatter)
    code_dir = repo_root / "gen" / "qux"
    code_dir.mkdir(parents=True)
    (code_dir / "qux.py").write_text(QUX_SOURCE)

    tests_dir = root / "tests"
    tests_dir.mkdir()
    test_file = tests_dir / "test_qux_all.py"
    test_file.write_text(TEST_SOURCE)
    return repo_root, test_file


def write_stand_in(root):
    bin_dir = root / "bin"
    bin_dir.mkdir()
    log = bin_dir / "sandbox-exec.log"
    script = (
        "#!/bin/sh\n"
        "printf 'cwd=%s\\t%s\\n' \"$(pwd -P)\" \"$*\" >> " + repr(str(log)) + "\n"
        "for last; do :; done\n"
        "if [ \"$last\" = \"/usr/bin/true\" ]; then\n"
        "  exit 0\n"
        "fi\n"
        "shift 2\n"
        "exec \"$@\"\n"
    )
    exe = bin_dir / "sandbox-exec"
    exe.write_text(script)
    exe.chmod(0o755)
    return bin_dir, log


def run_dirs(log):
    dirs = set()
    if not log.is_file():
        return dirs
    for line in log.read_text().splitlines():
        if not line.startswith("cwd="):
            continue
        head, _, args = line.partition("\t")
        if args.rstrip().endswith("/usr/bin/true"):
            continue
        cwd = head[len("cwd="):]
        if cwd.rstrip("/").endswith("/gen/qux"):
            dirs.add(cwd.rstrip("/"))
    return dirs


@pytest.mark.parametrize(
    "jobs_env, mutation_jobs_line, expected_dirs, check_counts",
    [
        ("0", False, 2, True),
        ("3", False, 3, False),
        ("3", True, 1, False),
    ],
)
def test_ac_mut_019_one_box_and_copy_per_job(
    tmp_path, monkeypatch, jobs_env, mutation_jobs_line, expected_dirs, check_counts
):
    repo_root, test_file = write_fixture(tmp_path, mutation_jobs_line)
    bin_dir, log = write_stand_in(tmp_path)

    run_env_path = (
        Path(mutation_scorer.__file__).resolve().parents[1]
        / "run-environment"
        / "run_environment.py"
    )
    run_environment = load_module(run_env_path, "run_environment")

    environment = run_environment.prepare("comp-qux", repo_root)
    try:
        assert field(environment, "ok") is True, field(environment, "failure_message")

        monkeypatch.setenv("PATH", str(bin_dir) + os.pathsep + os.environ.get("PATH", ""))
        monkeypatch.delenv("HOTDOCS_CONTAINED", raising=False)
        monkeypatch.setattr(sys, "platform", "darwin")
        monkeypatch.setenv("HOTDOCS_MUTATION_JOBS", jobs_env)

        result = mutation_scorer.score(
            "comp-qux", repo_root, [str(test_file.resolve())], environment
        )
    finally:
        environment.close()

    error = field(result, "mutation_error")
    log_text = log.read_text() if log.is_file() else "<no log>"
    assert error is None, error

    if check_counts:
        assert field(result, "mutants") == 3, result
        assert field(result, "killed") == 3, result

    dirs = run_dirs(log)
    assert len(dirs) == expected_dirs, (sorted(dirs), log_text)