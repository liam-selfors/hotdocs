# hotdocs-criterion: sha256:efc81279d665ad755488fcb97a46e3838ad26f0e33d7e4971d607c6794438770
import json
import os

import hotdocs_cli


NO_MODEL_LINE = (
    "hotdocs: no model: pass --model=<provider>:<model>, "
    "or set model in the [llm] table of hotdocs.toml"
)

FAKE_ROWS = [
    ("gen/provenance-tracker", "provenance_tracker"),
    ("gen/spec-completeness-assistant", "spec_completeness_assistant"),
    ("gen/component-gate-runner", "component_gate_runner"),
]


def write_fake_component(project, rel_dir, module):
    directory = project / rel_dir
    directory.mkdir(parents=True, exist_ok=True)
    log_path = str(project / "calls.log")
    source = (
        "import json\n"
        "\n"
        "LOG_PATH = " + repr(log_path) + "\n"
        "\n"
        "def main(argv=None):\n"
        "    with open(LOG_PATH, 'a', encoding='utf-8') as handle:\n"
        "        handle.write(json.dumps(argv) + '\\n')\n"
        "    return 7\n"
    )
    (directory / (module + ".py")).write_text(source, encoding="utf-8")


def write_fake_llm_endpoint(project):
    directory = project / "gen" / "llm-endpoint"
    directory.mkdir(parents=True, exist_ok=True)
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
    (directory / "llm_endpoint.py").write_text(source, encoding="utf-8")


def make_project(tmp_path):
    project = tmp_path / "project"
    project.mkdir()
    for rel_dir, module in FAKE_ROWS:
        write_fake_component(project, rel_dir, module)
    write_fake_llm_endpoint(project)
    tool_root = tmp_path / "tool-root"
    tool_root.mkdir()
    return project, tool_root


def read_calls(project):
    log = project / "calls.log"
    if not log.is_file():
        return []
    return [
        json.loads(line)
        for line in log.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def call_run(argv, project, tool_root):
    outputs = []

    def output_fn(*args, **kwargs):
        outputs.append(args)

    return hotdocs_cli.run(
        argv,
        tool_root=str(tool_root),
        input_fn=lambda *a, **k: "",
        output_fn=output_fn,
        env=dict(os.environ),
        cwd=str(project),
    )


def test_optional_rows_get_only_repo_root_and_no_stderr(tmp_path, capsys):
    project, tool_root = make_project(tmp_path)
    repo_root_token = "--repo-root=" + os.path.abspath(str(project))
    capsys.readouterr()

    code_verify = call_run(["verify"], project, tool_root)
    code_assist = call_run(["assist", "--changed=R-X-1"], project, tool_root)

    captured = capsys.readouterr()
    calls = read_calls(project)

    assert code_verify == 7
    assert code_assist == 7
    assert calls == [
        ["verify", repo_root_token],
        ["--changed=R-X-1", repo_root_token],
    ]
    assert captured.err == ""


def test_required_row_without_model_reports_no_model(tmp_path, capsys):
    project, tool_root = make_project(tmp_path)
    repo_root_token = "--repo-root=" + os.path.abspath(str(project))
    capsys.readouterr()

    code = call_run(["generate", "comp-x"], project, tool_root)

    captured = capsys.readouterr()
    calls = read_calls(project)

    assert code == 7
    assert calls == [["generate", "comp-x", repo_root_token]]
    assert captured.err == NO_MODEL_LINE + "\n"


def test_required_row_with_explicit_model_passes_it_unchanged(tmp_path, capsys):
    project, tool_root = make_project(tmp_path)
    repo_root_token = "--repo-root=" + os.path.abspath(str(project))
    capsys.readouterr()

    code = call_run(
        ["generate", "comp-x", "--model=claude-cli:opus"], project, tool_root
    )

    captured = capsys.readouterr()
    calls = read_calls(project)

    assert calls == [
        ["generate", "comp-x", "--model=claude-cli:opus", repo_root_token]
    ]
    assert code == 7
    assert captured.err == ""