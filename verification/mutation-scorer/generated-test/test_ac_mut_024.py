# hotdocs-criterion: sha256:06c595fe77aa0c11360267a9c2042e6e4670f7adc4ea8a145ae462aa89ce9db7
import importlib.util
import os
import shlex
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
    code_dir = repo_root / "gen" / "qux"
    code_dir.mkdir(parents=True)
    (code_dir / "qux.py").write_text("def a(x):\n    return x + 1\n")


def _write_stand_in(bin_dir):
    bin_dir.mkdir(parents=True)
    log_path = bin_dir / "sandbox-exec.log"
    script = (
        "#!/bin/sh\n"
        "printf 'cwd=%s\\t%s\\n' \"$(pwd -P)\" \"$*\" >> "
        + shlex.quote(str(log_path))
        + "\n"
        "last=\n"
        "for arg in \"$@\"; do last=\"$arg\"; done\n"
        "if [ \"$last\" = /usr/bin/true ]; then\n"
        "    exit 0\n"
        "fi\n"
        "shift 2\n"
        "exec \"$@\"\n"
    )
    tool = bin_dir / "sandbox-exec"
    tool.write_text(script)
    tool.chmod(tool.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    return log_path


def test_ac_mut_024(tmp_path, monkeypatch):
    base = tmp_path.resolve()
    repo_root = base / "repo"
    repo_root.mkdir()
    _write_fixture(repo_root)

    tests_dir = base / "tests"
    tests_dir.mkdir()
    test_file = tests_dir / "test_qux_a.py"
    test_file.write_text(
        "import qux\n"
        "\n"
        "\n"
        "def test_a():\n"
        "    assert qux.a(1) == 2\n"
    )

    bin_dir = base / "bin"
    log_path = _write_stand_in(bin_dir)

    monkeypatch.setenv("PATH", str(bin_dir) + os.pathsep + os.environ.get("PATH", ""))
    monkeypatch.delenv("HOTDOCS_CONTAINED", raising=False)
    monkeypatch.setenv("HOTDOCS_MUTATION_JOBS", "1")
    monkeypatch.setattr(sys, "platform", "darwin")

    run_env_path = (
        Path(mutation_scorer.__file__).resolve().parents[1]
        / "run-environment"
        / "run_environment.py"
    )
    run_environment = load_module(run_env_path, "run_environment")

    environment = run_environment.prepare("comp-qux", repo_root)
    try:
        assert field(environment, "ok") is True
        result = mutation_scorer.score(
            "comp-qux", repo_root, [str(test_file)], environment
        )
    finally:
        environment.close()

    assert field(result, "mutation_score") == 1.0

    assert log_path.is_file()
    lines = [line for line in log_path.read_text().splitlines() if line.strip()]
    runs = [line for line in lines if not line.rstrip().endswith("/usr/bin/true")]
    assert len(runs) >= 3, lines
    for line in runs:
        assert "(deny file-write*)" in line, line
        cwd_part = line.split("\t", 1)[0]
        assert cwd_part.startswith("cwd="), line
        assert cwd_part.endswith("/gen/qux"), line