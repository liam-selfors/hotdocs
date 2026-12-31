# hotdocs-criterion: sha256:cdc7b2ce3eddb9f2ecea655c0ebbc0a9a8a65fdb56ebe8a6774e79c04cfb5669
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

C_NO_MODEL = {
    "provider": "claude-cli",
    "model": None,
    "base_url": None,
    "api_key_env": None,
    "timeout_seconds": None,
    "auth": None,
}

COMPONENTS = [
    ("gen/provenance-tracker", "provenance_tracker"),
    ("gen/component-gate-runner", "component_gate_runner"),
    ("gen/spec-linter", "spec_linter"),
]


def _write_component(project, rel_dir, module):
    d = project / rel_dir
    d.mkdir(parents=True, exist_ok=True)
    log = str(project / "calls.log")
    src = (
        "import json\n"
        "\n"
        "def main(argv=None):\n"
        "    with open(" + repr(log) + ", 'a', encoding='utf-8') as f:\n"
        "        f.write(json.dumps(argv) + '\\n')\n"
        "    return 7\n"
    )
    (d / (module + ".py")).write_text(src, encoding="utf-8")


def _write_llm_endpoint(project, config):
    d = project / "gen" / "llm-endpoint"
    d.mkdir(parents=True, exist_ok=True)
    src = (
        "def load_config(config_path=None):\n"
        "    return " + repr(config) + "\n"
    )
    (d / "llm_endpoint.py").write_text(src, encoding="utf-8")


def _make_project(tmp_path, name, config):
    project = tmp_path / name
    project.mkdir()
    for rel_dir, module in COMPONENTS:
        _write_component(project, rel_dir, module)
    _write_llm_endpoint(project, config)
    tool_root = tmp_path / (name + "-tool-root")
    tool_root.mkdir()
    return project, tool_root


def _calls(project):
    log = project / "calls.log"
    if not log.exists():
        return []
    return [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines() if line.strip()]


def _run(project, tool_root, argv):
    out = []
    return hotdocs_cli.run(
        list(argv),
        tool_root=str(tool_root),
        output_fn=lambda *a, **k: out.append(a),
        cwd=str(project),
    )


def test_bare_model_takes_model_from_config(tmp_path, capsys):
    project, tool_root = _make_project(tmp_path, "p1", C)
    root = os.path.abspath(str(project))
    capsys.readouterr()

    rc1 = _run(project, tool_root, ["verify", "--model", "--format=json"])
    err1 = capsys.readouterr().err
    rc2 = _run(project, tool_root, ["generate", "comp-x", "--model"])
    capsys.readouterr()

    assert rc1 == 7
    assert rc2 == 7
    assert _calls(project) == [
        ["verify", "--format=json", "--repo-root=" + root, "--model=claude-cli:sonnet"],
        ["generate", "comp-x", "--repo-root=" + root, "--model=claude-cli:sonnet"],
    ]
    expected = "hotdocs: using model claude-cli:sonnet from hotdocs.toml (pass --no-model to skip)"
    assert expected in err1.splitlines()


def test_bare_model_without_configured_model_is_usage_error(tmp_path, capsys):
    for i, config in enumerate([None, C_NO_MODEL]):
        project, tool_root = _make_project(tmp_path, "p2-" + str(i), config)
        capsys.readouterr()
        rc = _run(project, tool_root, ["verify", "--model", "--format=json"])
        err = capsys.readouterr().err
        assert rc == 2
        lines = err.splitlines()
        assert lines, "expected stderr output"
        assert lines[0] == "usage error: --model has no value, and hotdocs.toml sets no model"
        assert _calls(project) == []


def test_model_value_starting_with_dash_or_blank_is_usage_error(tmp_path, capsys):
    cases = [
        (["verify", "--model=--repo-root=/x"], "usage error: --model needs a model id, not '--repo-root=/x'"),
        (["verify", "--model="], "usage error: --model needs a model id, not ''"),
        (["verify", "--model", "-x"], "usage error: --model needs a model id, not '-x'"),
    ]
    for i, (argv, expected) in enumerate(cases):
        project, tool_root = _make_project(tmp_path, "p3-" + str(i), C)
        capsys.readouterr()
        rc = _run(project, tool_root, argv)
        err = capsys.readouterr().err
        assert rc == 2
        lines = err.splitlines()
        assert lines, "expected stderr output"
        assert lines[0] == expected
        assert _calls(project) == []


def test_no_model_row_forwards_model_unchanged(tmp_path, capsys):
    project, tool_root = _make_project(tmp_path, "p4", C)
    root = os.path.abspath(str(project))
    capsys.readouterr()
    rc = _run(project, tool_root, ["lint", "--model"])
    capsys.readouterr()
    assert rc == 7
    assert _calls(project) == [["--model", "--repo-root=" + root]]