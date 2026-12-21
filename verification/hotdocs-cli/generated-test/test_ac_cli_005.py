# hotdocs-criterion: sha256:e6e2f52440420fb116b9e940aa6308fd383fab92eeaee0c82cd12761342f8625
"""AC-CLI-005: the `init` row loads `run` from the tool root and forwards keywords."""

import builtins
import json
import os
from pathlib import Path

import hotdocs_cli


def _write_fake_init(tool_root, log_path):
    target = Path(tool_root) / "gen" / "hotdocs-init" / "hotdocs_init.py"
    target.parent.mkdir(parents=True, exist_ok=True)
    source = (
        "import builtins\n"
        "import json\n"
        "import os\n"
        "\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "\n"
        "def run(argv, **keywords):\n"
        "    env = keywords.get('env')\n"
        "    rec = {\n"
        "        'argv': list(argv) if argv is not None else None,\n"
        "        'keys': sorted(keywords),\n"
        "        'tool_root': None if keywords.get('tool_root') is None else str(keywords.get('tool_root')),\n"
        "        'input_id': id(keywords.get('input_fn')),\n"
        "        'output_id': id(keywords.get('output_fn')),\n"
        "        'env_id': id(env),\n"
        "        'input_is_builtin': keywords.get('input_fn') is builtins.input,\n"
        "        'output_is_print': keywords.get('output_fn') is builtins.print,\n"
        "        'env_is_os_environ': env is os.environ,\n"
        "        'env': None if env is None else {str(k): str(v) for k, v in dict(env).items()},\n"
        "        'cwd': None if keywords.get('cwd') is None else str(keywords.get('cwd')),\n"
        "    }\n"
        "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(json.dumps(rec) + '\\n')\n"
        "    return 7\n"
    )
    target.write_text(source, encoding="utf-8")
    return target


def _read_log(log_path):
    lines = [l for l in Path(log_path).read_text(encoding="utf-8").splitlines() if l.strip()]
    return [json.loads(l) for l in lines]


EXPECTED_KEYS = sorted(["tool_root", "input_fn", "output_fn", "env", "cwd"])


def test_init_forwards_given_keywords(tmp_path):
    tool_root = tmp_path / "tool"
    tool_root.mkdir()
    project = tmp_path / "project"
    project.mkdir()
    log_path = tmp_path / "calls.log"
    _write_fake_init(tool_root, log_path)

    def f(prompt=""):
        return ""

    def g(*args, **kwargs):
        return None

    e = {"HOTDOCS_AC_CLI_005_MARKER": "given-env", "PATH": os.environ.get("PATH", "")}
    c = str(project)

    code = hotdocs_cli.run(
        ["init", "dir", "--yes"],
        tool_root=str(tool_root),
        input_fn=f,
        output_fn=g,
        env=e,
        cwd=c,
    )

    assert code == 7
    assert log_path.is_file(), "fake init's run was never called"
    records = _read_log(log_path)
    assert len(records) == 1
    rec = records[0]

    assert rec["argv"] == ["dir", "--yes"]
    assert not any(str(a).startswith("--repo-root") for a in rec["argv"])
    assert rec["keys"] == EXPECTED_KEYS

    assert rec["tool_root"] is not None
    assert Path(rec["tool_root"]).resolve() == tool_root.resolve()
    assert rec["input_id"] == id(f)
    assert rec["output_id"] == id(g)
    assert rec["env"] == e
    assert "VAR_HOTDOCS_CONFIG" not in rec["env"]
    assert "VAR_HOTDOCS_CONFIG" not in e
    assert rec["cwd"] is not None
    assert Path(rec["cwd"]).resolve() == project.resolve()


def test_init_defaults_filled_in(tmp_path, monkeypatch):
    tool_root = tmp_path / "tool"
    tool_root.mkdir()
    project = tmp_path / "project"
    project.mkdir()
    log_path = tmp_path / "calls.log"
    _write_fake_init(tool_root, log_path)

    monkeypatch.chdir(project)
    monkeypatch.setenv("HOTDOCS_AC_CLI_005_MARKER", "process-env")
    monkeypatch.delenv("VAR_HOTDOCS_CONFIG", raising=False)

    # tool_root is supplied only so the fake, not the real hotdocs-init, is loaded.
    code = hotdocs_cli.run(["init"], tool_root=str(tool_root))

    assert code == 7
    assert log_path.is_file(), "fake init's run was never called"
    records = _read_log(log_path)
    assert len(records) == 1
    rec = records[0]

    assert rec["argv"] == []
    assert rec["keys"] == EXPECTED_KEYS
    assert rec["input_is_builtin"] is True
    assert rec["output_is_print"] is True
    assert rec["env"] is not None
    assert rec["env_is_os_environ"] or rec["env"] == {str(k): str(v) for k, v in os.environ.items()}
    assert rec["env"].get("HOTDOCS_AC_CLI_005_MARKER") == "process-env"
    assert rec["cwd"] is not None
    assert Path(os.path.abspath(rec["cwd"])).resolve() == project.resolve()
    assert Path(rec["tool_root"]).resolve() == tool_root.resolve()