# hotdocs-criterion: sha256:b05715750f657a82e385f0025373a6b8b67e6fe84d3a29b259bdc8c27e683dd3
import json
import os
from pathlib import Path

import hotdocs_cli


EXPECTED_KEYS = sorted(["tool_root", "input_fn", "output_fn", "env", "cwd"])


def _write_fake_init(tool_root, log_path):
    target_dir = Path(tool_root) / "gen" / "hotdocs-init"
    target_dir.mkdir(parents=True, exist_ok=True)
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
        "        'argv': None if argv is None else list(argv),\n"
        "        'keys': sorted(keywords),\n"
        "        'ids': dict((k, id(v)) for k, v in keywords.items()),\n"
        "        'strs': dict((k, None if keywords[k] is None else str(keywords[k]))\n"
        "                     for k in ('tool_root', 'cwd') if k in keywords),\n"
        "        'env': None if env is None else dict(env),\n"
        "        'input_is_builtin': keywords.get('input_fn') is builtins.input,\n"
        "        'print_is_builtin': keywords.get('output_fn') is builtins.print,\n"
        "        'env_is_environ': env is os.environ,\n"
        "    }\n"
        "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(json.dumps(rec) + '\\n')\n"
        "    return 7\n"
    )
    (target_dir / "hotdocs_init.py").write_text(source, encoding="utf-8")


def _read_records(log_path):
    lines = Path(log_path).read_text(encoding="utf-8").splitlines()
    return [json.loads(line) for line in lines if line.strip()]


def test_init_forwards_given_keywords_to_run(tmp_path, monkeypatch):
    tool_root = tmp_path / "toolroot"
    tool_root.mkdir()
    project = tmp_path / "project"
    project.mkdir()
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    monkeypatch.chdir(elsewhere)

    log_path = tmp_path / "calls.log"
    _write_fake_init(tool_root, log_path)

    def f(prompt=""):
        return ""

    def g(*args, **kwargs):
        return None

    e = {"HOTDOCS_TEST_MARKER": "ac-cli-005"}
    c = str(project)

    rc = hotdocs_cli.run(
        ["init", "dir", "--yes"],
        tool_root=str(tool_root),
        input_fn=f,
        output_fn=g,
        env=e,
        cwd=c,
    )

    assert rc == 7

    records = _read_records(log_path)
    assert len(records) == 1
    rec = records[0]

    assert rec["argv"] == ["dir", "--yes"]
    assert not any(str(tok).startswith("--repo-root") for tok in rec["argv"])

    assert rec["keys"] == EXPECTED_KEYS

    assert rec["ids"]["input_fn"] == id(f)
    assert rec["ids"]["output_fn"] == id(g)
    assert rec["ids"]["env"] == id(e) or rec["env"] == e
    assert rec["strs"]["tool_root"] == str(tool_root)
    assert rec["strs"]["cwd"] == c

    assert not (project / "gen").exists()


def test_init_fills_default_keywords(tmp_path, monkeypatch):
    tool_root = tmp_path / "toolroot"
    tool_root.mkdir()
    project = tmp_path / "project"
    project.mkdir()
    monkeypatch.chdir(project)

    log_path = tmp_path / "calls.log"
    _write_fake_init(tool_root, log_path)

    rc = hotdocs_cli.run(["init"], tool_root=str(tool_root))

    assert rc == 7

    records = _read_records(log_path)
    assert len(records) == 1
    rec = records[0]

    assert rec["argv"] == []
    assert rec["keys"] == EXPECTED_KEYS

    assert rec["input_is_builtin"] is True
    assert rec["print_is_builtin"] is True
    assert rec["env_is_environ"] is True or rec["env"] == dict(os.environ)

    got_cwd = rec["strs"]["cwd"]
    assert got_cwd is not None
    assert os.path.realpath(got_cwd) == os.path.realpath(os.getcwd())