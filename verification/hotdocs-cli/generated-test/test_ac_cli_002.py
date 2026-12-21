# hotdocs-criterion: sha256:df6d5ebc8624f2d494c421a97ba8f07553a65942f8b86bfd3add8fc4e7c15fb4
import json
import os
from pathlib import Path

import hotdocs_cli


def _write_fake_lint(project, log_path, record_env=False):
    base = Path(project) / "gen" / "spec-linter"
    base.mkdir(parents=True, exist_ok=True)
    if record_env:
        body = (
            "        f.write(json.dumps([list(argv), os.environ.get("
            + repr("VAR_HOTDOCS_CONFIG")
            + ")]) + "
            + repr("\n")
            + ")\n"
        )
    else:
        body = "        f.write(json.dumps(list(argv)) + " + repr("\n") + ")\n"
    src = (
        "import json\n"
        "import os\n"
        "\n"
        "def main(argv=None):\n"
        "    with open(" + repr(str(log_path)) + ", 'a') as f:\n"
        + body
        + "    return 7\n"
    )
    (base / "spec_linter.py").write_text(src)


def _read_calls(log_path):
    p = Path(log_path)
    if not p.is_file():
        return []
    return [json.loads(line) for line in p.read_text().splitlines() if line.strip()]


def _make_tool_root(tmp_path):
    tool_root = tmp_path / "tool_root"
    tool_root.mkdir()
    return tool_root


def test_repo_root_appended_when_absent(tmp_path, monkeypatch):
    project = tmp_path / "project"
    project.mkdir()
    log = project / "calls.log"
    _write_fake_lint(project, log)
    tool_root = _make_tool_root(tmp_path)
    monkeypatch.chdir(project)
    monkeypatch.delenv("VAR_HOTDOCS_CONFIG", raising=False)

    rc = hotdocs_cli.run(["lint", "a.md"], tool_root=str(tool_root), cwd=str(project))

    assert rc == 7
    calls = _read_calls(log)
    assert calls == [["a.md", "--repo-root=" + os.path.abspath(str(project))]]


def test_repo_root_tokens_forwarded_unchanged_when_present(tmp_path, monkeypatch):
    project = tmp_path / "project"
    project.mkdir()
    log = project / "calls.log"
    _write_fake_lint(project, log)
    tool_root = _make_tool_root(tmp_path)
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    monkeypatch.chdir(elsewhere)
    monkeypatch.delenv("VAR_HOTDOCS_CONFIG", raising=False)

    proj = os.path.abspath(str(project))

    rc1 = hotdocs_cli.run(
        ["lint", "--repo-root", proj, "a.md"], tool_root=str(tool_root), cwd=str(elsewhere)
    )
    rc2 = hotdocs_cli.run(
        ["lint", "--repo-root=" + proj], tool_root=str(tool_root), cwd=str(elsewhere)
    )

    assert rc1 == 7
    assert rc2 == 7
    calls = _read_calls(log)
    assert calls == [
        ["--repo-root", proj, "a.md"],
        ["--repo-root=" + proj],
    ]
    for call in calls:
        count = sum(
            1 for t in call if t == "--repo-root" or t.startswith("--repo-root=")
        )
        assert count == 1


def test_hotdocs_config_env_set_and_restored(tmp_path, monkeypatch):
    project = tmp_path / "project"
    project.mkdir()
    (project / "hotdocs.toml").write_text("# test config\n")
    log = project / "calls.log"
    _write_fake_lint(project, log, record_env=True)
    tool_root = _make_tool_root(tmp_path)
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    monkeypatch.chdir(elsewhere)

    proj = os.path.abspath(str(project))
    expected_config = os.path.join(proj, "hotdocs.toml")

    monkeypatch.delenv("VAR_HOTDOCS_CONFIG", raising=False)
    rc1 = hotdocs_cli.run(
        ["lint", "--repo-root", proj], tool_root=str(tool_root), cwd=str(elsewhere)
    )
    assert rc1 == 7
    assert "VAR_HOTDOCS_CONFIG" not in os.environ

    monkeypatch.setenv("VAR_HOTDOCS_CONFIG", "/x")
    rc2 = hotdocs_cli.run(
        ["lint", "--repo-root", proj], tool_root=str(tool_root), cwd=str(elsewhere)
    )
    assert rc2 == 7
    assert os.environ.get("VAR_HOTDOCS_CONFIG") == "/x"

    monkeypatch.delenv("VAR_HOTDOCS_CONFIG", raising=False)
    assert "VAR_HOTDOCS_CONFIG" not in os.environ

    calls = _read_calls(log)
    assert len(calls) == 2
    first_argv, first_seen = calls[0]
    second_argv, second_seen = calls[1]
    assert first_argv == ["--repo-root", proj]
    assert second_argv == ["--repo-root", proj]
    assert first_seen is not None
    assert os.path.normpath(first_seen) == os.path.normpath(expected_config)
    assert second_seen == "/x"