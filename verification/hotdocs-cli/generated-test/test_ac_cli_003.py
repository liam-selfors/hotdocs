# hotdocs-criterion: sha256:5bb0e7e1aa4b77269242185cdff849c444ef579eb61e296ba0c90b62acd4a026
import json
import os
import shutil
import sys
from pathlib import Path

import pytest

import hotdocs_cli


CONFIG = {
    "provider": "claude-cli",
    "model": "sonnet",
    "base_url": None,
    "api_key_env": None,
    "timeout_seconds": None,
    "auth": None,
}

USING_LINE = "hotdocs: using model claude-cli:sonnet from hotdocs.toml (pass --no-model to skip)"

FAKE_COMPONENTS = [
    ("gen/component-gate-runner", "component_gate_runner"),
    ("gen/test-author", "test_author"),
    ("gen/spec-linter", "spec_linter"),
    ("gen/spec-scaffolder", "spec_scaffolder"),
    ("gen/spec-completeness-assistant", "spec_completeness_assistant"),
    ("gen/provenance-tracker", "provenance_tracker"),
]


def write_fake_component(project, rel_dir, module):
    directory = project / rel_dir
    directory.mkdir(parents=True, exist_ok=True)
    log_path = str(project / "calls.log")
    source = (
        "import json\n"
        "\n"
        "\n"
        "def main(argv=None):\n"
        "    with open(" + repr(log_path) + ", 'a', encoding='utf-8') as handle:\n"
        "        handle.write(json.dumps(list(argv) if argv is not None else None) + '\\n')\n"
        "    return 7\n"
    )
    (directory / (module + ".py")).write_text(source, encoding="utf-8")
    shutil.rmtree(directory / "__pycache__", ignore_errors=True)


def write_fake_llm_endpoint(project, mode):
    directory = project / "gen" / "llm-endpoint"
    directory.mkdir(parents=True, exist_ok=True)
    if mode == "dict":
        body = "    return " + repr(CONFIG) + "\n"
    elif mode == "none":
        body = "    return None\n"
    elif mode == "error":
        body = "    raise ValueError(" + repr("bad") + ")\n"
    else:
        raise AssertionError("unknown mode " + repr(mode))
    source = (
        "# fake llm-endpoint, mode " + repr(mode) + "\n"
        "\n"
        "\n"
        "def load_config(config_path=None):\n"
        + body
    )
    (directory / "llm_endpoint.py").write_text(source, encoding="utf-8")
    shutil.rmtree(directory / "__pycache__", ignore_errors=True)


@pytest.fixture
def env_setup(tmp_path, monkeypatch):
    monkeypatch.setattr(sys, "dont_write_bytecode", True)
    project = tmp_path / "project"
    project.mkdir()
    tool_root = tmp_path / "tool"
    tool_root.mkdir()
    for rel_dir, module in FAKE_COMPONENTS:
        write_fake_component(project, rel_dir, module)
    write_fake_llm_endpoint(project, "dict")
    return project, tool_root


def call(project, tool_root, argv, capsys):
    log = project / "calls.log"
    if log.exists():
        log.unlink()
    capsys.readouterr()
    rc = hotdocs_cli.run(
        list(argv),
        tool_root=tool_root,
        input_fn=lambda *args, **kwargs: "",
        output_fn=lambda *args, **kwargs: None,
        env=dict(os.environ),
        cwd=str(project),
    )
    err = capsys.readouterr().err
    assert log.is_file(), "the fake component was not called for " + repr(argv)
    lines = [line for line in log.read_text(encoding="utf-8").splitlines() if line.strip()]
    assert len(lines) == 1, lines
    return rc, json.loads(lines[0]), err


def repo_root_token(project):
    return "--repo-root=" + os.path.abspath(str(project))


def has_model_token(tokens):
    return any(t == "--model" or t.startswith("--model=") for t in tokens)


def test_config_model_injected_for_required_rows(env_setup, capsys):
    project, tool_root = env_setup
    root = repo_root_token(project)

    rc, tokens, _ = call(project, tool_root, ["generate", "comp-x"], capsys)
    assert rc == 7
    assert tokens == ["generate", "comp-x", root, "--model=claude-cli:sonnet"]

    rc, tokens, _ = call(project, tool_root, ["author-test", "comp-x", "AC-X-1"], capsys)
    assert rc == 7
    assert tokens == ["comp-x", "AC-X-1", root, "--model=claude-cli:sonnet"]


def test_explicit_model_is_not_doubled(env_setup, capsys):
    project, tool_root = env_setup
    root = repo_root_token(project)

    rc, tokens, _ = call(project, tool_root, ["generate", "comp-x", "--model", "m"], capsys)
    assert rc == 7
    assert tokens == ["generate", "comp-x", "--model", "m", root]

    rc, tokens, _ = call(project, tool_root, ["generate", "comp-x", "--model=m"], capsys)
    assert rc == 7
    assert tokens == ["generate", "comp-x", "--model=m", root]


def test_no_model_from_config_none_then_value_error(env_setup, capsys):
    project, tool_root = env_setup
    root = repo_root_token(project)

    write_fake_llm_endpoint(project, "none")
    rc, tokens, _ = call(project, tool_root, ["generate", "comp-x"], capsys)
    assert rc == 7
    assert tokens == ["generate", "comp-x", root]

    write_fake_llm_endpoint(project, "error")
    rc, tokens, err = call(project, tool_root, ["generate", "comp-x"], capsys)
    assert rc == 7
    assert tokens == ["generate", "comp-x", root]
    assert "bad" in err.splitlines(), err


def test_model_no_rows_never_gain_model(env_setup, capsys):
    project, tool_root = env_setup
    root = repo_root_token(project)

    rc, tokens, err = call(project, tool_root, ["lint"], capsys)
    assert rc == 7
    assert not has_model_token(tokens), tokens
    assert tokens == [root]
    assert "using model" not in err

    rc, tokens, err = call(project, tool_root, ["decision", "new", "x"], capsys)
    assert rc == 7
    assert not has_model_token(tokens), tokens
    assert tokens == ["decision", "new", "x", root]
    assert "using model" not in err


def test_optional_rows_inject_and_announce(env_setup, capsys):
    project, tool_root = env_setup
    root = repo_root_token(project)

    rc, tokens, err = call(project, tool_root, ["assist", "--changed=R-X-1"], capsys)
    assert rc == 7
    assert tokens[-2:] == [root, "--model=claude-cli:sonnet"]
    assert tokens == ["--changed=R-X-1", root, "--model=claude-cli:sonnet"]
    assert err.splitlines().count(USING_LINE) == 1, err

    rc, tokens, err = call(project, tool_root, ["verify"], capsys)
    assert rc == 7
    assert tokens[-2:] == [root, "--model=claude-cli:sonnet"]
    assert tokens == ["verify", root, "--model=claude-cli:sonnet"]
    assert err.splitlines().count(USING_LINE) == 1, err


def test_no_model_flag_is_removed_and_suppresses_injection(env_setup, capsys):
    project, tool_root = env_setup
    root = repo_root_token(project)

    rc, tokens, _ = call(project, tool_root, ["assist", "--changed=R-X-1", "--no-model"], capsys)
    assert rc == 7
    assert tokens == ["--changed=R-X-1", root]

    rc, tokens, _ = call(project, tool_root, ["generate", "comp-x", "--no-model"], capsys)
    assert rc == 7
    assert tokens == ["generate", "comp-x", root]


def test_no_model_flag_forwarded_for_model_no_row(env_setup, capsys):
    project, tool_root = env_setup
    root = repo_root_token(project)

    rc, tokens, _ = call(project, tool_root, ["lint", "--no-model"], capsys)
    assert rc == 7
    assert tokens == ["--no-model", root]