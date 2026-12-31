# hotdocs-criterion: sha256:3a4481fadd8bae006521d0ad4752f9e59601d6ce1524247429e51c3f29d2ae0a
import json
import os
import shutil
import sys

import pytest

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

FAKES = [
    ("gen/provenance-tracker", "provenance_tracker"),
    ("gen/component-gate-runner", "component_gate_runner"),
    ("gen/spec-linter", "spec_linter"),
]


def _write_fake_component(project, rel_dir, module, log_path):
    d = os.path.join(project, rel_dir)
    os.makedirs(d, exist_ok=True)
    src = (
        "import json\n"
        "\n"
        "def main(argv=None):\n"
        "    with open(" + repr(log_path) + ", 'a') as f:\n"
        "        f.write(json.dumps(argv) + '\\n')\n"
        "    return 7\n"
    )
    with open(os.path.join(d, module + ".py"), "w") as f:
        f.write(src)


def _write_llm_endpoint(project, value):
    d = os.path.join(project, "gen", "llm-endpoint")
    os.makedirs(d, exist_ok=True)
    src = (
        "def load_config(config_path=None):\n"
        "    return " + repr(value) + "\n"
    )
    with open(os.path.join(d, "llm_endpoint.py"), "w") as f:
        f.write(src)
    shutil.rmtree(os.path.join(d, "__pycache__"), ignore_errors=True)


@pytest.fixture
def env(tmp_path, monkeypatch):
    monkeypatch.setattr(sys, "dont_write_bytecode", True)
    project = os.path.abspath(str(tmp_path / "project"))
    os.makedirs(project)
    tool_root = str(tmp_path / "toolroot")
    os.makedirs(tool_root)
    log_path = os.path.join(project, "calls.log")
    for rel_dir, module in FAKES:
        _write_fake_component(project, rel_dir, module, log_path)
    return {"project": project, "tool_root": tool_root, "log": log_path}


def _calls(log_path):
    if not os.path.exists(log_path):
        return []
    with open(log_path) as f:
        return [json.loads(line) for line in f.read().splitlines() if line.strip()]


def _clear(log_path):
    if os.path.exists(log_path):
        os.remove(log_path)


def _run(env, argv):
    return hotdocs_cli.run(
        argv, tool_root=env["tool_root"], cwd=env["project"], env=dict(os.environ)
    )


def test_bare_model_is_filled_from_config(env, capsys):
    project = env["project"]
    _write_llm_endpoint(project, C)
    capsys.readouterr()

    _run(env, ["verify", "--model", "--format=json"])
    err1 = capsys.readouterr().err
    _run(env, ["generate", "comp-x", "--model"])
    capsys.readouterr()

    calls = _calls(env["log"])
    assert calls == [
        ["verify", "--format=json", "--repo-root=" + project, "--model=claude-cli:sonnet"],
        ["generate", "comp-x", "--repo-root=" + project, "--model=claude-cli:sonnet"],
    ]
    assert (
        "hotdocs: using model claude-cli:sonnet from hotdocs.toml (pass --no-model to skip)"
        in err1.splitlines()
    )


@pytest.mark.parametrize("config", [None, C_NO_MODEL])
def test_bare_model_without_configured_model_is_usage_error(env, capsys, config):
    _write_llm_endpoint(env["project"], config)
    _clear(env["log"])
    capsys.readouterr()

    code = _run(env, ["verify", "--model", "--format=json"])
    err = capsys.readouterr().err

    assert code == 2
    lines = err.splitlines()
    assert lines, "expected stderr output"
    assert lines[0] == "usage error: --model has no value, and hotdocs.toml sets no model"
    assert _calls(env["log"]) == []


@pytest.mark.parametrize(
    "argv, expected",
    [
        (["verify", "--model=--repo-root=/x"],
         "usage error: --model needs a model id, not '--repo-root=/x'"),
        (["verify", "--model="],
         "usage error: --model needs a model id, not ''"),
        (["verify", "--model", "-x"],
         "usage error: --model needs a model id, not '-x'"),
    ],
)
def test_bad_model_value_is_usage_error(env, capsys, argv, expected):
    _write_llm_endpoint(env["project"], C)
    _clear(env["log"])
    capsys.readouterr()

    code = _run(env, argv)
    err = capsys.readouterr().err

    assert code == 2
    lines = err.splitlines()
    assert lines, "expected stderr output"
    assert lines[0] == expected
    assert _calls(env["log"]) == []


def test_no_model_row_forwards_bare_model_unchanged(env, capsys):
    project = env["project"]
    _write_llm_endpoint(project, C)
    _clear(env["log"])
    capsys.readouterr()

    _run(env, ["lint", "--model"])
    capsys.readouterr()

    assert _calls(env["log"]) == [["--model", "--repo-root=" + project]]