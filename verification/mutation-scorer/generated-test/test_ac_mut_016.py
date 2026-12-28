# hotdocs-criterion: sha256:a5d16c6a4e6aa621b9517b9b59962547bdf2c604520474721cd1a5ba48cd21d4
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


COMPONENT_MD = (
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


def _make_repo(tmp_path, code):
    repo_root = tmp_path / "repo"
    comp = repo_root / "specs" / "components" / "qux"
    comp.mkdir(parents=True)
    (comp / "component.md").write_text(COMPONENT_MD)
    gen = repo_root / "gen" / "qux"
    gen.mkdir(parents=True)
    (gen / "qux.py").write_text(code)
    return repo_root


def _write_test(tmp_path, body):
    tests_dir = tmp_path / "tests"
    tests_dir.mkdir(parents=True, exist_ok=True)
    test_path = tests_dir / "test_qux_case.py"
    test_path.write_text(body)
    return test_path


def _cwd_test_source(log_path, asserts):
    src = (
        "import os\n"
        "import qux\n"
        "\n"
        "\n"
        "def test_qux():\n"
        "    with open(" + repr(str(log_path)) + ", 'a') as f:\n"
        "        f.write(os.getcwd() + '\\n')\n"
    )
    for line in asserts:
        src += "    " + line + "\n"
    return src


def _no_tool(monkeypatch, tmp_path, environment):
    empty = tmp_path / "empty-bin"
    empty.mkdir(exist_ok=True)
    interp = field(environment, "interpreter") or sys.executable
    monkeypatch.setenv(
        "PATH", str(empty) + os.pathsep + os.path.dirname(str(interp))
    )
    monkeypatch.delenv("HOTDOCS_CONTAINED", raising=False)
    monkeypatch.setattr(sys, "platform", "darwin")


def _cwd_lines(log_path):
    assert log_path.exists(), "no run appended its working directory"
    lines = [l for l in log_path.read_text().splitlines() if l != ""]
    assert lines, "no run appended its working directory"
    return lines


STAND_IN = (
    "#!/bin/sh\n"
    "printf 'cwd=%s\\t%s\\n' \"$(pwd -P)\" \"$*\" >> \"$(dirname \"$0\")/sandbox-exec.log\"\n"
    "last=''\n"
    "for last; do :; done\n"
    "if [ \"$last\" = \"/usr/bin/true\" ]; then\n"
    "    exit 0\n"
    "fi\n"
    "shift 2\n"
    "exec \"$@\"\n"
)


def test_contained_by_sandbox_exec_writes_limited_to_job_tmp(tmp_path, monkeypatch):
    code = "def a(x):\n    return x + 1\n"
    repo_root = _make_repo(tmp_path, code)
    test_path = _write_test(
        tmp_path,
        "import os\n"
        "import qux\n"
        "\n"
        "\n"
        "def test_qux():\n"
        "    assert qux.a(1) == 2\n"
        "    assert os.environ['HOTDOCS_CONTAINED'] == '1'\n",
    )
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    script = bin_dir / "sandbox-exec"
    script.write_text(STAND_IN)
    script.chmod(script.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    log = bin_dir / "sandbox-exec.log"

    run_environment = _run_environment()
    environment = run_environment.prepare("comp-qux", repo_root)
    try:
        monkeypatch.setenv("PATH", str(bin_dir) + os.pathsep + os.environ.get("PATH", ""))
        monkeypatch.delenv("HOTDOCS_CONTAINED", raising=False)
        monkeypatch.setattr(sys, "platform", "darwin")
        result = mutation_scorer.score("comp-qux", repo_root, [str(test_path)], environment)
    finally:
        environment.close()

    assert field(result, "mutation_score") == 1.0
    assert field(result, "containment") == "contained by sandbox-exec"

    assert log.exists()
    repo_real = repo_root.resolve()
    write_lines = [l for l in log.read_text().splitlines() if "(deny file-write*)" in l]
    assert write_lines, "no run used the write-limiting profile"
    for line in write_lines:
        assert line.startswith("cwd=")
        cwd = line.split("\t", 1)[0][len("cwd="):]
        assert cwd.endswith("/gen/qux"), line
        sandbox = cwd[: -len("/gen/qux")]
        assert "(subpath \"" + sandbox in line, line
        sandbox_path = Path(sandbox).resolve()
        assert sandbox_path != repo_real
        assert repo_real not in sandbox_path.parents, line


def test_no_tool_signal_free_runs_one_job(tmp_path, monkeypatch):
    code = (
        "import os\n"
        "\n"
        "\n"
        "def stop(p):\n"
        "    os.kill(p, 9)\n"
        "\n"
        "\n"
        "def a(x):\n"
        "    return x + 1\n"
        "\n"
        "\n"
        "def b(x):\n"
        "    return x * 3\n"
    )
    repo_root = _make_repo(tmp_path, code)
    log_dir = tmp_path / "logs"
    log_dir.mkdir()
    log = log_dir / "cwd.log"
    test_path = _write_test(
        tmp_path,
        _cwd_test_source(log, ["assert qux.a(1) == 2", "assert qux.b(2) == 6"]),
    )

    run_environment = _run_environment()
    environment = run_environment.prepare("comp-qux", repo_root)
    try:
        monkeypatch.setenv("HOTDOCS_MUTATION_JOBS", "2")
        _no_tool(monkeypatch, tmp_path, environment)
        result = mutation_scorer.score("comp-qux", repo_root, [str(test_path)], environment)
    finally:
        environment.close()

    assert field(result, "mutants") == 2
    assert field(result, "killed") == 2
    assert field(result, "signal_sites_skipped") == 0
    assert field(result, "containment").startswith("not contained:")
    lines = _cwd_lines(log)
    assert len(set(lines)) == 1, lines
    assert lines[0].endswith("/gen/qux")


def test_no_tool_skips_sites_in_signalling_function(tmp_path, monkeypatch):
    lines = [
        "import os",
        "",
        "",
        "def tidy(ps):",
        "    for p in ps:",
        "        if p > 0:",
        "            stop(p)",
        "",
        "",
        "def stop(p):",
        "    os.kill(p, 9)",
        "",
        "",
        "def a(x):",
        "    return x + 1",
    ]
    code = "\n".join(lines) + "\n"
    cmp_line = lines.index("        if p > 0:") + 1
    repo_root = _make_repo(tmp_path, code)
    log_dir = tmp_path / "logs"
    log_dir.mkdir()
    log = log_dir / "cwd.log"
    test_path = _write_test(tmp_path, _cwd_test_source(log, ["assert qux.a(1) == 2"]))

    run_environment = _run_environment()
    environment = run_environment.prepare("comp-qux", repo_root)
    try:
        _no_tool(monkeypatch, tmp_path, environment)
        result = mutation_scorer.score("comp-qux", repo_root, [str(test_path)], environment)
    finally:
        environment.close()

    assert field(result, "signal_sites_skipped") == 1
    assert field(result, "mutants") == 1
    for survivor in field(result, "survivors"):
        assert not survivor.startswith("qux.py:" + str(cmp_line) + ":"), survivor


def test_contained_by_caller_runs_one_job(tmp_path, monkeypatch):
    code = (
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
    repo_root = _make_repo(tmp_path, code)
    log_dir = tmp_path / "logs"
    log_dir.mkdir()
    log = log_dir / "cwd.log"
    test_path = _write_test(
        tmp_path,
        _cwd_test_source(
            log,
            ["assert qux.a(1) == 2", "assert qux.b(2) == 6", "assert qux.c(5) == 3"],
        ),
    )

    run_environment = _run_environment()
    environment = run_environment.prepare("comp-qux", repo_root)
    try:
        monkeypatch.setenv("HOTDOCS_MUTATION_JOBS", "2")
        _no_tool(monkeypatch, tmp_path, environment)
        monkeypatch.setenv("HOTDOCS_CONTAINED", "1")
        result = mutation_scorer.score("comp-qux", repo_root, [str(test_path)], environment)
    finally:
        environment.close()

    assert field(result, "mutants") == 3
    assert field(result, "killed") == 3
    assert field(result, "containment") == "contained by the caller"
    cwd_lines = _cwd_lines(log)
    assert len(set(cwd_lines)) == 1, cwd_lines
    assert cwd_lines[0].endswith("/gen/qux")