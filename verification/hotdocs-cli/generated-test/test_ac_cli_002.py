# hotdocs-criterion: sha256:92e5bc1ed07acb97be869c537835e8ffce957d403906cd99e67f1c94d5279f09
import json
import os
from pathlib import Path

import hotdocs_cli


def _write_fake_lint(project, record_env=False):
    """Write a fake spec-linter at <project>/gen/spec-linter/spec_linter.py."""
    calls_log = str(project / "calls.log")
    env_log = str(project / "env.log")
    src = (
        "import json\n"
        "import os\n"
        "\n"
        "def main(argv=None):\n"
        "    with open(" + repr(calls_log) + ", 'a') as f:\n"
        "        f.write(json.dumps(list(argv) if argv is not None else None) + chr(10))\n"
    )
    if record_env:
        src += (
            "    with open(" + repr(env_log) + ", 'a') as f:\n"
            "        f.write(json.dumps(os.environ.get(" + repr("VAR_HOTDOCS_CONFIG") + ")) + chr(10))\n"
        )
    src += "    return 7\n"
    d = project / "gen" / "spec-linter"
    d.mkdir(parents=True, exist_ok=True)
    (d / "spec_linter.py").write_text(src, encoding="utf-8")


def _read_lines(path):
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def _make_dirs(tmp_path):
    project = tmp_path / "project"
    project.mkdir()
    tool_root = tmp_path / "toolroot"
    tool_root.mkdir()
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    return project, tool_root, elsewhere


def test_repo_root_appended_when_absent(tmp_path, monkeypatch):
    project, tool_root, _ = _make_dirs(tmp_path)
    _write_fake_lint(project)
    monkeypatch.chdir(project)
    out = []

    rc = hotdocs_cli.run(
        ["lint", "a.md"],
        tool_root=str(tool_root),
        output_fn=out.append,
        cwd=str(project),
    )

    assert rc == 7
    calls = _read_lines(project / "calls.log")
    assert calls == [["a.md", "--repo-root=" + os.path.abspath(str(project))]]


def test_repo_root_given_is_forwarded_unchanged(tmp_path, monkeypatch):
    project, tool_root, elsewhere = _make_dirs(tmp_path)
    _write_fake_lint(project)
    monkeypatch.chdir(elsewhere)
    out = []

    rc1 = hotdocs_cli.run(
        ["lint", "--repo-root", str(project), "a.md"],
        tool_root=str(tool_root),
        output_fn=out.append,
        cwd=str(elsewhere),
    )
    rc2 = hotdocs_cli.run(
        ["lint", "--repo-root=" + str(project)],
        tool_root=str(tool_root),
        output_fn=out.append,
        cwd=str(elsewhere),
    )

    assert rc1 == 7
    assert rc2 == 7
    calls = _read_lines(project / "calls.log")
    assert calls == [
        ["--repo-root", str(project), "a.md"],
        ["--repo-root=" + str(project)],
    ]
    for call in calls:
        count = sum(1 for t in call if t == "--repo-root" or t.startswith("--repo-root="))
        assert count == 1


def test_hotdocs_config_variable_set_and_restored(tmp_path, monkeypatch):
    project, tool_root, elsewhere = _make_dirs(tmp_path)
    (project / "hotdocs.toml").write_text("", encoding="utf-8")
    _write_fake_lint(project, record_env=True)
    monkeypatch.chdir(elsewhere)
    out = []

    monkeypatch.delenv("VAR_HOTDOCS_CONFIG", raising=False)
    rc1 = hotdocs_cli.run(
        ["lint", "--repo-root", str(project)],
        tool_root=str(tool_root),
        output_fn=out.append,
        cwd=str(elsewhere),
    )
    assert rc1 == 7
    assert "VAR_HOTDOCS_CONFIG" not in os.environ

    monkeypatch.setenv("VAR_HOTDOCS_CONFIG", "/x")
    rc2 = hotdocs_cli.run(
        ["lint", "--repo-root", str(project)],
        tool_root=str(tool_root),
        output_fn=out.append,
        cwd=str(elsewhere),
    )
    assert rc2 == 7
    assert os.environ.get("VAR_HOTDOCS_CONFIG") == "/x"

    seen = _read_lines(project / "env.log")
    assert len(seen) == 2
    assert seen[0] is not None
    assert os.path.normpath(seen[0]) == os.path.normpath(
        os.path.join(os.path.abspath(str(project)), "hotdocs.toml")
    )
    assert seen[1] == "/x"

    monkeypatch.delenv("VAR_HOTDOCS_CONFIG", raising=False)
    assert "VAR_HOTDOCS_CONFIG" not in os.environ