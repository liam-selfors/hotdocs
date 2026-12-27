# hotdocs-criterion: sha256:9b1ba2c1583b84f9810a95fc8b1771ac81fbd7739788bb6dd92f774dbc9d494e
import importlib.util
import os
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


SANDBOX_EXEC = (
    "#!/bin/sh\n"
    "printf 'cwd=%s\\t%s\\n' \"$(pwd -P)\" \"$*\" >> \"$(dirname \"$0\")/sandbox-exec.log\"\n"
    "for last; do :; done\n"
    "if [ \"$last\" = /usr/bin/true ]; then exit 0; fi\n"
    "shift 2\n"
    "exec \"$@\"\n"
)


def make_repo(tmp_path, code):
    repo = tmp_path / "repo"
    comp = repo / "specs" / "components" / "qux"
    comp.mkdir(parents=True)
    (comp / "component.md").write_text(COMPONENT_MD)
    gen = repo / "gen" / "qux"
    gen.mkdir(parents=True)
    (gen / "qux.py").write_text(code)
    return repo


def write_test(tmp_path, source):
    d = tmp_path / "tests"
    d.mkdir(parents=True, exist_ok=True)
    p = d / "test_qux_016.py"
    p.write_text(source)
    return str(p)


def make_logging_test_source(log_path, asserts):
    lines = [
        "import os\n",
        "import qux\n",
        "\n",
        "LOG = " + repr(str(log_path)) + "\n",
        "\n",
        "\n",
        "def test_qux():\n",
        "    with open(LOG, 'a') as f:\n",
        "        f.write(os.getcwd() + '\\n')\n",
    ]
    for a in asserts:
        lines.append("    assert " + a + "\n")
    return "".join(lines)


def install_no_tool(monkeypatch, tmp_path, interpreter):
    empty = tmp_path / "empty"
    empty.mkdir(exist_ok=True)
    monkeypatch.setenv(
        "PATH", str(empty) + os.pathsep + os.path.dirname(str(interpreter))
    )
    monkeypatch.delenv("HOTDOCS_CONTAINED", raising=False)
    monkeypatch.setattr(sys, "platform", "darwin")


def read_cwd_lines(log_path):
    assert log_path.is_file(), "no run wrote its working directory"
    return [ln.strip() for ln in log_path.read_text().splitlines() if ln.strip()]


def test_contained_by_sandbox_exec_with_write_rule(tmp_path, monkeypatch):
    code = "def a(x):\n    return x + 1\n"
    repo = make_repo(tmp_path, code)
    test_file = write_test(
        tmp_path,
        "import os\n"
        "import qux\n"
        "\n"
        "\n"
        "def test_qux():\n"
        "    assert qux.a(1) == 2\n"
        "    assert os.environ['HOTDOCS_CONTAINED'] == '1'\n",
    )
    run_environment = load_run_environment()
    env = run_environment.prepare("comp-qux", repo)
    try:
        assert field(env, "ok") is True
        bin_dir = tmp_path / "bin"
        bin_dir.mkdir()
        script = bin_dir / "sandbox-exec"
        script.write_text(SANDBOX_EXEC)
        script.chmod(0o755)
        monkeypatch.setenv("PATH", str(bin_dir) + os.pathsep + os.environ.get("PATH", ""))
        monkeypatch.delenv("HOTDOCS_CONTAINED", raising=False)
        monkeypatch.setattr(sys, "platform", "darwin")

        result = mutation_scorer.score("comp-qux", repo, [test_file], env)
    finally:
        env.close()

    assert field(result, "mutation_score") == 1.0
    assert field(result, "containment") == "contained by sandbox-exec"

    log = bin_dir / "sandbox-exec.log"
    assert log.is_file()
    real_repo = Path(os.path.realpath(str(repo)))
    write_lines = [ln for ln in log.read_text().splitlines() if "(deny file-write*)" in ln]
    assert write_lines, "no run had the write rule"
    for line in write_lines:
        head = line.split("\t", 1)[0]
        assert head.startswith("cwd=")
        cwd = head[len("cwd="):]
        assert cwd.endswith("/gen/qux"), line
        sandbox = cwd[: -len("/gen/qux")]
        assert '(subpath "' + sandbox in line, line
        sp = Path(sandbox)
        assert sp != real_repo and real_repo not in sp.parents, line
        assert sp != repo and repo not in sp.parents, line


def test_not_contained_one_job_signal_function_without_sites(tmp_path, monkeypatch):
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
    repo = make_repo(tmp_path, code)
    log_path = tmp_path / "cwd.log"
    test_file = write_test(
        tmp_path,
        make_logging_test_source(log_path, ["qux.a(1) == 2", "qux.b(2) == 6"]),
    )
    run_environment = load_run_environment()
    env = run_environment.prepare("comp-qux", repo)
    try:
        assert field(env, "ok") is True
        install_no_tool(monkeypatch, tmp_path, field(env, "interpreter"))
        monkeypatch.setenv("HOTDOCS_MUTATION_JOBS", "2")

        result = mutation_scorer.score("comp-qux", repo, [test_file], env)
    finally:
        env.close()

    assert field(result, "mutants") == 2
    assert field(result, "killed") == 2
    assert field(result, "signal_sites_skipped") == 0
    assert str(field(result, "containment")).startswith("not contained:")
    lines = read_cwd_lines(log_path)
    assert lines
    assert len(set(lines)) == 1, sorted(set(lines))
    assert lines[0].endswith("/gen/qux")


def test_not_contained_skips_site_in_signalling_function(tmp_path, monkeypatch):
    code = (
        "import os\n"
        "\n"
        "\n"
        "def tidy(ps):\n"
        "    for p in ps:\n"
        "        if p > 0:\n"
        "            stop(p)\n"
        "\n"
        "\n"
        "def stop(p):\n"
        "    os.kill(p, 9)\n"
        "\n"
        "\n"
        "def a(x):\n"
        "    return x + 1\n"
    )
    cmp_line = code.splitlines().index("        if p > 0:") + 1
    repo = make_repo(tmp_path, code)
    log_path = tmp_path / "cwd.log"
    test_file = write_test(tmp_path, make_logging_test_source(log_path, ["qux.a(1) == 2"]))
    run_environment = load_run_environment()
    env = run_environment.prepare("comp-qux", repo)
    try:
        assert field(env, "ok") is True
        install_no_tool(monkeypatch, tmp_path, field(env, "interpreter"))

        result = mutation_scorer.score("comp-qux", repo, [test_file], env)
    finally:
        env.close()

    assert field(result, "signal_sites_skipped") == 1
    assert field(result, "mutants") == 1
    prefix = "qux.py:" + str(cmp_line) + ":"
    for survivor in field(result, "survivors"):
        assert not survivor.startswith(prefix), survivor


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
    repo = make_repo(tmp_path, code)
    log_path = tmp_path / "cwd.log"
    test_file = write_test(
        tmp_path,
        make_logging_test_source(
            log_path, ["qux.a(1) == 2", "qux.b(2) == 6", "qux.c(5) == 3"]
        ),
    )
    run_environment = load_run_environment()
    env = run_environment.prepare("comp-qux", repo)
    try:
        assert field(env, "ok") is True
        monkeypatch.setenv("HOTDOCS_CONTAINED", "1")
        monkeypatch.setenv("HOTDOCS_MUTATION_JOBS", "2")

        result = mutation_scorer.score("comp-qux", repo, [test_file], env)
    finally:
        env.close()

    assert field(result, "mutants") == 3
    assert field(result, "killed") == 3
    assert field(result, "containment") == "contained by the caller"
    lines = read_cwd_lines(log_path)
    assert lines
    assert len(set(lines)) == 1, sorted(set(lines))
    assert lines[0].endswith("/gen/qux")