# hotdocs-criterion: sha256:a3cdd25545b7d1ef8cdfd122fad1f82e383f67b31ebf7398c80ce1e8d34f6146
"""AC-CLI-007: a verb's --help / -h is answered with the verb's help (R-CLI-007)."""

import json
import os
from pathlib import Path

import hotdocs_cli


def _ordinary_fake_source(log_path):
    lines = [
        "import json",
        "import sys",
        "",
        "LOG = " + repr(str(log_path)),
        "",
        "",
        "def main(argv=None):",
        "    with open(LOG, 'a', encoding='utf-8') as handle:",
        "        handle.write(json.dumps(list(argv) if argv is not None else None) + chr(10))",
        "    return 7",
        "",
    ]
    return "\n".join(lines)


def _usage_fake_source(log_path):
    lines = [
        "import json",
        "import sys",
        "",
        "LOG = " + repr(str(log_path)),
        "",
        "",
        "def main(argv=None):",
        "    with open(LOG, 'a', encoding='utf-8') as handle:",
        "        handle.write(json.dumps(list(argv) if argv is not None else None) + chr(10))",
        "    print(" + repr("usage error: unknown argument") + ", file=sys.stderr)",
        "    print(" + repr("usage: fake [options]") + ", file=sys.stderr)",
        "    return 2",
        "",
    ]
    return "\n".join(lines)


def _llm_endpoint_source(config):
    lines = [
        "def load_config(config_path=None):",
        "    return dict(" + repr(config) + ")",
        "",
    ]
    return "\n".join(lines)


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _make_dirs(tmp_path, name):
    project = tmp_path / (name + "-project")
    tool_root = tmp_path / (name + "-tool-root")
    project.mkdir(parents=True)
    tool_root.mkdir(parents=True)
    return project, tool_root


def _read_calls(project):
    log = project / "calls.log"
    if not log.is_file():
        return []
    return [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines() if line.strip()]


def _run(argv, project, tool_root):
    lines = []

    def collect(*args, **kwargs):
        lines.append(" ".join(str(a) for a in args))

    code = hotdocs_cli.run(
        argv,
        cwd=str(project),
        tool_root=str(tool_root),
        output_fn=collect,
    )
    return code, lines


def test_lint_help_answered_with_verb_help(tmp_path, capsys):
    project, tool_root = _make_dirs(tmp_path, "lint")
    root = os.path.abspath(str(project))
    _write(project / "gen" / "spec-linter" / "spec_linter.py",
           _usage_fake_source(project / "calls.log"))

    capsys.readouterr()
    code, lines = _run(["lint", "--help"], project, tool_root)
    captured = capsys.readouterr()

    assert code == 0
    assert lines == ["hotdocs lint: validate the spec corpus", "usage: fake [options]"]
    assert captured.err == ""
    calls = _read_calls(project)
    assert calls == [["--help", "--repo-root=" + root]]

    # Given the same project: -h after another argument.
    code, lines = _run(["lint", "--strict", "-h"], project, tool_root)
    captured = capsys.readouterr()

    assert code == 0
    assert lines == ["hotdocs lint: validate the spec corpus", "usage: fake [options]"]
    assert captured.err == ""
    calls = _read_calls(project)
    assert len(calls) == 2
    assert calls[1] == ["--strict", "-h", "--repo-root=" + root]


def test_generate_and_verify_help(tmp_path, capsys):
    project, tool_root = _make_dirs(tmp_path, "gv")
    root = os.path.abspath(str(project))
    log = project / "calls.log"
    _write(project / "gen" / "component-gate-runner" / "component_gate_runner.py",
           _usage_fake_source(log))
    _write(project / "gen" / "provenance-tracker" / "provenance_tracker.py",
           _usage_fake_source(log))
    _write(project / "gen" / "llm-endpoint" / "llm_endpoint.py",
           _llm_endpoint_source({
               "provider": "claude-cli",
               "model": "sonnet",
               "base_url": None,
               "api_key_env": None,
               "timeout_seconds": None,
               "auth": None,
           }))

    capsys.readouterr()
    gen_code, gen_lines = _run(["generate", "comp-x", "--help"], project, tool_root)
    gen_err = capsys.readouterr().err
    ver_code, ver_lines = _run(["verify", "--help"], project, tool_root)
    ver_err = capsys.readouterr().err

    assert gen_code == 0
    assert ver_code == 0
    assert gen_lines, "generate --help produced no line"
    assert ver_lines, "verify --help produced no line"
    assert gen_lines[0] == "hotdocs generate: generate and verify a component"
    assert ver_lines[0] == "hotdocs verify: is everything ready"
    calls = _read_calls(project)
    assert calls == [
        ["generate", "comp-x", "--help", "--repo-root=" + root],
        ["verify", "--help", "--repo-root=" + root],
    ]
    assert gen_err == ""
    assert ver_err == ""


def test_ordinary_component_code_passed_through(tmp_path, capsys):
    project, tool_root = _make_dirs(tmp_path, "plain")
    _write(project / "gen" / "spec-linter" / "spec_linter.py",
           _ordinary_fake_source(project / "calls.log"))

    capsys.readouterr()
    code, lines = _run(["lint", "--help"], project, tool_root)

    assert code == 7
    assert lines == []