# hotdocs-criterion: sha256:949a985ffab3677616c0076d92717dfdcc07a103e588ed0da55e5ca4c134c2d6
import hashlib
import json
from pathlib import Path

import verifier_orchestrator


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


CRITERION_ID = "AC-QUX-001"

BUNDLE = {
    "component_id": "comp-qux",
    "criterion_id": CRITERION_ID,
    "covers": "R-QUX-001",
    "criterion_text": "Given the table asset When it is read Then b is 2",
    "requirement_text": "R-QUX-001: the table maps b to 2.",
    "interface": "Qux has no callables.",
    "glossary": "Glossary text.",
    "dependency_interfaces": {},
    "testing": "",
    "fixtures": {},
}


def bundle_hash():
    keys = ("criterion_text", "requirement_text", "interface", "glossary", "testing")
    text = json.dumps(
        {k: BUNDLE[k] for k in keys},
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
    )
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def kind_fake_source():
    return (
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
        "def guidance():\n"
        "    return {'generator': 'Fake generator text.', 'test_author': 'Fake test text.'}\n"
        "\n"
        "\n"
        "def provision(repo_root):\n"
        "    return {'ok': True, 'reason': '', 'versions': {'fake': '1.0'}, 'lockfile_sha256': None}\n"
        "\n"
        "\n"
        "def asset_runner(asset_file):\n"
        "    def run(entry, args):\n"
        "        text = Path(asset_file).read_text(encoding='utf-8')\n"
        "        prefix = entry + '='\n"
        "        for line in text.splitlines():\n"
        "            if line.startswith(prefix):\n"
        "                return int(line[len(prefix):].strip())\n"
        "        raise KeyError(entry)\n"
        "    return run\n"
        "\n"
        "\n"
        "def strength_sites(asset_file):\n"
        "    return [{'description': '1: a'}, {'description': '2: b'}]\n"
        "\n"
        "\n"
        "def apply_site(asset_file, site):\n"
        "    number = int(site['description'].split(':')[0])\n"
        "    path = Path(asset_file)\n"
        "    lines = path.read_text(encoding='utf-8').splitlines()\n"
        "    key, value = lines[number - 1].split('=', 1)\n"
        "    lines[number - 1] = key + '=' + str(int(value) + 1)\n"
        "    path.write_text('\\n'.join(lines) + '\\n', encoding='utf-8')\n"
    )


def assembler_source():
    return (
        "BUNDLE = " + repr(BUNDLE) + "\n"
        "\n"
        "\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    result = dict(BUNDLE)\n"
        "    result['component_id'] = component_id\n"
        "    result['criterion_id'] = criterion_id\n"
        "    return result\n"
    )


def probe_source(log_path):
    return (
        "import json\n"
        "\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "\n"
        "\n"
        "class ProbeReport:\n"
        "    def __init__(self):\n"
        "        self.ok = True\n"
        "        self.findings = []\n"
        "\n"
        "    def to_dict(self):\n"
        "        return {'ok': self.ok, 'findings': list(self.findings)}\n"
        "\n"
        "\n"
        "def probe(test_source, criterion_bundle, module_name, **kwargs):\n"
        "    record = {}\n"
        "    for key, value in kwargs.items():\n"
        "        if isinstance(value, (list, tuple)):\n"
        "            record[key] = list(value)\n"
        "        elif value is None or isinstance(value, (str, int, float, bool)):\n"
        "            record[key] = value\n"
        "        else:\n"
        "            record[key] = str(value)\n"
        "    with open(LOG, 'a', encoding='utf-8') as handle:\n"
        "        handle.write(json.dumps(record) + '\\n')\n"
        "    return ProbeReport()\n"
    )


def cached_test_source():
    return (
        "# hotdocs-criterion: sha256:" + bundle_hash() + "\n"
        "import pytest\n"
        "\n"
        "\n"
        "def test_table_asset(asset_runner):\n"
        "    assert asset_runner('data/table.txt')('b', []) == 2\n"
        "    with pytest.raises(KeyError):\n"
        "        asset_runner('data/other.txt')\n"
    )


def build_fixture(repo_root):
    log_path = repo_root / "probe.log"
    write(
        repo_root / "specs" / "components" / "qux" / "component.md",
        "---\n"
        "id: comp-qux\n"
        "title: Qux\n"
        "status: draft\n"
        "owners: [team-a]\n"
        "depends_on: []\n"
        "realizes: [P-QUX]\n"
        "assets: [fake:data/table.txt]\n"
        "---\n"
        "\n"
        "# Qux\n"
        "\n"
        "## Purpose\n"
        "\n"
        "A fixture component reading a table asset.\n",
    )
    write(
        repo_root / "specs" / "product" / "qux.md",
        "---\n"
        "id: P-QUX\n"
        "title: Qux capability\n"
        "status: draft\n"
        "owners: [team-a]\n"
        "---\n"
        "\n"
        "# P-QUX\n"
        "\n"
        "A fixture capability.\n",
    )
    write(
        repo_root / "specs" / "components" / "qux" / "requirements" / "R-QUX-001.md",
        "# R-QUX-001\n\n**R-QUX-001** - The table asset maps b to 2.\n",
    )
    write(
        repo_root / "specs" / "components" / "qux" / "interface" / "library.md",
        "# Library\n\nQux has no callables.\n",
    )
    write(
        repo_root / "specs" / "components" / "qux" / "acceptance" / "AC-QUX-001.md",
        "# AC-QUX-001\n"
        "\n"
        "Covers: R-QUX-001\n"
        "Kind: generated-test\n"
        "\n"
        "```gherkin\n"
        "Given the table asset\n"
        "When it is read\n"
        "Then b is 2\n"
        "```\n",
    )
    write(repo_root / "specs" / "glossary.md", "# Glossary\n\nGlossary text.\n")
    write(repo_root / "specs" / "architecture" / "asset-kind-fake.md", "# Fake asset kind\n\nA fake kind.\n")
    write(repo_root / "gen" / "qux" / "qux.py", "")
    write(repo_root / "gen" / "qux" / "data" / "table.txt", "a=1\nb=2\n")
    write(repo_root / "gen" / "kind-fake" / "kind_fake.py", kind_fake_source())
    write(
        repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        assembler_source(),
    )
    write(repo_root / "gen" / "test-probe" / "test_probe.py", probe_source(log_path))
    write(
        repo_root / "verification" / "qux" / "generated-test" / "test_ac_qux_001.py",
        cached_test_source(),
    )
    return log_path


def criterion_entry(report):
    criteria = field(report, "criteria")
    matches = [c for c in criteria if field(c, "id") == CRITERION_ID]
    assert len(matches) == 1, criteria
    return matches[0]


def test_asset_criterion_passes(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_fixture(repo_root)

    report = verifier_orchestrator.verify("comp-qux", repo_root)

    entry = criterion_entry(report)
    assert field(entry, "result") == "pass", entry


def test_probe_calls_receive_declared_assets(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = build_fixture(repo_root)

    verifier_orchestrator.verify("comp-qux", repo_root)

    assert log_path.is_file(), "the test-probe stand-in was never called"
    lines = [line for line in log_path.read_text(encoding="utf-8").splitlines() if line.strip()]
    assert lines, "the test-probe stand-in was never called"
    for line in lines:
        record = json.loads(line)
        assert "assets" in record, record
        assert list(record["assets"]) == ["data/table.txt"], record