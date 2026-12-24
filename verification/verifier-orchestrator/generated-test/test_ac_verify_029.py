# hotdocs-criterion: sha256:581388cbde91cd7b960f85a394e18a4400c61796d397fc1c90fc00c419d46be4
import hashlib
import json
from pathlib import Path

import verifier_orchestrator


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


CRITERION_TEXT = "Given the table asset\nWhen asset_runner reads b\nThen it returns 2"
REQUIREMENT_TEXT = "**R-QUX-001** - The table asset maps b to 2."
INTERFACE_TEXT = "# Library\n\nQux exposes its table asset."
GLOSSARY_TEXT = "# Glossary"
TESTING_TEXT = ""


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def header_line():
    bundle = {
        "criterion_text": CRITERION_TEXT,
        "requirement_text": REQUIREMENT_TEXT,
        "interface": INTERFACE_TEXT,
        "glossary": GLOSSARY_TEXT,
        "testing": TESTING_TEXT,
    }
    payload = json.dumps(
        {k: bundle[k] for k in ("criterion_text", "requirement_text", "interface", "glossary", "testing")},
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
    )
    return "# hotdocs-criterion: sha256:" + hashlib.sha256(payload.encode("utf-8")).hexdigest()


def fake_adapter_source():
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
        "        for line in Path(asset_file).read_text().splitlines():\n"
        "            if line.startswith(entry + '='):\n"
        "                return int(line[len(entry) + 1:])\n"
        "        raise KeyError(entry)\n"
        "    return run\n"
        "\n"
        "\n"
        "def strength_sites(asset_file):\n"
        "    return [{'description': '1: a'}, {'description': '2: b'}]\n"
        "\n"
        "\n"
        "def apply_site(asset_file, site):\n"
        "    path = Path(asset_file)\n"
        "    lines = path.read_text().splitlines()\n"
        "    index = int(site['description'].split(':')[0]) - 1\n"
        "    key, value = lines[index].split('=', 1)\n"
        "    lines[index] = key + '=' + str(int(value) + 1)\n"
        "    path.write_text('\\n'.join(lines) + '\\n')\n"
    )


def assembler_source():
    return (
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    return {\n"
        "        'component_id': component_id,\n"
        "        'criterion_id': criterion_id,\n"
        "        'covers': 'R-QUX-001',\n"
        "        'criterion_text': " + repr(CRITERION_TEXT) + ",\n"
        "        'requirement_text': " + repr(REQUIREMENT_TEXT) + ",\n"
        "        'interface': " + repr(INTERFACE_TEXT) + ",\n"
        "        'glossary': " + repr(GLOSSARY_TEXT) + ",\n"
        "        'dependency_interfaces': {},\n"
        "        'testing': " + repr(TESTING_TEXT) + ",\n"
        "        'fixtures': {},\n"
        "    }\n"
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
        "        return {'ok': True, 'findings': []}\n"
        "\n"
        "\n"
        "def probe(test_source, criterion_bundle, module_name, **kwargs):\n"
        "    record = {}\n"
        "    for key, value in kwargs.items():\n"
        "        if isinstance(value, (list, tuple)):\n"
        "            value = list(value)\n"
        "        record[key] = value\n"
        "    with open(LOG, 'a') as handle:\n"
        "        handle.write(json.dumps(record, default=str) + '\\n')\n"
        "    return _Report()\n"
    )


def cached_test_source():
    return (
        header_line() + "\n"
        "import pytest\n"
        "\n"
        "\n"
        "def test_table_asset(asset_runner):\n"
        "    assert asset_runner('data/table.txt')('b', []) == 2\n"
        "    with pytest.raises(KeyError):\n"
        "        asset_runner('data/other.txt')\n"
    )


def build_fixture(repo_root):
    log_path = repo_root / "probe_calls.log"
    write(
        repo_root / "specs" / "components" / "qux" / "component.md",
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
        "Qux holds a table asset.\n",
    )
    write(
        repo_root / "specs" / "components" / "qux" / "requirements" / "R-QUX-001.md",
        "# R-QUX-001\n\n" + REQUIREMENT_TEXT + "\n",
    )
    write(
        repo_root / "specs" / "components" / "qux" / "interface" / "library.md",
        INTERFACE_TEXT + "\n",
    )
    write(
        repo_root / "specs" / "components" / "qux" / "acceptance" / "AC-QUX-001.md",
        "# AC-QUX-001\n"
        "\n"
        "Covers: R-QUX-001\n"
        "Kind: generated-test\n"
        "\n"
        "```gherkin\n" + CRITERION_TEXT + "\n```\n",
    )
    write(
        repo_root / "specs" / "product" / "qux.md",
        "---\n"
        "id: P-QUX\n"
        "title: Qux capability\n"
        "status: draft\n"
        "owners: [team]\n"
        "---\n"
        "\n"
        "# Qux capability\n"
        "\n"
        "Qux serves its table.\n",
    )
    write(repo_root / "specs" / "glossary.md", GLOSSARY_TEXT + "\n")
    write(repo_root / "specs" / "architecture" / "asset-kind-fake.md", "# Fake kind\n\nA fake asset kind.\n")
    write(repo_root / "gen" / "kind-fake" / "kind_fake.py", fake_adapter_source())
    write(repo_root / "gen" / "qux" / "qux.py", "")
    write(repo_root / "gen" / "qux" / "data" / "table.txt", "a=1\nb=2\n")
    write(repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py", assembler_source())
    write(repo_root / "gen" / "test-probe" / "test_probe.py", probe_source(log_path))
    write(
        repo_root / "verification" / "qux" / "generated-test" / "test_ac_qux_001.py",
        cached_test_source(),
    )
    return log_path


def criterion_entry(report, criterion_id):
    for entry in field(report, "criteria"):
        if field(entry, "id") == criterion_id:
            return entry
    raise AssertionError("criterion " + criterion_id + " missing from report")


def test_cached_asset_test_passes(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_fixture(repo_root)

    report = verifier_orchestrator.verify("comp-qux", repo_root)

    entry = criterion_entry(report, "AC-QUX-001")
    assert field(entry, "result") == "pass", entry


def test_probe_receives_declared_assets(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = build_fixture(repo_root)

    verifier_orchestrator.verify("comp-qux", repo_root)

    assert log_path.is_file(), "test-probe stand-in was never called"
    calls = [json.loads(line) for line in log_path.read_text().splitlines() if line.strip()]
    assert len(calls) >= 1
    for call in calls:
        assert "assets" in call, call
        assert list(call["assets"]) == ["data/table.txt"], call