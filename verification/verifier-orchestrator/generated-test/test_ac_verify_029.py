# hotdocs-criterion: sha256:3fda2b718a65447487af7afecce5569dc4a49fd3e1c6de3a5e55aac879055479
import hashlib
import json
from pathlib import Path

import verifier_orchestrator


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


BUNDLE_TEXT = {
    "criterion_text": "Given a table\nWhen it is read\nThen b is 2",
    "requirement_text": "R-QUX-001 - the table holds b=2.",
    "interface": "# Library\n\nNothing callable.",
    "glossary": "# Glossary",
    "testing": "",
}


CACHED_BODY = (
    "import pytest\n"
    "\n"
    "\n"
    "def test_table(asset_runner):\n"
    "    assert asset_runner(\"data/table.txt\")(\"b\", []) == 2\n"
    "    with pytest.raises(KeyError):\n"
    "        asset_runner(\"data/other.txt\")\n"
)


def header_line():
    payload = json.dumps(
        {k: BUNDLE_TEXT[k] for k in ("criterion_text", "requirement_text", "interface", "glossary", "testing")},
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
    )
    return "# hotdocs-criterion: sha256:" + hashlib.sha256(payload.encode("utf-8")).hexdigest()


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def build_fixture(repo_root):
    probe_log = repo_root / "probe_calls.log"
    author_log = repo_root / "author_calls.log"

    write(repo_root / "specs" / "glossary.md", "# Glossary\n")
    write(
        repo_root / "specs" / "product" / "qux.md",
        "---\n"
        "id: P-QUX\n"
        "title: Qux capability\n"
        "status: draft\n"
        "owners: [team]\n"
        "---\n"
        "\n"
        "# Qux capability\n",
    )
    comp = repo_root / "specs" / "components" / "qux"
    write(
        comp / "component.md",
        "---\n"
        "id: comp-qux\n"
        "title: Qux\n"
        "status: draft\n"
        "owners: [team]\n"
        "sealed: false\n"
        "realizes: [P-QUX]\n"
        "depends_on: []\n"
        "assets: [fake:data/table.txt]\n"
        "---\n"
        "\n"
        "# Qux\n"
        "\n"
        "## Purpose\n"
        "\n"
        "Holds a table.\n",
    )
    write(comp / "requirements" / "R-QUX-001.md",
          "# R-QUX-001\n\n**R-QUX-001** - the table holds b=2.\n")
    write(comp / "interface" / "library.md", "# Library\n\nNothing callable.\n")
    write(
        comp / "acceptance" / "AC-QUX-001.md",
        "# AC-QUX-001\n"
        "\n"
        "Covers: R-QUX-001\n"
        "Kind: generated-test\n"
        "\n"
        "```gherkin\n"
        "Given a table\n"
        "When it is read\n"
        "Then b is 2\n"
        "```\n",
    )

    write(repo_root / "gen" / "qux" / "qux.py", "")
    write(repo_root / "gen" / "qux" / "data" / "table.txt", "a=1\nb=2\n")

    write(repo_root / "specs" / "architecture" / "asset-kind-fake.md", "# Fake kind\n\nA fake kind.\n")
    write(
        repo_root / "gen" / "kind-fake" / "kind_fake.py",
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
        "    p = Path(asset_file)\n"
        "    lines = p.read_text().splitlines()\n"
        "    n = int(site['description'].split(':')[0]) - 1\n"
        "    key, value = lines[n].split('=')\n"
        "    lines[n] = key + '=' + str(int(value) + 1)\n"
        "    p.write_text('\\n'.join(lines) + '\\n')\n",
    )

    bundle_src = (
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    return {\n"
        "        'component_id': component_id,\n"
        "        'criterion_id': criterion_id,\n"
        "        'covers': 'R-QUX-001',\n"
        "        'criterion_text': " + repr(BUNDLE_TEXT["criterion_text"]) + ",\n"
        "        'requirement_text': " + repr(BUNDLE_TEXT["requirement_text"]) + ",\n"
        "        'interface': " + repr(BUNDLE_TEXT["interface"]) + ",\n"
        "        'glossary': " + repr(BUNDLE_TEXT["glossary"]) + ",\n"
        "        'dependency_interfaces': {},\n"
        "        'testing': " + repr(BUNDLE_TEXT["testing"]) + ",\n"
        "        'fixtures': {},\n"
        "    }\n"
    )
    write(repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py", bundle_src)

    probe_src = (
        "import json\n"
        "\n"
        "LOG = " + repr(str(probe_log)) + "\n"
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
        "    assets = kwargs.get('assets', None)\n"
        "    record = {'has_assets': 'assets' in kwargs,\n"
        "              'assets': list(assets) if assets is not None else None}\n"
        "    with open(LOG, 'a') as f:\n"
        "        f.write(json.dumps(record) + '\\n')\n"
        "    return ProbeReport()\n"
    )
    write(repo_root / "gen" / "test-probe" / "test_probe.py", probe_src)

    write(
        repo_root / "verification" / "qux" / "generated-test" / "test_ac_qux_001.py",
        header_line() + "\n" + CACHED_BODY,
    )

    def test_author(bundle):
        with open(author_log, "a") as f:
            f.write("called\n")
        return {
            "model": "fake-model",
            "seed": 0,
            "prompt_version": "v1",
            "cache_hit": False,
            "model_call_error": None,
            "file": {"path": "verification/qux/generated-test/test_ac_qux_001.py",
                     "content": CACHED_BODY},
        }

    return probe_log, test_author


def criterion(report, cid):
    entries = [c for c in field(report, "criteria") if field(c, "id") == cid]
    assert len(entries) == 1, field(report, "criteria")
    return entries[0]


def test_asset_criterion_passes(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    _, test_author = build_fixture(repo_root)
    report = verifier_orchestrator.verify("comp-qux", repo_root, test_author=test_author)
    c = criterion(report, "AC-QUX-001")
    assert field(c, "result") == "pass", c


def test_probe_calls_receive_declared_assets(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    probe_log, test_author = build_fixture(repo_root)
    verifier_orchestrator.verify("comp-qux", repo_root, test_author=test_author)
    assert probe_log.is_file(), "test-probe stand-in was never called"
    lines = [l for l in probe_log.read_text().splitlines() if l.strip()]
    assert lines, "test-probe stand-in was never called"
    for line in lines:
        record = json.loads(line)
        assert record["has_assets"] is True, record
        assert record["assets"] == ["data/table.txt"], record