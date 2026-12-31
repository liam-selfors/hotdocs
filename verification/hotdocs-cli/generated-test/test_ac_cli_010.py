# hotdocs-criterion: sha256:65ca21ca02d7c07608fd4fbece9279a0d090cbeea52be0ef06a9e5b454dc54d9
import json
import os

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


def _config(model):
    return {
        "provider": "claude-cli",
        "model": model,
        "base_url": None,
        "api_key_env": None,
        "timeout_seconds": None,
        "auth": None,
    }


def _make_project(tmp_path, model=None):
    project = tmp_path / "project"
    project.mkdir()
    tool_root = tmp_path / "tool"
    tool_root.mkdir()
    log = project / "calls.log"
    component_source = (
        "import json\n"
        "\n"
        "def main(argv=None):\n"
        "    with open(" + repr(str(log)) + ", 'a', encoding='utf-8') as fh:\n"
        "        fh.write(json.dumps(list(argv)) + '\\n')\n"
        "    return 7\n"
    )
    for rel_dir, module in ROWS:
        d = project / rel_dir
        d.mkdir(parents=True, exist_ok=True)
        (d / (module + ".py")).write_text(component_source, encoding="utf-8")
    endpoint_dir = project / "gen" / "llm-endpoint"
    endpoint_dir.mkdir(parents=True, exist_ok=True)
    endpoint_source = (
        "def load_config(config_path=None):\n"
        "    return " + repr(_config(model)) + "\n"
    )
    (endpoint_dir / "llm_endpoint.py").write_text(endpoint_source, encoding="utf-8")
    return project, tool_root, log


def _calls(log):
    if not log.exists():
        return []
    return [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines() if line.strip()]


def _run(argv, project, tool_root):
    return hotdocs_cli.run(
        argv,
        tool_root=str(tool_root),
        cwd=str(project),
        env={},
        output_fn=lambda *a, **k: None,
    )


def _repo_root_token(project):
    return "--repo-root=" + os.path.abspath(str(project))


def test_optional_rows_without_model_forward_only_repo_root(tmp_path, capsys):
    project, tool_root, log = _make_project(tmp_path)
    capsys.readouterr()
    rr = _repo_root_token(project)

    code_verify = _run(["verify"], project, tool_root)
    code_assist = _run(["assist", "--changed=R-X-1"], project, tool_root)

    err = capsys.readouterr().err
    calls = _calls(log)
    assert calls == [["verify", rr], ["--changed=R-X-1", rr]]
    assert code_verify == 7
    assert code_assist == 7
    assert err == ""


def test_generate_without_model_prints_no_model_line(tmp_path, capsys):
    project, tool_root, log = _make_project(tmp_path)
    capsys.readouterr()
    rr = _repo_root_token(project)

    code = _run(["generate", "comp-x"], project, tool_root)

    err = capsys.readouterr().err
    assert _calls(log) == [["generate", "comp-x", rr]]
    assert code == 7
    assert err == NO_MODEL_LINE + "\n"


def test_generate_reverify_only_without_model_is_silent(tmp_path, capsys):
    project, tool_root, log = _make_project(tmp_path)
    capsys.readouterr()
    rr = _repo_root_token(project)

    code_a = _run(["generate", "--reverify-only", "--all-stale"], project, tool_root)
    code_b = _run(["generate", "comp-x", "--reverify-only"], project, tool_root)

    err = capsys.readouterr().err
    assert _calls(log) == [
        ["generate", "--reverify-only", "--all-stale", rr],
        ["generate", "comp-x", "--reverify-only", rr],
    ]
    assert code_a == 7
    assert code_b == 7
    assert err == ""


def test_generate_reverify_only_with_configured_model_injects_it(tmp_path, capsys):
    project, tool_root, log = _make_project(tmp_path, model="sonnet")
    capsys.readouterr()
    rr = _repo_root_token(project)

    _run(["generate", "--reverify-only", "--all-stale"], project, tool_root)

    err = capsys.readouterr().err
    assert _calls(log) == [
        ["generate", "--reverify-only", "--all-stale", rr, "--model=claude-cli:sonnet"],
    ]
    assert err == ""


def test_generate_explicit_model_passes_unchanged(tmp_path, capsys):
    project, tool_root, log = _make_project(tmp_path)
    capsys.readouterr()
    rr = _repo_root_token(project)

    _run(["generate", "comp-x", "--model=claude-cli:opus"], project, tool_root)

    err = capsys.readouterr().err
    assert _calls(log) == [["generate", "comp-x", "--model=claude-cli:opus", rr]]
    assert err == ""