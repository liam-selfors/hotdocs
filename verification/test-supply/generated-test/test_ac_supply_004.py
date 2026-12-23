# hotdocs-criterion: sha256:308add6f15ae0b4fc375ec9d5fe4a5e3dcc4f6e0ebc83c451f61e18651348e6d
import hashlib
import json
from pathlib import Path

import test_supply


ASSEMBLER_SOURCE = (
    "def assemble_criterion(component_id, criterion_id, repo_root):\n"
    "    return {\n"
    "        'component_id': component_id,\n"
    "        'criterion_id': criterion_id,\n"
    "        'covers': 'R-FOO-001',\n"
    "        'criterion_text': 'c',\n"
    "        'requirement_text': 'r',\n"
    "        'interface': 'i',\n"
    "        'glossary': 'g',\n"
    "        'dependency_interfaces': {},\n"
    "        'testing': '',\n"
    "        'fixtures': {},\n"
    "    }\n"
)


def _probe_source(log_path):
    return (
        "import json\n"
        "\n"
        "\n"
        "class _Report:\n"
        "    def __init__(self):\n"
        "        self.ok = True\n"
        "        self.findings = []\n"
        "        self.tests_run = 1\n"
        "        self.tests_reached = 1\n"
        "\n"
        "    def to_dict(self):\n"
        "        return {'ok': self.ok, 'findings': list(self.findings),\n"
        "                'tests_run': self.tests_run, 'tests_reached': self.tests_reached}\n"
        "\n"
        "\n"
        "def probe(test_source, criterion_bundle, module_name, **kwargs):\n"
        "    with open(" + repr(str(log_path)) + ", 'a') as fh:\n"
        "        fh.write(json.dumps({'module_name': module_name, 'kwargs': kwargs}, default=str) + '\\n')\n"
        "    return _Report()\n"
    )


def _header():
    bundle = {
        "criterion_text": "c",
        "requirement_text": "r",
        "interface": "i",
        "glossary": "g",
        "testing": "",
    }
    payload = json.dumps(
        {k: bundle[k] for k in ("criterion_text", "requirement_text", "interface", "glossary", "testing")},
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
    )
    return "# hotdocs-criterion: sha256:" + hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _build_repo(repo_root):
    assembler_dir = repo_root / "gen" / "spec-bundle-assembler"
    assembler_dir.mkdir(parents=True)
    (assembler_dir / "spec_bundle_assembler.py").write_text(ASSEMBLER_SOURCE)

    probe_dir = repo_root / "gen" / "test-probe"
    probe_dir.mkdir(parents=True)
    (probe_dir / "test_probe.py").write_text(_probe_source(repo_root / "probe.log"))

    test_dir = repo_root / "verification" / "foo" / "generated-test"
    test_dir.mkdir(parents=True)
    committed = test_dir / "test_ac_foo_001.py"
    committed.write_text(
        _header() + "\n"
        "import foo\n"
        "\n"
        "\n"
        "def test_foo():\n"
        "    foo.run()\n"
    )
    return committed


def test_discard_deletes_committed_test_and_is_idempotent(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    committed = _build_repo(repo_root)
    assert committed.is_file()

    result = test_supply.discard("comp-foo", "AC-FOO-001", repo_root)
    assert result is None
    assert not committed.exists()

    # A second call, with the file already gone, raises nothing.
    second = test_supply.discard("comp-foo", "AC-FOO-001", repo_root)
    assert second is None
    assert not committed.exists()