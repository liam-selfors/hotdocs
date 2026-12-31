# hotdocs-criterion: sha256:ac600c502b741cb7bb960cef7609cd197a2b18cf601511227d6abd4f16a60ce5
import builtins
import json
import os
from pathlib import Path

import hotdocs_cli


EXPECTED_KEYS = sorted(["tool_root", "input_fn", "output_fn", "env", "cwd"])


def _write_fake_init(tool_root, log_path):
    d = Path(tool_root) / "gen" / "hotdocs-init"
    d.mkdir(parents=True, exist_ok=True)
    src = (
        "import builtins\n"
        "import json\n"
        "import os\n"
        "\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "\n"
        "def run(argv, **keywords):\n"
        "    tr = keywords.get('tool_root')\n"
        "    cw = keywords.get('cwd')\n"
        "    env = keywords.get('env')\n"
        "    rec = {\n"
        "        'argv': list(argv) if argv is not None else None,\n"
        "        'keys': sorted(keywords),\n"
        "        'ids': {k: id(v) for k, v in keywords.items()},\n"
        "        'tool_root': os.fspath(tr) if tr is not None else None,\n"
        "        'cwd': os.fspath(cw) if cw is not None else None,\n"
        "        'env': dict(env) if env is not None else None,\n"
        "        'env_is_environ': env is os.environ,\n"
        "        'input_is_builtin': keywords.get('input_fn') is builtins.input,\n"
        "        'output_is_print': keywords.get('output_fn') is builtins.print,\n"
        "    }\n"
        "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(json.dumps(rec) + '\\n')\n"
        "    return 7\n"
    )
    (d / "hotdocs_init.py").write_text(src, encoding="utf-8")


def _read_log(log_path):
    lines = [l for l in Path(log_path).read_text(encoding="utf-8").splitlines() if l.strip()]
    return [json.loads(l) for l in lines]


def _same_path(a, b):
    return os.path.realpath(os.fspath(a)) == os.path.realpath(os.fspath(b))


def test_init_forwards_given_keywords_and_returns_exit_code(tmp_path):
    tool_root = tmp_path / "tool"
    project = tmp_path / "project"
    tool_root.mkdir()
    project.mkdir()
    log_path = tmp_path / "calls.log"
    _write_fake_init(tool_root, log_path)
    assert not (project / "gen").exists()

    def f(prompt=""):
        return ""

    def g(*args, **kwargs):
        return None

    e = {"HOTDOCS_TEST_MARK": "1"}
    c = str(project)

    rc = hotdocs_cli.run(
        ["init", "dir", "--yes"],
        tool_root=str(tool_root),
        input_fn=f,
        output_fn=g,
        env=e,
        cwd=c,
    )

    records = _read_log(log_path)
    assert len(records) == 1
    rec = records[0]
    assert rec["argv"] == ["dir", "--yes"]
    assert not any(str(t).startswith("--repo-root") for t in rec["argv"])
    assert rec["keys"] == EXPECTED_KEYS
    assert rec["ids"]["input_fn"] == id(f)
    assert rec["ids"]["output_fn"] == id(g)
    assert rec["env"] == e
    assert _same_path(rec["cwd"], c)
    assert _same_path(rec["tool_root"], tool_root)
    assert rc == 7


def test_init_fills_defaults_when_keywords_not_given(tmp_path, monkeypatch):
    tool_root = tmp_path / "tool"
    project = tmp_path / "project"
    tool_root.mkdir()
    project.mkdir()
    log_path = tmp_path / "calls.log"
    _write_fake_init(tool_root, log_path)
    monkeypatch.chdir(project)

    rc = hotdocs_cli.run(["init"], tool_root=str(tool_root))

    records = _read_log(log_path)
    assert len(records) == 1
    rec = records[0]
    assert rec["argv"] == []
    assert rec["keys"] == EXPECTED_KEYS
    assert rec["input_is_builtin"] is True
    assert rec["output_is_print"] is True
    assert rec["env"] == dict(os.environ)
    assert rec["cwd"] is not None
    assert _same_path(rec["cwd"], project)
    assert rc == 7