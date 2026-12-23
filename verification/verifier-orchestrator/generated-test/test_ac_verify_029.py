# hotdocs-criterion: sha256:c746d3317c025d07f65e81e922e918714d4c8784ce0dd67e6917c66ffd9d4c04
import hashlib
import json
from pathlib import Path

import verifier_orchestrator


COMPONENT_ID = "comp-qux"
CRITERION_ID = "AC-QUX-001"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


BUNDLE = {
    "component_id": COMPONENT_ID,
    "criterion_id": CRITERION_ID,
    "covers": "R-QUX-001",
    "criterion_text": "Given qux's table When the test reads b Then it is 2",
    "requirement_text": "R-QUX-001 Qux MUST hold its table.",
    "interface": "# Library\n\nQux holds data/table.txt.",
    "glossary": "# Glossary",
    "dependency_interfaces": {},
    "testing": "",
    "fixtures": {},
}


def header_line():
    payload = json.dumps(
        {k: BUNDLE[k] for k in ("criterion_text", "requirement_text", "interface", "glossary", "testing")},
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
    )
    return "# hotdocs-criterion: sha256:" + hashlib.sha256(payload.encode("utf-8")).hexdigest()


ADAPTER_SOURCE = (
    "from pathlib import Path\n"
    "\n"
    "KIND = 'fake'\n"
    "\n"
    "\n"
    "def layout_errors(*args, **kwargs):\n"
    "    return []\n"
    "\n"
    "\n"
    "def surface(*args, **kwargs):\n"
    "    return {'names': []}\n"
    "\n"
    "\n"
    "def guidance(*args, **kwargs):\n"
    "    return {'generator': 'Fake generator text.', 'test_author': 'Fake test text.'}\n"
    "\n"
    "\n"
    "def provision(repo_root):\n"
    "    return {'ok': True, 'reason': '', 'versions': {'fake': '1.0'}, 'lockfile_sha256': None}\n"
    "\n"
    "\n"
    "def asset_runner(asset_file):\n"
    "    path = Path(asset_file)\n"
    "\n"
    "    def run(entry, args):\n"
    "        for line in path.read_text().splitlines():\n"
    "            key, _, value = line.partition('=')\n"
    "            if key == entry:\n"
    "                return int(value)\n"
    "        raise KeyError(entry)\n"
    "\n"
    "    return run\n"
    "\n"
    "\n"
    "def strength_sites(asset_file):\n"
    "    return [{'description': '1: a'}, {'description': '2: b'}]\n"
    "\n"
    "\n"
    "def apply_site(asset_file, site):\n"
    "    path = Path(asset_file)\n"
    "    number = int(site['description'].split(':', 1)[0])\n"
    "    lines = path.read_text().splitlines()\n"
    "    key, _, value = lines[number - 1].partition('=')\n"
    "    lines[number - 1] = key + '=' + str(int(value) + 1)\n"
    "    path.write_text('\\n'.join(lines) + '\\n')\n"
)


def assembler_source():
    return (
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    return " + repr(BUNDLE) + "\n"
    )


def probe_source(log_path):
    return (
        "import json\n"
        "\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "\n"
        "\n"
        "class _Report:\n"
        "    def __init__(self):\n"
        "        self.ok = True\n"
        "        self.findings = []\n"
        "\n"
        "    def to_dict(self):\n"
        "        return {'ok': self.ok, 'findings': list(self.findings)}\n"
        "\n"
        "\n"
        "def _plain(value):\n"
        "    if isinstance(value, (list, tuple)):\n"
        "        return [_plain(v) for v in value]\n"
        "    if value is None or isinstance(value, (str, int, float, bool)):\n"
        "        return value\n"
        "    return str(value)\n"
        "\n"
        "\n"
        "def probe(test_source, criterion_bundle, module_name, **kwargs):\n"
        "    with open(LOG, 'a', encoding='utf-8') as handle:\n"
        "        handle.write(json.dumps({k: _plain(v) for k, v in kwargs.items()}) + '\\n')\n"
        "    return _Report()\n"
    )


CACHED_TEST_BODY = (
    "import pytest\n"
    "\n"
    "\n"
    "def test_table_asset(asset_runner):\n"
    "    assert asset_runner('data/table.txt')('b', []) == 2\n"
    "    with pytest.raises(KeyError):\n"
    "        asset_runner('data/other.txt')\n"
)


def build_fixture(repo_root, probe_log):
    repo_root = Path(repo_root)
    comp = repo_root / "specs" / "components" / "qux"
    write(
        comp / "component.md",
        "---\n"
        "id: comp-qux\n"
        "title: Qux\n"
        "status: draft\n"
        "owners: [team]\n"
        "depends_on: []\n"
        "realizes: [P-QUX]\n"
        "assets: [fake:data/table.txt]\n"
        "---\n"
        "\n"
        "# Qux\n"
        "\n"
        "## Purpose\n"
        "\n"
        "Qux holds a table.\n",
    )
    write(
        comp / "requirements" / "R-QUX-001.md",
        "# R-QUX-001\n\n**R-QUX-001** — Qux MUST hold its table.\n",
    )
    write(
        comp / "interface" / "library.md",
        "# Library\n\nQux holds data/table.txt.\n",
    )
    write(
        comp / "acceptance" / "AC-QUX-001.md",
        "# AC-QUX-001\n"
        "\n"
        "Covers: R-QUX-001\n"
        "Kind: generated-test\n"
        "\n"
        "```gherkin\n"
        "Given qux's table\n"
        "When the test reads b\n"
        "Then it is 2\n"
        "```\n",
    )
    write(
        repo_root / "specs" / "product" / "P-QUX.md",
        "---\n"
        "id: P-QUX\n"
        "title: Qux capability\n"
        "status: draft\n"
        "owners: [team]\n"
        "---\n"
        "\n"
        "# Qux capability\n",
    )
    write(repo_root / "specs" / "glossary.md", "# Glossary\n")
    write(repo_root / "specs" / "architecture" / "asset-kind-fake.md", "# Fake kind\n")
    write(repo_root / "gen" / "kind-fake" / "kind_fake.py", ADAPTER_SOURCE)
    write(repo_root / "gen" / "qux" / "qux.py", "")
    write(repo_root / "gen" / "qux" / "data" / "table.txt", "a=1\nb=2\n")
    write(
        repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        assembler_source(),
    )
    write(repo_root / "gen" / "test-probe" / "test_probe.py", probe_source(probe_log))
    write(
        repo_root / "verification" / "qux" / "generated-test" / "test_ac_qux_001.py",
        header_line() + "\n" + CACHED_TEST_BODY,
    )


def find_criterion(report):
    for entry in field(report, "criteria"):
        if field(entry, "id") == CRITERION_ID:
            return entry
    raise AssertionError("criterion " + CRITERION_ID + " not in report")


def test_asset_criterion_passes(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    probe_log = tmp_path / "probe.log"
    build_fixture(repo_root, probe_log)

    report = verifier_orchestrator.verify(COMPONENT_ID, repo_root)

    entry = find_criterion(report)
    assert field(entry, "result") == "pass", entry


def test_probe_receives_declared_assets(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    probe_log = tmp_path / "probe.log"
    build_fixture(repo_root, probe_log)

    verifier_orchestrator.verify(COMPONENT_ID, repo_root)

    assert probe_log.is_file(), "test-probe stand-in was never called"
    calls = [json.loads(line) for line in probe_log.read_text(encoding="utf-8").splitlines() if line.strip()]
    assert len(calls) >= 1
    for call in calls:
        assert "assets" in call, call
        assert list(call["assets"]) == ["data/table.txt"], call