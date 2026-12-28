# hotdocs-criterion: sha256:bf8c7ee0d1fe37e68aac9973b9b38196e5c15ae8bde920b933a2781ecd010183
import json
import sys
from pathlib import Path

import run_environment


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write_component(repo_root):
    comp_dir = repo_root / "specs" / "components" / "foo"
    comp_dir.mkdir(parents=True)
    (comp_dir / "component.md").write_text(
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "sealed: true\n"
        "source_path: legacy/foo/\n"
        "---\n"
        "\n"
        "# Foo\n"
    )
    fixtures = comp_dir / "acceptance" / "fixtures"
    fixtures.mkdir(parents=True)
    (fixtures / "helper.py").write_text("VALUE = 2\n")


def write_log_script(tools_dir, log_path):
    tools_dir.mkdir(parents=True)
    script = tools_dir / "log_run.py"
    source = (
        "import json\n"
        "import os\n"
        "import subprocess\n"
        "import sys\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "args = sys.argv[1:]\n"
        "with open(LOG, 'a') as handle:\n"
        "    handle.write(json.dumps({'args': args, "
        "'contained': os.environ.get('HOTDOCS_CONTAINED')}) + '\\n')\n"
        "sys.exit(subprocess.run(args).returncode)\n"
    )
    script.write_text(source)
    return script


class FakeContainment:
    def __init__(self, script):
        self.contained = True
        self.note = "contained by fake"
        self.tool = None
        self._script = script

    def prefix(self, writable=None):
        return [sys.executable, str(self._script)]

    def to_dict(self):
        return {"contained": self.contained, "note": self.note, "tool": self.tool}


def test_ac_runenv_014_fixture_import_runs_inside_containment_prefix(tmp_path, monkeypatch):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    write_component(repo_root)

    tools_dir = tmp_path / "tools"
    log_path = tmp_path / "tools-log" / "runs.log"
    log_path.parent.mkdir(parents=True)
    script = write_log_script(tools_dir, log_path)

    monkeypatch.delenv("HOTDOCS_CONTAINED", raising=False)
    monkeypatch.setattr(run_environment, "containment", lambda: FakeContainment(script))

    env = run_environment.prepare("comp-foo", repo_root)
    try:
        assert field(env, "ok") is True, field(env, "failure_message")

        assert log_path.is_file(), "the containment prefix was never used"
        lines = [line for line in log_path.read_text().splitlines() if line.strip()]
        assert len(lines) == 1, lines

        record = json.loads(lines[0])
        args = record["args"]
        interpreter = field(env, "interpreter")
        assert len(args) >= 2, args
        assert args[0] == str(interpreter), (args, interpreter)
        assert args[1] == "-B", args
        assert record["contained"] == "1", record
    finally:
        env.close()