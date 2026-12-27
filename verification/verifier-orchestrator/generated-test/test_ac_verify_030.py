# hotdocs-criterion: sha256:d74b4c2d9cfcd0b1fd8bdd25cd7a300d400d6e4c45afb4bd2fee7c27a7f64283
import json
from pathlib import Path

import verifier_orchestrator


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


ASSEMBLER_SOURCE = (
    "class PreconditionFailure(Exception):\n"
    "    pass\n"
    "\n"
    "\n"
    "def assemble_criterion(component_id, criterion_id, repo_root):\n"
    "    return {\n"
    "        'component_id': component_id,\n"
    "        'criterion_id': criterion_id,\n"
    "        'covers': 'R-QUX-001',\n"
    "        'criterion_text': 'Given a table When read Then a is 1',\n"
    "        'requirement_text': 'R-QUX-001 the table MUST map a to 1',\n"
    "        'interface': 'qux interface',\n"
    "        'glossary': 'glossary',\n"
    "        'dependency_interfaces': {},\n"
    "        'testing': '',\n"
    "        'fixtures': {},\n"
    "    }\n"
)

PROBE_SOURCE = (
    "class _Report:\n"
    "    def __init__(self):\n"
    "        self.ok = True\n"
    "        self.findings = []\n"
    "\n"
    "    def to_dict(self):\n"
    "        return {'ok': self.ok, 'findings': list(self.findings)}\n"
    "\n"
    "\n"
    "def probe(test_source, criterion_bundle, module_name, **kwargs):\n"
    "    return _Report()\n"
)

FAKE_KIND_SOURCE = (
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
    "    return {'ok': False, 'reason': 'fake needs fakeprog >= 2', 'versions': {}, 'lockfile_sha256': None}\n"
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
    "    key, _, number = lines[index].partition('=')\n"
    "    lines[index] = key + '=' + str(int(number) + 1)\n"
    "    path.write_text('\\n'.join(lines) + '\\n')\n"
)

PASSING_TEST = (
    "def test_table(asset_runner):\n"
    "    run = asset_runner('data/table.txt')\n"
    "    assert run('a', []) == 1\n"
)


def build_fixture(repo_root, asset_decl, plant_fake):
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
    write(
        repo_root / "specs" / "components" / "qux" / "component.md",
        "---\n"
        "id: comp-qux\n"
        "title: Qux\n"
        "status: draft\n"
        "owners: [team]\n"
        "depends_on: []\n"
        "realizes: [P-QUX]\n"
        "assets: [" + asset_decl + "]\n"
        "---\n"
        "\n"
        "# Qux\n"
        "\n"
        "## Purpose\n"
        "\n"
        "Reads a table.\n",
    )
    write(
        repo_root / "specs" / "components" / "qux" / "requirements" / "R-QUX-001.md",
        "# R-QUX-001\n"
        "\n"
        "**R-QUX-001** - The table MUST map a to 1.\n",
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
        "When entry a is read\n"
        "Then it is 1\n"
        "```\n",
    )
    write(
        repo_root / "specs" / "components" / "qux" / "interface" / "library.md",
        "# Library\n"
        "\n"
        "The table asset data/table.txt maps names to integers.\n",
    )
    write(repo_root / "specs" / "glossary.md", "# Glossary\n\n- **Table** - a file.\n")
    write(repo_root / "gen" / "qux" / "qux.py", "")
    write(repo_root / "gen" / "qux" / "data" / "table.txt", "a=1\nb=2\n")
    write(
        repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        ASSEMBLER_SOURCE,
    )
    write(repo_root / "gen" / "test-probe" / "test_probe.py", PROBE_SOURCE)
    if plant_fake:
        write(
            repo_root / "specs" / "architecture" / "asset-kind-fake.md",
            "# Fake asset kind\n\nA kind for tests.\n",
        )
        write(repo_root / "gen" / "kind-fake" / "kind_fake.py", FAKE_KIND_SOURCE)


def recording_author(log_path):
    def test_author(bundle):
        with open(log_path, "a", encoding="utf-8") as handle:
            handle.write("called\n")
        return {
            "model": "stand-in",
            "seed": 0,
            "prompt_version": "v1",
            "cache_hit": False,
            "model_call_error": None,
            "file": {
                "path": "verification/qux/generated-test/test_ac_qux_001.py",
                "content": PASSING_TEST,
            },
        }

    return test_author


def calls(log_path):
    if not Path(log_path).exists():
        return 0
    return len([l for l in Path(log_path).read_text().splitlines() if l.strip()])


def find_criterion(report, criterion_id):
    for c in field(report, "criteria"):
        if field(c, "id") == criterion_id:
            return c
    raise AssertionError("no criterion " + criterion_id)


def test_unprovisioned_fake_asset_fails_criterion_as_environment(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_fixture(repo_root, "fake:data/table.txt", plant_fake=True)
    log_path = tmp_path / "author.log"

    report = verifier_orchestrator.verify(
        "comp-qux", repo_root, test_author=recording_author(log_path)
    )

    assert calls(log_path) == 0
    criterion = find_criterion(report, "AC-QUX-001")
    assert field(criterion, "result") == "fail"
    assert field(criterion, "failure_origin") == "environment"
    detail = field(criterion, "failure_detail")
    assert field(detail, "message") == "fake needs fakeprog >= 2"
    assert field(report, "mutation_score") is None
    assert field(report, "overall") == "fail"
    assert not (repo_root / "verification" / "qux" / "generated-test" / "test_ac_qux_001.py").exists()


def test_unknown_asset_kind_fails_criterion_as_environment(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_fixture(repo_root, "nokind:data/table.txt", plant_fake=False)
    log_path = tmp_path / "author.log"

    report = verifier_orchestrator.verify(
        "comp-qux", repo_root, test_author=recording_author(log_path)
    )

    criterion = find_criterion(report, "AC-QUX-001")
    assert field(criterion, "result") == "fail"
    assert field(criterion, "failure_origin") == "environment"
    detail = field(criterion, "failure_detail")
    assert field(detail, "message") == "unknown asset kind: nokind"