# hotdocs-criterion: sha256:e84482216eef20ff50bfeb9c307f8bc68fc7c0707036fa6152862c84bd76ac4e
import json
import os
from pathlib import Path

import hotdocs_cli


def _fake_source(log_path, usage):
    src = (
        "import json\n"
        "import sys\n"
        "\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "\n"
        "def main(argv=None):\n"
        "    with open(LOG, 'a', encoding='utf-8') as f:\n"
        "        f.write(json.dumps(list(argv) if argv is not None else None) + '\\n')\n"
    )
    if usage:
        src += (
            "    print(" + repr("usage error: unknown argument") + ", file=sys.stderr)\n"
            "    print(" + repr("usage: fake [options]") + ", file=sys.stderr)\n"
            "    return 2\n"
        )
    else:
        src += "    return 7\n"
    return src


def _write_fake(project, rel_dir, module, usage):
    d = Path(project) / rel_dir
    d.mkdir(parents=True, exist_ok=True)
    (d / (module + ".py")).write_text(
        _fake_source(Path(project) / "calls.log", usage), encoding="utf-8"
    )


def _write_fake_llm_endpoint(project):
    d = Path(project) / "gen" / "llm-endpoint"
    d.mkdir(parents=True, exist_ok=True)
    config = {
        "provider": "claude-cli",
        "model": "sonnet",
        "base_url": None,
        "api_key_env": None,
        "timeout_seconds": None,
        "auth": None,
    }
    src = (
        "def load_config(config_path=None):\n"
        "    return " + repr(config) + "\n"
    )
    (d / "llm_endpoint.py").write_text(src, encoding="utf-8")


def _calls(project):
    log = Path(project) / "calls.log"
    if not log.is_file():
        return []
    return [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines() if line.strip()]


def _collector():
    lines = []

    def out(*args, **kwargs):
        lines.append(" ".join(str(a) for a in args))

    return lines, out


def _make_dirs(tmp_path, name):
    project = tmp_path / (name + "-project")
    tool_root = tmp_path / (name + "-tool-root")
    project.mkdir()
    tool_root.mkdir()
    return project, tool_root


def test_lint_help_and_short_help(tmp_path, capsys):
    project, tool_root = _make_dirs(tmp_path, "lint")
    _write_fake(project, "gen/spec-linter", "spec_linter", usage=True)
    root = os.path.abspath(str(project))

    capsys.readouterr()
    lines, out = _collector()
    code = hotdocs_cli.run(
        ["lint", "--help"], cwd=str(project), tool_root=str(tool_root), output_fn=out
    )
    captured = capsys.readouterr()
    assert code == 0
    assert lines == ["hotdocs lint: validate the spec corpus", "usage: fake [options]"]
    assert captured.err == ""
    assert _calls(project) == [["--help", "--repo-root=" + root]]

    lines2, out2 = _collector()
    code2 = hotdocs_cli.run(
        ["lint", "--strict", "-h"], cwd=str(project), tool_root=str(tool_root), output_fn=out2
    )
    capsys.readouterr()
    assert code2 == 0
    assert lines2 == ["hotdocs lint: validate the spec corpus", "usage: fake [options]"]
    assert _calls(project)[1:] == [["--strict", "-h", "--repo-root=" + root]]


def test_generate_and_verify_help(tmp_path, capsys):
    project, tool_root = _make_dirs(tmp_path, "gv")
    _write_fake(project, "gen/component-gate-runner", "component_gate_runner", usage=True)
    _write_fake(project, "gen/provenance-tracker", "provenance_tracker", usage=True)
    _write_fake_llm_endpoint(project)
    root = os.path.abspath(str(project))

    capsys.readouterr()
    lines_g, out_g = _collector()
    code_g = hotdocs_cli.run(
        ["generate", "comp-x", "--help"], cwd=str(project), tool_root=str(tool_root), output_fn=out_g
    )
    err_g = capsys.readouterr().err

    lines_v, out_v = _collector()
    code_v = hotdocs_cli.run(
        ["verify", "--help"], cwd=str(project), tool_root=str(tool_root), output_fn=out_v
    )
    err_v = capsys.readouterr().err

    assert code_g == 0
    assert code_v == 0
    assert lines_g and lines_g[0] == "hotdocs generate: generate and verify a component"
    assert lines_v and lines_v[0] == "hotdocs verify: is everything ready"
    assert _calls(project) == [
        ["generate", "comp-x", "--help", "--repo-root=" + root],
        ["verify", "--help", "--repo-root=" + root],
    ]
    assert err_g == ""
    assert err_v == ""


def test_component_answering_help_itself_is_passed_through(tmp_path, capsys):
    project, tool_root = _make_dirs(tmp_path, "plain")
    _write_fake(project, "gen/spec-linter", "spec_linter", usage=False)

    lines, out = _collector()
    code = hotdocs_cli.run(
        ["lint", "--help"], cwd=str(project), tool_root=str(tool_root), output_fn=out
    )
    capsys.readouterr()
    assert code == 7
    assert lines == []