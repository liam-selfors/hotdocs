# hotdocs-criterion: sha256:ccf3c0fd7d190e966aa5752252e9329a146cfe5c5766d33dc6bd25a2588952af
"""AC-CLI-008: the `upstream sync` row (D415).

Covers: R-CLI-001
"""

import json
import os

import hotdocs_cli


def _write_fake_component(project, log_path, return_code):
    comp_dir = project / "gen" / "upstream-linker"
    comp_dir.mkdir(parents=True, exist_ok=True)
    source = (
        "import json\n"
        "\n"
        "def main(argv=None):\n"
        "    with open(" + repr(str(log_path)) + ", 'a', encoding='utf-8') as fh:\n"
        "        fh.write(json.dumps(argv) + '\\n')\n"
        "    return " + repr(return_code) + "\n"
    )
    (comp_dir / "upstream_linker.py").write_text(source, encoding="utf-8")


def _read_calls(log_path):
    if not log_path.exists():
        return []
    lines = [ln for ln in log_path.read_text(encoding="utf-8").splitlines() if ln.strip()]
    return [json.loads(ln) for ln in lines]


def test_upstream_sync_routes_with_strip_zero_and_returns_component_code(tmp_path):
    project = tmp_path / "project"
    project.mkdir()
    tool_root = tmp_path / "tool-root"
    tool_root.mkdir()
    log_path = project / "calls.log"
    _write_fake_component(project, log_path, 3)

    outputs = []

    def output_fn(*args, **kwargs):
        outputs.append(" ".join(str(a) for a in args))

    code = hotdocs_cli.run(
        ["upstream", "sync"],
        tool_root=str(tool_root),
        output_fn=output_fn,
        cwd=str(project),
    )

    repo_root = os.path.abspath(str(project))
    calls = _read_calls(log_path)
    assert calls == [["upstream", "sync", "--repo-root=" + repo_root]]
    assert code == 3


def test_help_lists_upstream_sync_with_its_summary(tmp_path, capsys):
    project = tmp_path / "project"
    project.mkdir()
    tool_root = tmp_path / "tool-root"
    tool_root.mkdir()

    outputs = []

    def output_fn(*args, **kwargs):
        outputs.append(" ".join(str(a) for a in args))

    hotdocs_cli.run(
        ["help"],
        tool_root=str(tool_root),
        output_fn=output_fn,
        cwd=str(project),
    )

    captured = capsys.readouterr()
    text = "\n".join(outputs) + "\n" + captured.out
    lines = text.splitlines()
    summary = "write upstream shims and build the environment"
    assert "upstream sync" in text
    assert summary in text
    assert any("upstream sync" in ln and summary in ln for ln in lines), text