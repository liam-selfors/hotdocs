# hotdocs-criterion: sha256:f257e89725923cba8ab9d5cd7d105ca4c36199628267bd2d137f70da0859d204
"""AC-CLI-003: --model injection from hotdocs.toml via llm-endpoint's load_config (R-CLI-003)."""

import json
import os

import hotdocs_cli


CONFIG = {
    "provider": "claude-cli",
    "model": "sonnet",
    "base_url": None,
    "api_key_env": None,
    "timeout_seconds": None,
    "auth": None,
}

USING_LINE = (
    "hotdocs: using model claude-cli:sonnet from hotdocs.toml "
    "(pass --no-model to skip)"
)

FAKE_COMPONENTS = [
    ("gen/component-gate-runner", "component_gate_runner"),  # generate, strip 0, required
    ("gen/test-author", "test_author"),  # author-test, strip 1, required
    ("gen/spec-linter", "spec_linter"),  # lint, strip 1, no
    ("gen/spec-scaffolder", "spec_scaffolder"),  # decision new, strip 0, no
    ("gen/spec-completeness-assistant", "spec_completeness_assistant"),  # assist, strip 1, optional
    ("gen/provenance-tracker", "provenance_tracker"),  # verify, strip 0, optional
]


def write_fake_component(project, rel_dir, module):
    log = project / "calls.log"
    directory = project / rel_dir
    directory.mkdir(parents=True, exist_ok=True)
    src = (
        "import json\n"
        "\n"
        "def main(argv=None):\n"
        "    with open(" + repr(str(log)) + ", 'a', encoding='utf-8') as fh:\n"
        "        fh.write(json.dumps(list(argv) if argv is not None else None) + '\\n')\n"
        "    return 7\n"
    )
    (directory / (module + ".py")).write_text(src, encoding="utf-8")


def write_fake_llm_endpoint(project, behaviour):
    directory = project / "gen" / "llm-endpoint"
    directory.mkdir(parents=True, exist_ok=True)
    if behaviour == "config":
        body = "    return " + repr(dict(CONFIG)) + "\n"
    elif behaviour == "none":
        body = "    return None\n"
    elif behaviour == "error":
        body = "    raise ValueError(" + repr("bad") + ")\n"
    else:
        raise AssertionError("unknown behaviour " + repr(behaviour))
    src = "def load_config(config_path=None):\n" + body
    (directory / "llm_endpoint.py").write_text(src, encoding="utf-8")
    if behaviour in ("config", "error"):
        (project / "hotdocs.toml").write_text(
            "[llm]\n" + "provider = " + json.dumps("claude-cli") + "\n"
            + "model = " + json.dumps("sonnet") + "\n",
            encoding="utf-8",
        )


def make_project(tmp_path, name, behaviour):
    project = tmp_path / name
    project.mkdir(parents=True, exist_ok=True)
    for rel_dir, module in FAKE_COMPONENTS:
        write_fake_component(project, rel_dir, module)
    write_fake_llm_endpoint(project, behaviour)
    return project


def read_calls(project):
    log = project / "calls.log"
    if not log.is_file():
        return []
    return [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines() if line.strip()]


def invoke(project, argv, capsys):
    """Run argv against project; return (code, forwarded tokens, stderr lines)."""
    capsys.readouterr()
    before = len(read_calls(project))
    code = hotdocs_cli.run(
        list(argv),
        cwd=str(project),
        output_fn=lambda *a, **k: None,
        env=dict(os.environ),
    )
    err = capsys.readouterr().err
    calls = read_calls(project)
    assert len(calls) == before + 1, "fake component was not called exactly once for " + repr(argv)
    return code, calls[-1], err.splitlines()


def repo_token(project):
    return "--repo-root=" + os.path.abspath(str(project))


def test_required_rows_gain_model_last(tmp_path, capsys):
    project = make_project(tmp_path, "p1", "config")
    rr = repo_token(project)

    code, tokens, err = invoke(project, ["generate", "comp-x"], capsys)
    assert code == 7
    assert tokens == ["generate", "comp-x", rr, "--model=claude-cli:sonnet"]
    assert not any("using model" in line for line in err)

    code, tokens, err = invoke(project, ["author-test", "comp-x", "AC-X-1"], capsys)
    assert code == 7
    assert tokens == ["comp-x", "AC-X-1", rr, "--model=claude-cli:sonnet"]
    assert not any("using model" in line for line in err)


def test_explicit_model_passes_unchanged(tmp_path, capsys):
    project = make_project(tmp_path, "p2", "config")
    rr = repo_token(project)

    code, tokens, _ = invoke(project, ["generate", "comp-x", "--model", "m"], capsys)
    assert code == 7
    assert tokens == ["generate", "comp-x", "--model", "m", rr]

    code, tokens, _ = invoke(project, ["generate", "comp-x", "--model=m"], capsys)
    assert code == 7
    assert tokens == ["generate", "comp-x", "--model=m", rr]


def test_load_config_none_then_value_error(tmp_path, capsys):
    project_none = make_project(tmp_path, "p3a", "none")
    code, tokens, _ = invoke(project_none, ["generate", "comp-x"], capsys)
    assert code == 7
    assert tokens == ["generate", "comp-x", repo_token(project_none)]

    project_err = make_project(tmp_path, "p3b", "error")
    code, tokens, err = invoke(project_err, ["generate", "comp-x"], capsys)
    assert code == 7
    assert tokens == ["generate", "comp-x", repo_token(project_err)]
    assert "bad" in err


def test_no_rows_never_gain_model(tmp_path, capsys):
    project = make_project(tmp_path, "p4", "config")
    rr = repo_token(project)

    code, tokens, err = invoke(project, ["lint"], capsys)
    assert code == 7
    assert tokens == [rr]
    assert not any(t == "--model" or t.startswith("--model=") for t in tokens)
    assert not any("using model" in line for line in err)

    code, tokens, err = invoke(project, ["decision", "new", "x"], capsys)
    assert code == 7
    assert tokens == ["decision", "new", "x", rr]
    assert not any(t == "--model" or t.startswith("--model=") for t in tokens)
    assert not any("using model" in line for line in err)


def test_optional_rows_gain_model_and_print_notice(tmp_path, capsys):
    project = make_project(tmp_path, "p5", "config")
    rr = repo_token(project)

    code, tokens, err = invoke(project, ["assist", "--changed=R-X-1"], capsys)
    assert code == 7
    assert tokens[-2:] == [rr, "--model=claude-cli:sonnet"]
    assert tokens == ["--changed=R-X-1", rr, "--model=claude-cli:sonnet"]
    assert err.count(USING_LINE) == 1

    code, tokens, err = invoke(project, ["verify"], capsys)
    assert code == 7
    assert tokens[-2:] == [rr, "--model=claude-cli:sonnet"]
    assert tokens == ["verify", rr, "--model=claude-cli:sonnet"]
    assert err.count(USING_LINE) == 1


def test_no_model_removed_for_model_rows(tmp_path, capsys):
    project = make_project(tmp_path, "p6", "config")
    rr = repo_token(project)

    code, tokens, err = invoke(project, ["assist", "--changed=R-X-1", "--no-model"], capsys)
    assert code == 7
    assert tokens == ["--changed=R-X-1", rr]
    assert not any("using model" in line for line in err)

    code, tokens, err = invoke(project, ["generate", "comp-x", "--no-model"], capsys)
    assert code == 7
    assert tokens == ["generate", "comp-x", rr]
    assert not any("using model" in line for line in err)


def test_no_model_forwarded_for_no_row(tmp_path, capsys):
    project = make_project(tmp_path, "p7", "config")
    rr = repo_token(project)

    code, tokens, err = invoke(project, ["lint", "--no-model"], capsys)
    assert code == 7
    assert tokens == ["--no-model", rr]
    assert not any("using model" in line for line in err)