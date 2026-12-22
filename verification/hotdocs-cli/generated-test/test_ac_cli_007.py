# hotdocs-criterion: sha256:a3cdd25545b7d1ef8cdfd122fad1f82e383f67b31ebf7398c80ce1e8d34f6146
import json
import os
from pathlib import Path

import hotdocs_cli


def _fake_component_source(log_path, usage):
    src = (
        "import json\n"
        "import sys\n"
        "\n"
        "\n"
        "def main(argv=None):\n"
        "    with open(" + repr(str(log_path)) + ", 'a', encoding='utf-8') as f:\n"
        "        f.write(json.dumps(argv) + " + repr("\n") + ")\n"
    )
    if usage:
        src += (
            "    sys.stderr.write(" + repr("usage error: unknown argument\n") + ")\n"
            "    sys.stderr.write(" + repr("usage: fake [options]\n") + ")\n"
            "    return 2\n"
        )
    else:
        src += "    return 7\n"
    return src


def _write_fake(project, rel_dir, module, usage):
    d = Path(project) / rel_dir
    d.mkdir(parents=True, exist_ok=True)
    log_path = Path(project) / "calls.log"
    (d / (module + ".py")).write_text(
        _fake_component_source(log_path, usage), encoding="utf-8"
    )


def _write_fake_llm_endpoint(project, config):
    d = Path(project) / "gen" / "llm-endpoint"
    d.mkdir(parents=True, exist_ok=True)
    src = (
        "def load_config(config_path=None):\n"
        "    return " + repr(config) + "\n"
    )
    (d / "llm_endpoint.py").write_text(src, encoding="utf-8")


def _read_calls(project):
    log_path = Path(project) / "calls.log"
    if not log_path.is_file():
        return []
    return [
        json.loads(line)
        for line in log_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def _make_dirs(tmp_path, name):
    project = tmp_path / name
    project.mkdir()
    tool_root = tmp_path / (name + "-tool-root")
    tool_root.mkdir()
    return project, tool_root


def _collector():
    lines = []

    def out(*args, **kwargs):
        lines.append(" ".join(str(a) for a in args))

    return lines, out


def test_lint_help_answers_with_verb_help(tmp_path, capsys):
    project, tool_root = _make_dirs(tmp_path, "p1")
    _write_fake(project, "gen/spec-linter", "spec_linter", usage=True)
    root = os.path.abspath(str(project))

    lines, out = _collector()
    capsys.readouterr()
    code = hotdocs_cli.run(
        ["lint", "--help"], cwd=str(project), tool_root=str(tool_root), output_fn=out
    )
    captured = capsys.readouterr()

    assert code == 0
    assert lines == ["hotdocs lint: validate the spec corpus", "usage: fake [options]"]
    assert captured.err == ""
    calls = _read_calls(project)
    assert calls == [["--help", "--repo-root=" + root]]


def test_lint_short_help_after_other_args(tmp_path, capsys):
    project, tool_root = _make_dirs(tmp_path, "p2")
    _write_fake(project, "gen/spec-linter", "spec_linter", usage=True)
    root = os.path.abspath(str(project))

    lines, out = _collector()
    capsys.readouterr()
    code = hotdocs_cli.run(
        ["lint", "--strict", "-h"],
        cwd=str(project),
        tool_root=str(tool_root),
        output_fn=out,
    )
    captured = capsys.readouterr()

    assert code == 0
    assert lines == ["hotdocs lint: validate the spec corpus", "usage: fake [options]"]
    assert captured.err == ""
    calls = _read_calls(project)
    assert calls == [["--strict", "-h", "--repo-root=" + root]]


def test_generate_and_verify_help_skip_model_handling(tmp_path, capsys):
    project, tool_root = _make_dirs(tmp_path, "p3")
    _write_fake(project, "gen/component-gate-runner", "component_gate_runner", usage=True)
    _write_fake(project, "gen/provenance-tracker", "provenance_tracker", usage=True)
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
    root = os.path.abspath(str(project))

    gen_lines, gen_out = _collector()
    capsys.readouterr()
    gen_code = hotdocs_cli.run(
        ["generate", "comp-x", "--help"],
        cwd=str(project),
        tool_root=str(tool_root),
        output_fn=gen_out,
    )
    gen_captured = capsys.readouterr()

    ver_lines, ver_out = _collector()
    ver_code = hotdocs_cli.run(
        ["verify", "--help"],
        cwd=str(project),
        tool_root=str(tool_root),
        output_fn=ver_out,
    )
    ver_captured = capsys.readouterr()

    assert gen_code == 0
    assert ver_code == 0
    assert len(gen_lines) >= 1
    assert len(ver_lines) >= 1
    assert gen_lines[0] == "hotdocs generate: generate and verify a component"
    assert ver_lines[0] == "hotdocs verify: is everything ready"
    calls = _read_calls(project)
    assert calls == [
        ["generate", "comp-x", "--help", "--repo-root=" + root],
        ["verify", "--help", "--repo-root=" + root],
    ]
    assert gen_captured.err == ""
    assert ver_captured.err == ""


def test_component_that_is_not_a_usage_answer_passes_through(tmp_path, capsys):
    project, tool_root = _make_dirs(tmp_path, "p4")
    _write_fake(project, "gen/spec-linter", "spec_linter", usage=False)

    lines, out = _collector()
    capsys.readouterr()
    code = hotdocs_cli.run(
        ["lint", "--help"], cwd=str(project), tool_root=str(tool_root), output_fn=out
    )

    assert code == 7
    assert lines == []