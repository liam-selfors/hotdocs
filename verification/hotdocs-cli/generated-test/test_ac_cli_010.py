# hotdocs-criterion: sha256:efc81279d665ad755488fcb97a46e3838ad26f0e33d7e4971d607c6794438770
import json
import os
from pathlib import Path

import pytest

import hotdocs_cli


NO_MODEL_LINE = (
    "hotdocs: no model: pass --model=<provider>:<model>, "
    "or set model in the [llm] table of hotdocs.toml"
)

ROWS = [
    ("gen/provenance-tracker", "provenance_tracker"),
    ("gen/spec-completeness-assistant", "spec_completeness_assistant"),
    ("gen/component-gate-runner", "component_gate_runner"),
]


def _write_fake_component(project, rel_dir, module):
    d = project / rel_dir
    d.mkdir(parents=True, exist_ok=True)
    log_path = str(project / "calls.log")
    source = (
        "import json\n"
        "\n"
        "def main(argv=None):\n"
        "    with open(" + repr(log_path) + ", 'a', encoding='utf-8') as fh:\n"
        "        fh.write(json.dumps(argv) + '\\n')\n"
        "    return 7\n"
    )
    (d / (module + ".py")).write_text(source, encoding="utf-8")


def _write_fake_llm_endpoint(project):
    d = project / "gen" / "llm-endpoint"
    d.mkdir(parents=True, exist_ok=True)
    config = {
        "provider": "claude-cli",
        "model": None,
        "base_url": None,
        "api_key_env": None,
        "timeout_seconds": None,
        "auth": None,
    }
    source = (
        "def load_config(config_path=None):\n"
        "    return dict(" + repr(config) + ")\n"
    )
    (d / "llm_endpoint.py").write_text(source, encoding="utf-8")


@pytest.fixture
def project(tmp_path):
    proj = tmp_path / "project"
    proj.mkdir()
    for rel_dir, module in ROWS:
        _write_fake_component(proj, rel_dir, module)
    _write_fake_llm_endpoint(proj)
    tool_root = tmp_path / "toolroot"
    tool_root.mkdir()
    return proj, tool_root


def _calls(project):
    log = project / "calls.log"
    if not log.is_file():
        return []
    return [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines() if line.strip()]


def _run(argv, project, tool_root):
    out = []
    return hotdocs_cli.run(
        argv,
        tool_root=str(tool_root),
        output_fn=lambda *a, **k: out.append(a),
        cwd=str(project),
    )


def test_optional_rows_forward_only_repo_root_and_stay_quiet(project, capsys):
    proj, tool_root = project
    root_token = "--repo-root=" + os.path.abspath(str(proj))
    capsys.readouterr()

    code = _run(["verify"], proj, tool_root)
    assert code == 7
    calls = _calls(proj)
    assert len(calls) == 1
    assert calls[-1] == ["verify", root_token]
    err = capsys.readouterr().err
    assert err == ""

    code = _run(["assist", "--changed=R-X-1"], proj, tool_root)
    assert code == 7
    calls = _calls(proj)
    assert len(calls) == 2
    assert calls[-1] == ["--changed=R-X-1", root_token]
    err = capsys.readouterr().err
    assert err == ""


def test_required_row_without_model_prints_no_model_line(project, capsys):
    proj, tool_root = project
    root_token = "--repo-root=" + os.path.abspath(str(proj))
    capsys.readouterr()

    code = _run(["generate", "comp-x"], proj, tool_root)
    assert code == 7
    calls = _calls(proj)
    assert len(calls) == 1
    assert calls[-1] == ["generate", "comp-x", root_token]
    err = capsys.readouterr().err
    assert err.splitlines() == [NO_MODEL_LINE]


def test_required_row_with_explicit_model_passes_it_unchanged(project, capsys):
    proj, tool_root = project
    root_token = "--repo-root=" + os.path.abspath(str(proj))
    capsys.readouterr()

    _run(["generate", "comp-x", "--model=claude-cli:opus"], proj, tool_root)
    calls = _calls(proj)
    assert len(calls) == 1
    assert calls[-1] == ["generate", "comp-x", "--model=claude-cli:opus", root_token]
    err = capsys.readouterr().err
    assert err == ""