# hotdocs-criterion: sha256:c95431e403ec6774ac4d268642988ca1ecdb51653614e34cb04f3aa80422f110
import json
import os
import sys

import hotdocs_cli


FAKE_EXIT = 7


def _write_fake_init(tool_root, log_path):
    target = tool_root / "gen" / "hotdocs-init"
    target.mkdir(parents=True, exist_ok=True)
    source = (
        "import builtins\n"
        "import json\n"
        "import os\n"
        "\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "\n"
        "def run(argv, **keywords):\n"
        "    env = keywords.get('env')\n"
        "    try:\n"
        "        env_equal = env is not None and dict(env) == dict(os.environ)\n"
        "    except Exception:\n"
        "        env_equal = False\n"
        "    rec = {\n"
        "        'argv': list(argv) if argv is not None else None,\n"
        "        'keys': sorted(keywords),\n"
        "        'ids': {k: id(v) for k, v in keywords.items()},\n"
        "        'tool_root': None if keywords.get('tool_root') is None else str(keywords.get('tool_root')),\n"
        "        'cwd': None if keywords.get('cwd') is None else str(keywords.get('cwd')),\n"
        "        'getcwd': os.getcwd(),\n"
        "        'input_is_builtin': keywords.get('input_fn') is builtins.input,\n"
        "        'output_is_print': keywords.get('output_fn') is builtins.print,\n"
        "        'env_is_environ': env is os.environ,\n"
        "        'env_equal': env_equal,\n"
        "    }\n"
        "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(json.dumps(rec) + '\\n')\n"
        "    return " + repr(FAKE_EXIT) + "\n"
    )
    (target / "hotdocs_init.py").write_text(source, encoding="utf-8")


def _read_log(log_path):
    assert log_path.is_file(), "fake init run was never called"
    lines = [l for l in log_path.read_text(encoding="utf-8").splitlines() if l.strip()]
    assert len(lines) == 1, lines
    return json.loads(lines[0])


def _setup(tmp_path):
    sys.modules.pop("hotdocs_init", None)
    tool_root = tmp_path / "toolroot"
    tool_root.mkdir()
    project = tmp_path / "project"
    project.mkdir()
    log_path = tmp_path / "calls.log"
    _write_fake_init(tool_root, log_path)
    assert not (project / "gen").exists()
    return tool_root, project, log_path


def test_init_forwards_tokens_and_keywords(tmp_path):
    tool_root, project, log_path = _setup(tmp_path)

    def f(prompt=""):
        return ""

    def g(*args, **kwargs):
        return None

    e = {"HOTDOCS_TEST_MARKER": "1"}
    c = str(project)

    code = hotdocs_cli.run(
        ["init", "dir", "--yes"],
        tool_root=tool_root,
        input_fn=f,
        output_fn=g,
        env=e,
        cwd=c,
    )

    rec = _read_log(log_path)
    assert rec["argv"] == ["dir", "--yes"]
    assert not any(str(t).startswith("--repo-root") for t in rec["argv"])
    assert rec["keys"] == sorted(["tool_root", "input_fn", "output_fn", "env", "cwd"])
    assert rec["ids"]["input_fn"] == id(f)
    assert rec["ids"]["output_fn"] == id(g)
    assert rec["ids"]["env"] == id(e)
    assert rec["tool_root"] == str(tool_root)
    assert rec["cwd"] == c
    assert code == FAKE_EXIT
    assert not (project / "gen").exists()


def test_init_defaults_filled_in(tmp_path, monkeypatch):
    tool_root, project, log_path = _setup(tmp_path)
    monkeypatch.chdir(project)

    code = hotdocs_cli.run(["init"], tool_root=tool_root)

    rec = _read_log(log_path)
    assert rec["argv"] == []
    assert rec["keys"] == sorted(["tool_root", "input_fn", "output_fn", "env", "cwd"])
    assert rec["input_is_builtin"] is True
    assert rec["output_is_print"] is True
    assert rec["env_is_environ"] or rec["env_equal"]
    assert rec["cwd"] is not None
    assert os.path.realpath(os.path.abspath(rec["cwd"])) == os.path.realpath(rec["getcwd"])
    assert os.path.realpath(rec["getcwd"]) == os.path.realpath(str(project))
    assert code == FAKE_EXIT