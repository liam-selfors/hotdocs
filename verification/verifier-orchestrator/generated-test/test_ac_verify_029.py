# hotdocs-criterion: sha256:8bed331bfe923c3a6ab4b224c1114e800c0c07a693c27e3ac0255811a43d6848
import hashlib
import json
from pathlib import Path

import verifier_orchestrator


COMPONENT_ID = "comp-qux"
CRITERION_ID = "AC-QUX-001"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


BUNDLE = {
    "component_id": COMPONENT_ID,
    "criterion_id": CRITERION_ID,
    "covers": "R-QUX-001",
    "criterion_text": "Given the table asset\nWhen it is read\nThen b is 2",
    "requirement_text": "**R-QUX-001** - The table MUST map b to 2.",
    "interface": "# Library\n\nThe module qux reads its table asset.",
    "glossary": "# Glossary",
    "dependency_interfaces": {},
    "testing": "",
}


def header_for(bundle):
    payload = json.dumps(
        {k: bundle[k] for k in ("criterion_text", "requirement_text", "interface", "glossary", "testing")},
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
    )
    return "# hotdocs-criterion: sha256:" + hashlib.sha256(payload.encode("utf-8")).hexdigest()


KIND_FAKE_SOURCE = (
    "from pathlib import Path\n"
    "\n"
    "KIND = 'fake'\n"
    "\n"
    "def layout_errors(*args, **kwargs):\n"
    "    return []\n"
    "\n"
    "def surface(*args, **kwargs):\n"
    "    return {'names': []}\n"
    "\n"
    "def guidance():\n"
    "    return {'generator': 'Fake generator text.', 'test_author': 'Fake test text.'}\n"
    "\n"
    "def provision(repo_root):\n"
    "    return {'ok': True, 'reason': '', 'versions': {'fake': '1.0'}, 'lockfile_sha256': None}\n"
    "\n"
    "def asset_runner(asset_file):\n"
    "    def run(entry, args):\n"
    "        for line in Path(asset_file).read_text().splitlines():\n"
    "            key, _, value = line.partition('=')\n"
    "            if key == entry:\n"
    "                return int(value)\n"
    "        raise KeyError(entry)\n"
    "    return run\n"
    "\n"
    "def strength_sites(asset_file):\n"
    "    return [{'description': '1: a'}, {'description': '2: b'}]\n"
    "\n"
    "def apply_site(asset_file, site):\n"
    "    path = Path(asset_file)\n"
    "    lines = path.read_text().splitlines()\n"
    "    index = int(site['description'].split(':')[0]) - 1\n"
    "    key, _, value = lines[index].partition('=')\n"
    "    lines[index] = key + '=' + str(int(value) + 1)\n"
    "    path.write_text('\\n'.join(lines) + '\\n')\n"
)


CACHED_TEST_BODY = (
    "import pytest\n"
    "\n"
    "\n"
    "def test_table_asset(asset_runner):\n"
    "    run = asset_runner('data/table.txt')\n"
    "    assert run('b', []) == 2\n"
    "    with pytest.raises(KeyError):\n"
    "        asset_runner('data/other.txt')\n"
)


def assembler_source():
    return (
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    return dict(" + repr(BUNDLE) + ")\n"
    )


def probe_source(log_path):
    return (
        "import json\n"
        "\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "\n"
        "class _Report:\n"
        "    def __init__(self):\n"
        "        self.ok = True\n"
        "        self.findings = []\n"
        "\n"
        "    def to_dict(self):\n"
        "        return {'ok': True, 'findings': []}\n"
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


def author_source_free_stand_in(log_path):
    def test_author_stand_in(bundle):
        with open(log_path, "a") as handle:
            handle.write("called\n")
        return {
            "model": "stand-in",
            "seed": 0,
            "prompt_version": "v0",
            "cache_hit": False,
            "model_call_error": {"category": "model", "message": "stand-in does not author"},
            "file": None,
        }

    return test_author_stand_in


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def build_fixture(repo_root, probe_log):
    write(
        repo_root / "specs" / "components" / "qux" / "component.md",
        "---\n"
        "id: comp-qux\n"
        "title: Qux\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "realizes: [P-QUX]\n"
        "assets: [fake:data/table.txt]\n"
        "---\n"
        "\n"
        "# Qux\n"
        "\n"
        "Reads a table asset.\n",
    )
    write(
        repo_root / "specs" / "components" / "qux" / "requirements" / "R-QUX-001.md",
        "# R-QUX-001\n\n**R-QUX-001** - The table MUST map b to 2.\n",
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
    write(
        repo_root / "specs" / "components" / "qux" / "interface" / "library.md",
        "# Library\n\nThe module qux reads its table asset.\n",
    )
    write(
        repo_root / "specs" / "product" / "qux.md",
        "---\n"
        "id: P-QUX\n"
        "title: Qux capability\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "---\n"
        "\n"
        "# P-QUX\n"
        "\n"
        "Qux reads a table.\n",
    )
    write(repo_root / "specs" / "glossary.md", "# Glossary\n")
    write(repo_root / "specs" / "architecture" / "asset-kind-fake.md", "# Fake asset kind\n\nAny text.\n")
    write(repo_root / "gen" / "kind-fake" / "kind_fake.py", KIND_FAKE_SOURCE)
    write(repo_root / "gen" / "qux" / "qux.py", "")
    write(repo_root / "gen" / "qux" / "data" / "table.txt", "a=1\nb=2\n")
    write(
        repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        assembler_source(),
    )
    write(repo_root / "gen" / "test-probe" / "test_probe.py", probe_source(probe_log))
    write(
        repo_root / "verification" / "qux" / "generated-test" / "test_ac_qux_001.py",
        header_for(BUNDLE) + "\n" + CACHED_TEST_BODY,
    )


def run_verify(tmp_path):
    repo_root = (tmp_path / "repo").resolve()
    repo_root.mkdir()
    logs = (tmp_path / "logs").resolve()
    logs.mkdir()
    probe_log = logs / "probe.log"
    author_log = logs / "author.log"
    build_fixture(repo_root, probe_log)
    report = verifier_orchestrator.verify(
        COMPONENT_ID, repo_root, test_author=author_source_free_stand_in(author_log)
    )
    return report, probe_log


def criterion_entry(report):
    criteria = field(report, "criteria")
    matches = [c for c in criteria if field(c, "id") == CRITERION_ID]
    assert len(matches) == 1, criteria
    return matches[0]


def test_cached_asset_test_passes(tmp_path):
    report, _ = run_verify(tmp_path)
    entry = criterion_entry(report)
    assert field(entry, "result") == "pass", entry


def test_every_probe_call_receives_declared_assets(tmp_path):
    report, probe_log = run_verify(tmp_path)
    assert probe_log.is_file(), "test-probe stand-in was never called"
    lines = [line for line in probe_log.read_text().splitlines() if line.strip()]
    assert len(lines) >= 1
    for line in lines:
        record = json.loads(line)
        assert "assets" in record, record
        assert list(record["assets"]) == ["data/table.txt"], record