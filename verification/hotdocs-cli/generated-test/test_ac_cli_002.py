# hotdocs-criterion: sha256:96d81bf4ecd2fb309b8422d26dd75e3190192318b0622201ec8195a0d9654644
import json
import os

import hotdocs_cli


def _write_fake_lint(project, record_env=False):
    base = project / "gen" / "spec-linter"
    base.mkdir(parents=True, exist_ok=True)
    log_path = str(project / "calls.log")
    if record_env:
        body = "    payload = os.environ.get(" + repr("VAR_HOTDOCS_CONFIG") + ")\n"
    else:
        body = "    payload = argv\n"
    source = (
        "import json\n"
        "import os\n"
        "\n"
        "\n"
        "def main(argv=None):\n"
        + body
        + "    with open(" + repr(log_path) + ", " + repr("a") + ") as handle:\n"
        "        handle.write(json.dumps(payload) + " + repr("\n") + ")\n"
        "    return 7\n"
    )
    (base / "spec_linter.py").write_text(source)
    return project / "calls.log"


def _read_calls(log_path):
    if not log_path.exists():
        return []
    return [json.loads(line) for line in log_path.read_text().splitlines() if line.strip()]


def _make_dirs(tmp_path):
    project = tmp_path / "project"
    project.mkdir()
    tool_root = tmp_path / "tool_root"
    tool_root.mkdir()
    return project, tool_root


def test_absent_repo_root_is_appended_absolute(tmp_path, monkeypatch):
    project, tool_root = _make_dirs(tmp_path)
    log_path = _write_fake_lint(project)
    monkeypatch.delenv("VAR_HOTDOCS_CONFIG", raising=False)
    monkeypatch.chdir(project)

    code = hotdocs_cli.run(["lint", "a.md"], tool_root=str(tool_root), cwd=str(project))

    assert code == 7
    calls = _read_calls(log_path)
    assert calls == [["a.md", "--repo-root=" + os.path.abspath(str(project))]]


def test_present_repo_root_forwarded_unchanged_separate_form(tmp_path, monkeypatch):
    project, tool_root = _make_dirs(tmp_path)
    log_path = _write_fake_lint(project)
    monkeypatch.delenv("VAR_HOTDOCS_CONFIG", raising=False)
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    monkeypatch.chdir(elsewhere)

    code = hotdocs_cli.run(
        ["lint", "--repo-root", str(project), "a.md"],
        tool_root=str(tool_root),
        cwd=str(elsewhere),
    )

    assert code == 7
    calls = _read_calls(log_path)
    assert calls == [["--repo-root", str(project), "a.md"]]
    assert sum(1 for t in calls[0] if t.startswith("--repo-root")) == 1


def test_present_repo_root_forwarded_unchanged_equals_form(tmp_path, monkeypatch):
    project, tool_root = _make_dirs(tmp_path)
    log_path = _write_fake_lint(project)
    monkeypatch.delenv("VAR_HOTDOCS_CONFIG", raising=False)
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    monkeypatch.chdir(elsewhere)

    code = hotdocs_cli.run(
        ["lint", "--repo-root=" + str(project)],
        tool_root=str(tool_root),
        cwd=str(elsewhere),
    )

    assert code == 7
    calls = _read_calls(log_path)
    assert calls == [["--repo-root=" + str(project)]]


def test_hotdocs_config_variable_set_and_restored(tmp_path, monkeypatch):
    project, tool_root = _make_dirs(tmp_path)
    (project / "hotdocs.toml").write_text("")
    log_path = _write_fake_lint(project, record_env=True)
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    monkeypatch.chdir(elsewhere)
    monkeypatch.delenv("VAR_HOTDOCS_CONFIG", raising=False)

    code = hotdocs_cli.run(
        ["lint", "--repo-root", str(project)],
        tool_root=str(tool_root),
        cwd=str(elsewhere),
    )
    assert code == 7
    assert "VAR_HOTDOCS_CONFIG" not in os.environ

    monkeypatch.setenv("VAR_HOTDOCS_CONFIG", "/x")
    code = hotdocs_cli.run(
        ["lint", "--repo-root", str(project)],
        tool_root=str(tool_root),
        cwd=str(elsewhere),
    )
    assert code == 7
    assert os.environ.get("VAR_HOTDOCS_CONFIG") == "/x"

    monkeypatch.delenv("VAR_HOTDOCS_CONFIG", raising=False)

    calls = _read_calls(log_path)
    expected_path = os.path.join(os.path.abspath(str(project)), "hotdocs.toml")
    assert calls == [expected_path, "/x"]
    assert "VAR_HOTDOCS_CONFIG" not in os.environ