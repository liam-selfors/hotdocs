# hotdocs-criterion: sha256:31527c3611e4b00424c3833cefac2941e55ed2e6f2623601f893e4d3c5fbe3ab
import sys
from pathlib import Path

import verifier_orchestrator


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def fake_kind_source(ok):
    if ok:
        provision_body = (
            "    return {'ok': True, 'reason': '', 'versions': {'fake': '1.0'}, "
            "'lockfile_sha256': None}\n"
        )
    else:
        provision_body = (
            "    return {'ok': False, 'reason': "
            + repr("fake needs fakeprog >= 2")
            + ", 'versions': {}, 'lockfile_sha256': None}\n"
        )
    return (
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
        + provision_body
        + "\n"
        "def asset_runner(asset_file):\n"
        "    def run(entry, args):\n"
        "        for line in Path(asset_file).read_text().splitlines():\n"
        "            if line.startswith(entry + '='):\n"
        "                return int(line[len(entry) + 1:])\n"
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
        "    key, value = lines[index].split('=')\n"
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
        "        'criterion_text': 'Given a table When read Then a is 1',\n"
        "        'requirement_text': 'R-QUX-001 text',\n"
        "        'interface': 'Library',\n"
        "        'glossary': 'Glossary',\n"
        "        'dependency_interfaces': {},\n"
        "        'testing': '',\n"
        "        'fixtures': {},\n"
        "    }\n"
    )


def probe_source():
    return (
        "class _Report:\n"
        "    def __init__(self):\n"
        "        self.ok = True\n"
        "        self.findings = []\n"
        "    def to_dict(self):\n"
        "        return {'ok': self.ok, 'findings': list(self.findings)}\n"
        "\n"
        "def probe(test_source, criterion_bundle, module_name, **kwargs):\n"
        "    return _Report()\n"
    )


def build_fixture(repo_root, assets_line, plant_fake_kind):
    write(
        repo_root / "specs" / "glossary.md",
        "# Glossary\n\n- **Table** — a small text table.\n",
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
        "Reads a table.\n",
    )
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
        + assets_line
        + "\n"
        "---\n"
        "\n"
        "# Qux\n"
        "\n"
        "## Purpose\n"
        "\n"
        "Reads a table asset.\n",
    )
    write(comp / "constraints.md", "No constraints.\n")
    write(
        comp / "interface" / "library.md",
        "# Library\n\nThe module `qux` defines no functions; its table is an asset.\n",
    )
    write(
        comp / "requirements" / "R-QUX-001.md",
        "# R-QUX-001\n\n**R-QUX-001** — The table asset MUST map `a` to 1.\n",
    )
    write(
        comp / "acceptance" / "AC-QUX-001.md",
        "# AC-QUX-001\n"
        "\n"
        "Covers: R-QUX-001\n"
        "Kind: generated-test\n"
        "\n"
        "```gherkin\n"
        "Given the table asset data/table.txt\n"
        "When its entry a is run\n"
        "Then the result is 1\n"
        "```\n",
    )
    write(repo_root / "gen" / "qux" / "qux.py", "")
    write(repo_root / "gen" / "qux" / "data" / "table.txt", "a=1\nb=2\n")
    write(
        repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        assembler_source(),
    )
    write(repo_root / "gen" / "test-probe" / "test_probe.py", probe_source())
    if plant_fake_kind:
        write(
            repo_root / "specs" / "architecture" / "asset-kind-fake.md",
            "# Fake asset kind\n\nA kind needing no program.\n",
        )
        write(
            repo_root / "gen" / "kind-fake" / "kind_fake.py",
            fake_kind_source(ok=False),
        )


def recording_author(log_path):
    def author(bundle):
        with open(log_path, "a", encoding="utf-8") as fh:
            fh.write("called\n")
        content = (
            "def test_table(asset_runner):\n"
            "    run = asset_runner('data/table.txt')\n"
            "    assert run('a', []) == 1\n"
        )
        return {
            "model": "stand-in",
            "seed": 0,
            "prompt_version": "v1",
            "cache_hit": False,
            "model_call_error": None,
            "file": {
                "path": "verification/qux/generated-test/test_ac_qux_001.py",
                "content": content,
            },
        }

    return author


def criterion_of(report, criterion_id):
    criteria = field(report, "criteria")
    matches = [c for c in criteria if field(c, "id") == criterion_id]
    assert len(matches) == 1, criteria
    return matches[0]


def test_unprovisioned_fake_kind_fails_criterion_as_environment(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_fixture(repo_root, "assets: [fake:data/table.txt]", plant_fake_kind=True)
    log_path = tmp_path / "author.log"

    report = verifier_orchestrator.verify(
        "comp-qux", repo_root, test_author=recording_author(log_path)
    )

    assert not log_path.exists() or log_path.read_text(encoding="utf-8") == ""
    criterion = criterion_of(report, "AC-QUX-001")
    assert field(criterion, "result") == "fail"
    assert field(criterion, "failure_origin") == "environment"
    detail = field(criterion, "failure_detail")
    assert field(detail, "message") == "fake needs fakeprog >= 2"
    assert field(report, "mutation_score") is None
    assert field(report, "overall") == "fail"
    assert not (repo_root / "verification" / "qux" / "generated-test").exists() or not any(
        (repo_root / "verification" / "qux" / "generated-test").iterdir()
    )


def test_unknown_asset_kind_fails_criterion_as_environment(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_fixture(repo_root, "assets: [nokind:data/table.txt]", plant_fake_kind=False)
    log_path = tmp_path / "author.log"

    report = verifier_orchestrator.verify(
        "comp-qux", repo_root, test_author=recording_author(log_path)
    )

    criterion = criterion_of(report, "AC-QUX-001")
    assert field(criterion, "result") == "fail"
    detail = field(criterion, "failure_detail")
    assert field(detail, "message") == "unknown asset kind: nokind"
    assert field(criterion, "failure_origin") == "environment"