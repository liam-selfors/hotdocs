# hotdocs-criterion: sha256:3a4481fadd8bae006521d0ad4752f9e59601d6ce1524247429e51c3f29d2ae0a
import json
import os

import hotdocs_cli


C = {
    "provider": "claude-cli",
    "model": "sonnet",
    "base_url": None,
    "api_key_env": None,
    "timeout_seconds": None,
    "auth": None,
}

C_NO_MODEL = dict(C)
C_NO_MODEL["model"] = None

COMPONENTS = [
    ("gen/provenance-tracker", "provenance_tracker"),
    ("gen/component-gate-runner", "component_gate_runner"),
    ("gen/spec-linter", "spec_linter"),
]


def write_fake_component(project, rel_dir, module):
    d = project / rel_dir
    d.mkdir(parents=True, exist_ok=True)
    log_path = str(project / "calls.log")
    source = (
        "import json\n"
        "LOG = " + repr(log_path) + "\n"
        "\n"
        "def main(argv=None):\n"
        "    with open(LOG, 'a', encoding='utf-8') as handle:\n"
        "        handle.write(json.dumps(list(argv) if argv is not None else None) + '\\n')\n"
        "    return 7\n"
    )
    (d / (module + ".py")).write_text(source, encoding="utf-8")


def write_fake_llm_endpoint(project, config):
    d = project / "gen" / "llm-endpoint"
    d.mkdir(parents=True, exist_ok=True)
    source = (
        "def load_config(config_path=None):\n"
        "    return " + repr(config) + "\n"
    )
    (d / "llm_endpoint.py").write_text(source, encoding="utf-8")


def make_project(tmp_path, name, config):
    project = tmp_path / name
    project.mkdir(parents=True)
    for rel_dir, module in COMPONENTS:
        write_fake_component(project, rel_dir, module)
    write_fake_llm_endpoint(project, config)
    return project


def make_tool_root(tmp_path):
    root = tmp_path / "tool-root"
    root.mkdir(parents=True, exist_ok=True)
    return root


def read_calls(project):
    log = project / "calls.log"
    if not log.is_file():
        return []
    return [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines() if line.strip()]


def call(project, tool_root, argv):
    outputs = []
    return hotdocs_cli.run(
        list(argv),
        tool_root=str(tool_root),
        input_fn=lambda *a, **k: "",
        output_fn=lambda *a, **k: outputs.append(a),
        env=dict(os.environ),
        cwd=str(project),
    )


def test_bare_model_takes_configured_model(tmp_path, capsys):
    tool_root = make_tool_root(tmp_path)
    project = make_project(tmp_path, "proj-c", C)
    root = os.path.abspath(str(project))
    capsys.readouterr()

    call(project, tool_root, ["verify", "--model", "--format=json"])
    err_first = capsys.readouterr().err
    call(project, tool_root, ["generate", "comp-x", "--model"])
    capsys.readouterr()

    calls = read_calls(project)
    assert calls == [
        ["verify", "--format=json", "--repo-root=" + root, "--model=claude-cli:sonnet"],
        ["generate", "comp-x", "--repo-root=" + root, "--model=claude-cli:sonnet"],
    ]
    assert (
        "hotdocs: using model claude-cli:sonnet from hotdocs.toml (pass --no-model to skip)"
        in err_first
    )


def test_bare_model_without_configured_model_is_usage_error(tmp_path, capsys):
    tool_root = make_tool_root(tmp_path)
    for name, config in (("proj-none", None), ("proj-nomodel", C_NO_MODEL)):
        project = make_project(tmp_path, name, config)
        capsys.readouterr()
        code = call(project, tool_root, ["verify", "--model", "--format=json"])
        err = capsys.readouterr().err
        assert code == 2, name
        lines = err.splitlines()
        assert lines, name
        assert lines[0] == "usage error: --model has no value, and hotdocs.toml sets no model", name
        assert read_calls(project) == [], name


def test_model_value_rejected(tmp_path, capsys):
    tool_root = make_tool_root(tmp_path)
    cases = [
        (["verify", "--model=--repo-root=/x"], "usage error: --model needs a model id, not '--repo-root=/x'"),
        (["verify", "--model="], "usage error: --model needs a model id, not ''"),
        (["verify", "--model", "-x"], "usage error: --model needs a model id, not '-x'"),
    ]
    for index, (argv, expected) in enumerate(cases):
        project = make_project(tmp_path, "proj-reject-" + str(index), C)
        capsys.readouterr()
        code = call(project, tool_root, argv)
        err = capsys.readouterr().err
        assert code == 2, argv
        lines = err.splitlines()
        assert lines, argv
        assert lines[0] == expected, argv
        assert read_calls(project) == [], argv


def test_no_model_row_forwards_model_unchanged(tmp_path, capsys):
    tool_root = make_tool_root(tmp_path)
    project = make_project(tmp_path, "proj-lint", C)
    root = os.path.abspath(str(project))
    capsys.readouterr()
    call(project, tool_root, ["lint", "--model"])
    capsys.readouterr()
    assert read_calls(project) == [["--model", "--repo-root=" + root]]