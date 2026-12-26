# hotdocs-criterion: sha256:7ce4a8e0db766b8b4f573f30dcd60628f4f7f19147bdfede6f4f013d5362e4e0
import importlib.util
import os
import shlex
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
    path = Path(mutation_scorer.__file__).resolve().parents[1] / "run-environment" / "run_environment.py"
    return load_module(path, "run_environment")


COMPONENT_MD = (
    "---\n"
    "id: comp-qux\n"
    "title: Qux\n"
    "status: draft\n"
    "owners: [pipeline-team]\n"
    "sealed: true\n"
    "source_path: legacy/qux/\n"
    "---\n"
    "\n"
    "# Qux\n"
)


def make_repo(tmp_path, code):
    repo_root = tmp_path / "repo"
    comp = repo_root / "specs" / "components" / "qux"
    comp.mkdir(parents=True)
    (comp / "component.md").write_text(COMPONENT_MD)
    gen = repo_root / "gen" / "qux"
    gen.mkdir(parents=True)
    (gen / "qux.py").write_text(code)
    return repo_root


def write_test(tmp_path, name, body):
    tests_dir = tmp_path / "tests"
    tests_dir.mkdir(exist_ok=True)
    path = tests_dir / name
    path.write_text(body)
    return path


def cwd_logging_lines(log):
    return (
        "    with open(" + repr(str(log)) + ", \"a\") as f:\n"
        "        f.write(os.getcwd() + \"\\n\")\n"
    )


def no_tool(monkeypatch, tmp_path, env):
    empty = tmp_path / "empty"
    empty.mkdir(exist_ok=True)
    interp = field(env, "interpreter") or sys.executable
    monkeypatch.setenv("PATH", str(empty) + os.pathsep + os.path.dirname(str(interp)))
    monkeypatch.setattr(sys, "platform", "darwin")


def run_score(repo_root, test_path, env):
    try:
        return mutation_scorer.score("comp-qux", repo_root, [str(test_path)], env)
    finally:
        env.close()


def prepared(repo_root):
    run_environment = load_run_environment()
    env = run_environment.prepare("comp-qux", repo_root)
    assert field(env, "ok") is True
    return env


def read_cwds(log):
    assert log.is_file()
    return [line for line in log.read_text().splitlines() if line.strip()]


def test_standin_sandbox_exec_mutation_runs_get_write_profile(tmp_path, monkeypatch):
    code = "def a(x):\n    return x + 1\n"
    repo_root = make_repo(tmp_path, code)
    test_path = write_test(
        tmp_path,
        "test_qux_contained.py",
        "import os\n"
        "import qux\n"
        "\n"
        "\n"
        "def test_a():\n"
        "    assert qux.a(1) == 2\n"
        "    assert os.environ[\"HOTDOCS_CONTAINED\"] == \"1\"\n",
    )

    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    log = bin_dir / "sandbox-exec.log"
    script = (
        "#!/bin/sh\n"
        "printf 'cwd=%s\\t%s\\n' \"$(pwd -P)\" \"$*\" >> " + shlex.quote(str(log)) + "\n"
        "for last; do :; done\n"
        "if [ \"$last\" = /usr/bin/true ]; then\n"
        "    exit 0\n"
        "fi\n"
        "shift 2\n"
        "exec \"$@\"\n"
    )
    tool = bin_dir / "sandbox-exec"
    tool.write_text(script)
    tool.chmod(0o755)

    env = prepared(repo_root)
    monkeypatch.setenv("PATH", str(bin_dir) + os.pathsep + os.environ.get("PATH", ""))
    monkeypatch.delenv("HOTDOCS_CONTAINED", raising=False)
    monkeypatch.setattr(sys, "platform", "darwin")

    result = run_score(repo_root, test_path, env)

    assert field(result, "mutation_score") == 1.0
    assert field(result, "containment") == "contained by sandbox-exec"

    repo_real = Path(os.path.realpath(str(repo_root)))
    lines = log.read_text().splitlines()
    deny_lines = [line for line in lines if "(deny file-write*)" in line]
    assert len(deny_lines) >= 1
    for line in deny_lines:
        head, _, _rest = line.partition("\t")
        assert head.startswith("cwd=")
        cwd = head[len("cwd="):]
        assert cwd.endswith("/gen/qux")
        sandbox = cwd[: -len("/gen/qux")]
        assert sandbox
        assert "(subpath \"" + sandbox + "\"" in line
        sandbox_real = Path(os.path.realpath(sandbox))
        assert sandbox_real != repo_real
        assert repo_real not in sandbox_real.parents


def test_no_tool_runs_one_job_and_skips_no_unreached_signal_sites(tmp_path, monkeypatch):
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
    repo_root = make_repo(tmp_path, code)
    log = tmp_path / "cwd-no-tool.log"
    test_path = write_test(
        tmp_path,
        "test_qux_no_tool.py",
        "import os\n"
        "import qux\n"
        "\n"
        "\n"
        "def test_ab():\n"
        + cwd_logging_lines(log)
        + "    assert qux.a(1) == 2\n"
        "    assert qux.b(2) == 6\n",
    )

    env = prepared(repo_root)
    no_tool(monkeypatch, tmp_path, env)
    monkeypatch.delenv("HOTDOCS_CONTAINED", raising=False)
    monkeypatch.setenv("HOTDOCS_MUTATION_JOBS", "2")

    result = run_score(repo_root, test_path, env)

    assert field(result, "mutants") == 2
    assert field(result, "killed") == 2
    assert field(result, "signal_sites_skipped") == 0
    containment = field(result, "containment")
    assert isinstance(containment, str)
    assert containment.startswith("not contained:")

    cwds = read_cwds(log)
    assert len(cwds) >= 2
    assert len(set(cwds)) == 1


def test_no_tool_skips_site_in_function_calling_signalling_function(tmp_path, monkeypatch):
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
    cmp_line = next(i + 1 for i, line in enumerate(code.splitlines()) if "if p > 0:" in line)
    repo_root = make_repo(tmp_path, code)
    log = tmp_path / "cwd-tidy.log"
    test_path = write_test(
        tmp_path,
        "test_qux_tidy.py",
        "import os\n"
        "import qux\n"
        "\n"
        "\n"
        "def test_a():\n"
        + cwd_logging_lines(log)
        + "    assert qux.a(1) == 2\n",
    )

    env = prepared(repo_root)
    no_tool(monkeypatch, tmp_path, env)
    monkeypatch.delenv("HOTDOCS_CONTAINED", raising=False)

    result = run_score(repo_root, test_path, env)

    assert field(result, "signal_sites_skipped") == 1
    assert field(result, "mutants") == 1
    prefix = "qux.py:" + str(cmp_line) + ":"
    for survivor in field(result, "survivors"):
        assert not survivor.startswith(prefix)
        assert "p > 0" not in survivor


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
    repo_root = make_repo(tmp_path, code)
    log = tmp_path / "cwd-caller.log"
    test_path = write_test(
        tmp_path,
        "test_qux_caller.py",
        "import os\n"
        "import qux\n"
        "\n"
        "\n"
        "def test_abc():\n"
        + cwd_logging_lines(log)
        + "    assert qux.a(1) == 2\n"
        "    assert qux.b(2) == 6\n"
        "    assert qux.c(5) == 3\n",
    )

    env = prepared(repo_root)
    no_tool(monkeypatch, tmp_path, env)
    monkeypatch.setenv("HOTDOCS_CONTAINED", "1")
    monkeypatch.setenv("HOTDOCS_MUTATION_JOBS", "2")

    result = run_score(repo_root, test_path, env)

    assert field(result, "mutants") == 3
    assert field(result, "killed") == 3
    assert field(result, "containment") == "contained by the caller"

    cwds = read_cwds(log)
    assert len(cwds) >= 3
    assert len(set(cwds)) == 1