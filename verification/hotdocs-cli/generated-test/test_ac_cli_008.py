# hotdocs-criterion: sha256:e82014b05f45310fea0b9453c4bc6a8ba9f04f04794243521f3c8cc99ec8ba29
import json
import os

import hotdocs_cli


def _write_fake_upstream_linker(project, log_path):
    fake_dir = project / "gen" / "upstream-linker"
    fake_dir.mkdir(parents=True, exist_ok=True)
    source = (
        "import json\n"
        "\n"
        "LOG_PATH = " + repr(str(log_path)) + "\n"
        "\n"
        "def main(argv=None):\n"
        "    with open(LOG_PATH, 'a', encoding='utf-8') as handle:\n"
        "        handle.write(json.dumps(argv) + '\\n')\n"
        "    return 3\n"
    )
    (fake_dir / "upstream_linker.py").write_text(source, encoding="utf-8")


def _read_calls(log_path):
    if not log_path.exists():
        return []
    lines = log_path.read_text(encoding="utf-8").splitlines()
    return [json.loads(line) for line in lines if line.strip()]


def test_ac_cli_008_upstream_sync_row(tmp_path, capsys):
    project = tmp_path / "project"
    project.mkdir()
    log_path = project / "calls.log"
    _write_fake_upstream_linker(project, log_path)

    repo_root = os.path.abspath(str(project))

    outputs = []

    def output_fn(*args, **kwargs):
        outputs.append(" ".join(str(a) for a in args))

    code = hotdocs_cli.run(
        ["upstream", "sync"], cwd=str(project), output_fn=output_fn
    )

    calls = _read_calls(log_path)
    assert len(calls) == 1, calls
    assert calls[0] == ["upstream", "sync", "--repo-root=" + repo_root]
    assert code == 3

    outputs.clear()
    capsys.readouterr()

    hotdocs_cli.run(["help"], cwd=str(project), output_fn=output_fn)

    captured = capsys.readouterr()
    text = "\n".join(outputs) + "\n" + captured.out
    lines = text.splitlines()
    summary = "write upstream shims and build the environment"
    matching = [line for line in lines if "upstream sync" in line and summary in line]
    assert matching, text

    # The fake must not have been called by help.
    assert len(_read_calls(log_path)) == 1