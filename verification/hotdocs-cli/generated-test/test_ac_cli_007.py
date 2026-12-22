# hotdocs-criterion: sha256:4161ef3bc0b9c7e8dbc398ba33ef4d02662f440f44e06ed853a0340fa93aa961
"""AC-CLI-007: a verb's --help / -h is answered with that verb's help (R-CLI-007)."""

import json
import os
from pathlib import Path

import hotdocs_cli


def _fake_component_source(log_path, usage):
    src = ""
    src += "import json\n"
    src += "import sys\n"
    src += "\n"
    src += "LOG = " + repr(str(log_path)) + "\n"
    src += "\n"
    src += "\n"
    src += "def main(argv=None):\n"
    src += "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
    src += "        fh.write(json.dumps(list(argv) if argv is not None else None) + " + repr("\n") + ")\n"
    if usage:
        src += "    print(" + repr("usage error: unknown argument") + ", file=sys.stderr)\n"
        src += "    print(" + repr("usage: fake [options]") + ", file=sys.stderr)\n"
        src += "    return 2\n"
    else:
        src += "    return 7\n"
    return src


def _write_fake(root, rel_dir, module, log_path, usage):
    d = Path(root) / rel_dir
    d.mkdir(parents=True, exist_ok=True)
    (d / (module + ".py")).write_text(_fake_component_source(log_path, usage), encoding="utf-8")


def _write_fake_llm_endpoint(project, config):
    d = Path(project) / "gen" / "llm-endpoint"
    d.mkdir(parents=True, exist_ok=True)
    src = ""
    src += "def load_config(config_path=None):\n"
    src += "    return " + repr(config) + "\n"
    (d / "llm_endpoint.py").write_text(src, encoding="utf-8")


def _setup(tmp_path):
    project = tmp_path / "project"
    project.mkdir()
    tool_root = tmp_path / "toolroot"
    tool_root.mkdir()
    return project, tool_root


def _read_calls(project):
    log = Path(project) / "calls.log"
    if not log.exists():
        return []
    return [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines() if line.strip()]


def _run(argv, project, tool_root):
    lines = []

    def collect(*args, **kwargs):
        lines.append(args[0] if args else "")

    code = hotdocs_cli.run(
        argv,
        cwd=str(project),
        tool_root=str(tool_root),
        output_fn=collect,
    )
    return code, lines


def test_lint_help_with_fake_usage_component(tmp_path, capsys):
    project, tool_root = _setup(tmp_path)
    log = project / "calls.log"
    _write_fake(project, "gen/spec-linter", "spec_linter", log, usage=True)
    repo_root = os.path.abspath(str(project))

    capsys.readouterr()
    code, lines = _run(["lint", "--help"], project, tool_root)
    captured = capsys.readouterr()
    assert code == 0
    assert lines == ["hotdocs lint: validate the spec corpus", "usage: fake [options]"]
    assert captured.err == ""
    calls = _read_calls(project)
    assert calls == [["--help", "--repo-root=" + repo_root]]

    log.unlink()
    code, lines = _run(["lint", "--strict", "-h"], project, tool_root)
    captured = capsys.readouterr()
    assert code == 0
    assert lines == ["hotdocs lint: validate the spec corpus", "usage: fake [options]"]
    calls = _read_calls(project)
    assert calls == [["--strict", "-h", "--repo-root=" + repo_root]]


def test_generate_and_verify_help(tmp_path, capsys):
    project, tool_root = _setup(tmp_path)
    log = project / "calls.log"
    _write_fake(project, "gen/component-gate-runner", "component_gate_runner", log, usage=True)
    _write_fake(project, "gen/provenance-tracker", "provenance_tracker", log, usage=True)
    _write_fake_llm_endpoint(
        project,
        {
            "provider": "claude-cli",
            "model": "sonnet",
            "base_url": None,
            "api_key_env": None,
            "timeout_seconds": None,
            "auth": None,
        },
    )
    repo_root = os.path.abspath(str(project))

    capsys.readouterr()
    code_gen, lines_gen = _run(["generate", "comp-x", "--help"], project, tool_root)
    err_gen = capsys.readouterr().err
    code_ver, lines_ver = _run(["verify", "--help"], project, tool_root)
    err_ver = capsys.readouterr().err

    assert code_gen == 0
    assert code_ver == 0
    assert lines_gen and lines_gen[0] == "hotdocs generate: generate and verify a component"
    assert lines_ver and lines_ver[0] == "hotdocs verify: is everything ready"
    calls = _read_calls(project)
    assert calls == [
        ["generate", "comp-x", "--help", "--repo-root=" + repo_root],
        ["verify", "--help", "--repo-root=" + repo_root],
    ]
    assert err_gen == ""
    assert err_ver == ""


def test_lint_help_with_ordinary_fake_passes_through(tmp_path, capsys):
    project, tool_root = _setup(tmp_path)
    log = project / "calls.log"
    _write_fake(project, "gen/spec-linter", "spec_linter", log, usage=False)

    code, lines = _run(["lint", "--help"], project, tool_root)
    assert code == 7
    assert lines == []