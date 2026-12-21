# hotdocs-criterion: sha256:f631bed2a336c730aadc9b6f817f44b0d4d7184d8f251d0670e1e66e3926066f
import json
import os

import hotdocs_cli


def _write_fake_upstream_linker(project, log_path):
    module_dir = project / "gen" / "upstream-linker"
    module_dir.mkdir(parents=True, exist_ok=True)
    source = (
        "import json\n"
        "\n"
        "LOG_PATH = " + repr(str(log_path)) + "\n"
        "\n"
        "def main(argv=None):\n"
        "    with open(LOG_PATH, 'a', encoding='utf-8') as handle:\n"
        "        handle.write(json.dumps(list(argv) if argv is not None else None) + '\\n')\n"
        "    return 3\n"
    )
    (module_dir / "upstream_linker.py").write_text(source, encoding="utf-8")


def _read_calls(log_path):
    if not log_path.exists():
        return []
    return [
        json.loads(line)
        for line in log_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def test_ac_cli_008_upstream_sync_row(tmp_path, capsys):
    project = tmp_path / "project"
    project.mkdir()
    tool_root = tmp_path / "toolroot"
    tool_root.mkdir()
    log_path = project / "calls.log"
    _write_fake_upstream_linker(project, log_path)

    outputs = []

    def output_fn(*args, **kwargs):
        outputs.append(" ".join(str(a) for a in args))

    code = hotdocs_cli.run(
        ["upstream", "sync"],
        tool_root=str(tool_root),
        output_fn=output_fn,
        env=dict(os.environ),
        cwd=str(project),
    )

    calls = _read_calls(log_path)
    expected_root = os.path.abspath(str(project))
    assert calls == [["upstream", "sync", "--repo-root=" + expected_root]]
    assert code == 3

    help_outputs = []

    def help_output_fn(*args, **kwargs):
        help_outputs.append(" ".join(str(a) for a in args))

    capsys.readouterr()
    hotdocs_cli.run(
        ["help"],
        tool_root=str(tool_root),
        output_fn=help_output_fn,
        env=dict(os.environ),
        cwd=str(project),
    )
    captured = capsys.readouterr()

    text = "\n".join(help_outputs) + "\n" + captured.out
    lines = text.splitlines()
    summary = "write upstream shims and build the environment"
    assert any("upstream sync" in line and summary in line for line in lines), text

    # The help call never invokes the component.
    assert len(_read_calls(log_path)) == 1