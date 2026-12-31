# hotdocs-criterion: sha256:a04bf660e587811800bca30b2b67293ae898af49adc46c728bec9a9923b6a77a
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


SANDBOX_EXEC_SCRIPT = (
    "#!/bin/sh\n"
    "log=\"$(dirname \"$0\")/sandbox-exec.log\"\n"
    "printf 'cwd=%s\\t%s\\n' \"$(pwd -P)\" \"$*\" >> \"$log\"\n"
    "last=\"\"\n"
    "for a in \"$@\"; do last=\"$a\"; done\n"
    "if [ \"$last\" = \"/usr/bin/true\" ]; then\n"
    "    exit 0\n"
    "fi\n"
    "shift 2\n"
    "exec \"$@\"\n"
)


def _write_fixture(repo_root):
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
    (code_dir / "qux.py").write_text("def a(x):\n    return x + 1\n")


def _make_bin(base):
    bin_dir = base / "bin"
    bin_dir.mkdir()
    script = bin_dir / "sandbox-exec"
    script.write_text(SANDBOX_EXEC_SCRIPT)
    script.chmod(script.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    return bin_dir


def test_ac_mut_024(tmp_path, monkeypatch):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    _write_fixture(repo_root)

    tests_dir = tmp_path / "tests"
    tests_dir.mkdir()
    test_file = tests_dir / "test_qux.py"
    test_file.write_text(
        "import qux\n"
        "\n"
        "\n"
        "def test_a():\n"
        "    assert qux.a(1) == 2\n"
    )

    tools_dir = tmp_path / "tools"
    tools_dir.mkdir()
    bin_dir = _make_bin(tools_dir)
    log_path = bin_dir / "sandbox-exec.log"

    run_env_path = (
        Path(mutation_scorer.__file__).resolve().parents[1]
        / "run-environment"
        / "run_environment.py"
    )
    run_environment = load_module(run_env_path, "run_environment")

    environment = run_environment.prepare("comp-qux", repo_root)
    try:
        assert field(environment, "ok") is True

        monkeypatch.setenv(
            "PATH", str(bin_dir) + os.pathsep + os.environ.get("PATH", "")
        )
        monkeypatch.delenv("HOTDOCS_CONTAINED", raising=False)
        monkeypatch.setenv("HOTDOCS_MUTATION_JOBS", "1")
        monkeypatch.setattr(sys, "platform", "darwin")

        result = mutation_scorer.score(
            "comp-qux", repo_root, [str(test_file.resolve())], environment
        )
    finally:
        environment.close()

    assert field(result, "mutation_score") == 1.0, (
        "mutation_error: " + repr(field(result, "mutation_error"))
    )

    assert log_path.is_file(), "the stand-in sandbox-exec was never started"
    lines = [ln for ln in log_path.read_text().splitlines() if ln.strip()]
    runs = [ln for ln in lines if not ln.rstrip().endswith("/usr/bin/true")]

    assert len(runs) >= 3, "expected at least three non-probe lines, got: " + repr(lines)
    for line in runs:
        assert "(deny file-write*)" in line, "line lacks the write denial: " + repr(line)
        cwd_part = line.split("\t", 1)[0]
        assert cwd_part.startswith("cwd="), "malformed log line: " + repr(line)
        assert cwd_part.rstrip().endswith("/gen/qux"), (
            "run's cwd does not end /gen/qux: " + repr(line)
        )