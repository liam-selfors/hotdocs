# hotdocs-criterion: sha256:9c0b470e8569efb118dd095752b3fc415dce7d1c626b73adb483e8b09e761bff
"""AC-CLI-003: settling the model before a routed component runs (R-CLI-003)."""

import json
import os
import shutil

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

USING_LINE = (
    "hotdocs: using model claude-cli:sonnet from hotdocs.toml "
    "(pass --no-model to skip)"
)

# verb words -> (dir, module, strip)
ROWS = {
    ("generate",): ("gen/component-gate-runner", "component_gate_runner", 0),
    ("author-test",): ("gen/test-author", "test_author", 1),
    ("lint",): ("gen/spec-linter", "spec_linter", 1),
    ("decision", "new"): ("gen/spec-scaffolder", "spec_scaffolder", 0),
    ("assist",): ("gen/spec-completeness-assistant", "spec_completeness_assistant", 1),
    ("verify",): ("gen/provenance-tracker", "provenance_tracker", 0),
}


def _write_fake_component(project, rel_dir, module):
    log_path = str(project / "calls.log")
    d = project / rel_dir
    d.mkdir(parents=True, exist_ok=True)
    source = (
        "import json\n"
        "\n"
        "LOG = " + repr(log_path) + "\n"
        "\n"
        "def main(argv=None):\n"
        "    with open(LOG, 'a', encoding='utf-8') as handle:\n"
        "        handle.write(json.dumps(list(argv) if argv is not None else None) + '\\n')\n"
        "    return 7\n"
    )
    (d / (module + ".py")).write_text(source, encoding="utf-8")


def _write_llm_endpoint(project, behaviour):
    d = project / "gen" / "llm-endpoint"
    d.mkdir(parents=True, exist_ok=True)
    if behaviour == "config":
        body = "    return " + repr(CONFIG) + "\n"
    elif behaviour == "none":
        body = "    return None\n"
    elif behaviour == "raise":
        body = "    raise ValueError(" + repr("bad") + ")\n"
    else:
        raise AssertionError("unknown behaviour " + repr(behaviour))
    source = (
        "# fake llm-endpoint: " + repr(behaviour) + "\n"
        "def load_config(config_path=None):\n" + body
    )
    (d / "llm_endpoint.py").write_text(source, encoding="utf-8")
    cache = d / "__pycache__"
    if cache.exists():
        shutil.rmtree(str(cache), ignore_errors=True)


@pytest.fixture
def env(tmp_path):
    project = tmp_path / "project"
    project.mkdir()
    tool_root = tmp_path / "tool"
    tool_root.mkdir()
    (tool_root / "pyproject.toml").write_text(
        '[project]\nname = "hotdocs"\nversion = "9.8.7a1"\n', encoding="utf-8"
    )
    for rel_dir, module, _strip in ROWS.values():
        _write_fake_component(project, rel_dir, module)
    _write_llm_endpoint(project, "config")
    root = os.path.abspath(str(project))
    return project, tool_root, root


def _invoke(env, capsys, argv):
    project, tool_root, _root = env
    log = project / "calls.log"
    if log.exists():
        log.unlink()
    capsys.readouterr()
    outputs = []
    rc = hotdocs_cli.run(
        list(argv),
        tool_root=str(tool_root),
        output_fn=lambda *a, **k: outputs.append(a),
        cwd=str(project),
    )
    stderr = capsys.readouterr().err
    assert rc == 7, (argv, rc, stderr)
    assert log.exists(), (argv, stderr)
    lines = [ln for ln in log.read_text(encoding="utf-8").splitlines() if ln.strip()]
    assert len(lines) == 1, lines
    return json.loads(lines[0]), stderr


def _given_after_strip(argv):
    for words, (_d, _m, strip) in sorted(ROWS.items(), key=lambda kv: -len(kv[0])):
        if tuple(argv[: len(words)]) == words:
            return list(argv[strip:])
    raise AssertionError("no row for " + repr(argv))


def test_required_rows_get_configured_model_last(env, capsys):
    _project, _tool, root = env
    for argv in (["generate", "comp-x"], ["author-test", "comp-x", "AC-X-1"]):
        tokens, _stderr = _invoke(env, capsys, argv)
        assert tokens == _given_after_strip(argv) + [
            "--repo-root=" + root,
            "--model=claude-cli:sonnet",
        ]


def test_explicit_model_passes_unchanged_without_second_model(env, capsys):
    _project, _tool, root = env
    for argv in (
        ["generate", "comp-x", "--model", "m"],
        ["generate", "comp-x", "--model=m"],
    ):
        tokens, _stderr = _invoke(env, capsys, argv)
        assert tokens == list(argv) + ["--repo-root=" + root]
        assert len([t for t in tokens if t.startswith("--model")]) == 1


def test_no_config_or_invalid_config_injects_nothing(env, capsys):
    project, _tool, root = env
    _write_llm_endpoint(project, "none")
    tokens, stderr = _invoke(env, capsys, ["generate", "comp-x"])
    assert tokens == ["generate", "comp-x", "--repo-root=" + root]
    assert "bad" not in stderr.splitlines()

    _write_llm_endpoint(project, "raise")
    tokens, stderr = _invoke(env, capsys, ["generate", "comp-x"])
    assert tokens == ["generate", "comp-x", "--repo-root=" + root]
    assert "bad" in stderr.splitlines(), stderr


def test_no_model_rows_never_gain_model(env, capsys):
    _project, _tool, root = env
    for argv in (["lint"], ["decision", "new", "x"]):
        tokens, stderr = _invoke(env, capsys, argv)
        assert tokens == _given_after_strip(argv) + ["--repo-root=" + root]
        assert not any(t.startswith("--model") for t in tokens), tokens
        assert "using model" not in stderr


def test_optional_rows_get_model_and_notice(env, capsys):
    _project, _tool, root = env
    for argv in (["assist", "--changed=R-X-1"], ["verify"]):
        tokens, stderr = _invoke(env, capsys, argv)
        assert tokens[-2:] == ["--repo-root=" + root, "--model=claude-cli:sonnet"]
        assert tokens == _given_after_strip(argv) + [
            "--repo-root=" + root,
            "--model=claude-cli:sonnet",
        ]
        assert stderr.splitlines().count(USING_LINE) == 1, stderr


def test_no_model_flag_is_removed_and_nothing_injected(env, capsys):
    _project, _tool, root = env
    for argv in (
        ["assist", "--changed=R-X-1", "--no-model"],
        ["generate", "comp-x", "--no-model"],
    ):
        tokens, _stderr = _invoke(env, capsys, argv)
        expected = [t for t in _given_after_strip(argv) if t != "--no-model"]
        assert tokens == expected + ["--repo-root=" + root]


def test_no_model_row_forwards_no_model_flag_unchanged(env, capsys):
    _project, _tool, root = env
    tokens, _stderr = _invoke(env, capsys, ["lint", "--no-model"])
    assert tokens == ["--no-model", "--repo-root=" + root]