# hotdocs-criterion: sha256:43254c833a0fd18205ffeba5f71c86b8ab73fda1359ee67ad7b776ed36d6934f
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

TEST_SOURCE = (
    "import qux\n"
    "\n"
    "\n"
    "def test_all_three():\n"
    "    assert qux.a(1) == 2\n"
    "    assert qux.b(2) == 6\n"
    "    assert qux.c(5) == 3\n"
)


def write_fixture(tmp_path, mutation_jobs_line):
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
    )
    if mutation_jobs_line:
        frontmatter = frontmatter + "mutation_jobs: 1\n"
    frontmatter = frontmatter + "---\n\n# Qux\n"
    (comp_dir / "component.md").write_text(frontmatter)
    code_dir = repo_root / "gen" / "qux"
    code_dir.mkdir(parents=True)
    (code_dir / "qux.py").write_text(QUX_SOURCE)

    tests_dir = tmp_path / "tests"
    tests_dir.mkdir()
    test_file = tests_dir / "test_qux_all.py"
    test_file.write_text(TEST_SOURCE)
    return repo_root, test_file.resolve()


def install_stand_in(tmp_path, monkeypatch):
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    log = bin_dir / "sandbox-exec.log"
    script = bin_dir / "sandbox-exec"
    log_q = "'" + str(log).replace("'", "'\\''") + "'"
    content = (
        "#!/bin/sh\n"
        "printf 'cwd=%s\\t%s\\n' \"$(pwd -P)\" \"$*\" >> " + log_q + "\n"
        "for last; do :; done\n"
        "if [ \"$last\" = \"/usr/bin/true\" ]; then exit 0; fi\n"
        "shift 2\n"
        "exec \"$@\"\n"
    )
    script.write_text(content)
    script.chmod(script.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    monkeypatch.setenv("PATH", str(bin_dir) + os.pathsep + os.environ.get("PATH", ""))
    monkeypatch.delenv("HOTDOCS_CONTAINED", raising=False)
    monkeypatch.setattr(sys, "platform", "darwin")
    return log


def run_cwds(log):
    assert log.is_file(), "the stand-in sandbox-exec was never run"
    cwds = []
    for line in log.read_text().splitlines():
        if not line.startswith("cwd="):
            continue
        cwd, _, args = line[len("cwd="):].partition("\t")
        if args.strip().endswith("/usr/bin/true"):
            continue
        if not cwd.replace("\\", "/").rstrip("/").endswith("/gen/qux"):
            continue
        cwds.append(cwd)
    return cwds


def run_score(tmp_path, monkeypatch, jobs, mutation_jobs_line):
    repo_root, test_file = write_fixture(tmp_path, mutation_jobs_line)
    log = install_stand_in(tmp_path, monkeypatch)
    monkeypatch.setenv("HOTDOCS_MUTATION_JOBS", jobs)
    re_path = (
        Path(mutation_scorer.__file__).resolve().parents[1]
        / "run-environment"
        / "run_environment.py"
    )
    run_environment = load_module(re_path, "run_environment")
    environment = run_environment.prepare("comp-qux", repo_root)
    try:
        assert field(environment, "ok") is True, field(environment, "failure_message")
        result = mutation_scorer.score("comp-qux", repo_root, [str(test_file)], environment)
    finally:
        environment.close()
    return result, log


def test_jobs_zero_means_default_two(tmp_path, monkeypatch):
    result, log = run_score(tmp_path, monkeypatch, "0", False)
    assert field(result, "mutation_error") is None, field(result, "mutation_error")
    assert field(result, "mutants") == 3
    assert field(result, "killed") == 3
    cwds = run_cwds(log)
    assert cwds, log.read_text()
    assert len(set(cwds)) == 2, sorted(set(cwds))


def test_jobs_three_uses_three_copies(tmp_path, monkeypatch):
    result, log = run_score(tmp_path, monkeypatch, "3", False)
    assert field(result, "mutation_error") is None, field(result, "mutation_error")
    assert field(result, "mutants") == 3
    cwds = run_cwds(log)
    assert len(set(cwds)) == 3, sorted(set(cwds))


def test_component_mutation_jobs_one_overrides(tmp_path, monkeypatch):
    result, log = run_score(tmp_path, monkeypatch, "3", True)
    assert field(result, "mutation_error") is None, field(result, "mutation_error")
    assert field(result, "mutants") == 3
    cwds = run_cwds(log)
    assert cwds, log.read_text()
    assert len(set(cwds)) == 1, sorted(set(cwds))