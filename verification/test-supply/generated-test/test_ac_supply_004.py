# hotdocs-criterion: sha256:5f78c29daa8be854177ec2c8f9e8433736488a2c69c775f184274e754a60ca3a
import hashlib
import json
from pathlib import Path

import test_supply


ASSEMBLER_SOURCE = (
    "def assemble_criterion(component_id, criterion_id, repo_root):\n"
    "    return {\n"
    "        'component_id': component_id,\n"
    "        'criterion_id': criterion_id,\n"
    "        'covers': " + repr("R-FOO-001") + ",\n"
    "        'criterion_text': " + repr("c") + ",\n"
    "        'requirement_text': " + repr("r") + ",\n"
    "        'interface': " + repr("i") + ",\n"
    "        'glossary': " + repr("g") + ",\n"
    "        'dependency_interfaces': {},\n"
    "        'testing': " + repr("") + ",\n"
    "        'fixtures': {},\n"
    "    }\n"
)


PROBE_SOURCE = (
    "import json\n"
    "from pathlib import Path\n"
    "\n"
    "LOG = Path(__file__).resolve().parent.parent.parent / " + repr("probe.log") + "\n"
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
    "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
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
    text = json.dumps(
        {k: bundle[k] for k in ("criterion_text", "requirement_text", "interface", "glossary", "testing")},
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
    )
    return "# hotdocs-criterion: sha256:" + hashlib.sha256(text.encode("utf-8")).hexdigest()


def _plant_stand_ins(repo_root: Path):
    assembler_dir = repo_root / "gen" / "spec-bundle-assembler"
    assembler_dir.mkdir(parents=True, exist_ok=True)
    (assembler_dir / "spec_bundle_assembler.py").write_text(ASSEMBLER_SOURCE, encoding="utf-8")
    probe_dir = repo_root / "gen" / "test-probe"
    probe_dir.mkdir(parents=True, exist_ok=True)
    (probe_dir / "test_probe.py").write_text(PROBE_SOURCE, encoding="utf-8")


def test_discard_deletes_committed_test_and_second_call_raises_nothing(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    _plant_stand_ins(repo_root)

    committed = repo_root / "verification" / "foo" / "generated-test" / "test_ac_foo_001.py"
    committed.parent.mkdir(parents=True, exist_ok=True)
    committed.write_text(
        _header() + "\n"
        + "def test_something():\n"
        + "    assert True\n",
        encoding="utf-8",
    )
    assert committed.is_file()

    result = test_supply.discard("comp-foo", "AC-FOO-001", repo_root)
    assert result is None
    assert not committed.exists()

    # The second call, with nothing to delete, does nothing and raises nothing.
    second = test_supply.discard("comp-foo", "AC-FOO-001", repo_root)
    assert second is None
    assert not committed.exists()