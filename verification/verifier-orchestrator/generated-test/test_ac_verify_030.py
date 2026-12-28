# hotdocs-criterion: sha256:164619dac7f0a7bfac8accb15c3eeae7cb2b9f03d3f07ffcc04225df7c55513c
import json
from pathlib import Path

import verifier_orchestrator


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def assembler_source():
    return (
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    return {\n"
        "        'component_id': component_id,\n"
        "        'criterion_id': criterion_id,\n"
        "        'covers': 'R-QUX-001',\n"
        "        'criterion_text': 'Given a table When it is read Then a is 1',\n"
        "        'requirement_text': 'Qux MUST read the table.',\n"
        "        'interface': 'Qux interface.',\n"
        "        'glossary': 'Glossary.',\n"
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


def fake_kind_source():
    return (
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
        "    return {'ok': False, 'reason': 'fake needs fakeprog >= 2', 'versions': {}, 'lockfile_sha256': None}\n"
        "\n"
        "def asset_runner(asset_file):\n"
        "    from pathlib import Path\n"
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
        "    from pathlib import Path\n"
        "    p = Path(asset_file)\n"
        "    lines = p.read_text().splitlines()\n"
        "    idx = int(site['description'].split(':')[0]) - 1\n"
        "    key, num = lines[idx].split('=')\n"
        "    lines[idx] = key + '=' + str(int(num) + 1)\n"
        "    p.write_text('\\n'.join(lines) + '\\n')\n"
    )


def build_fixture(repo_root, assets_line, plant_fake_kind):
    repo_root = Path(repo_root)
    write(
        repo_root / "specs" / "components" / "qux" / "component.md",
        "---\n"
        "id: comp-qux\n"
        "title: Qux\n"
        "status: draft\n"
        "owners: [team]\n"
        "realizes: [P-QUX]\n"
        "assets: " + assets_line + "\n"
        "---\n"
        "\n"
        "# Qux\n"
        "\n"
        "Qux reads a table.\n",
    )
    write(
        repo_root / "specs" / "components" / "qux" / "requirements" / "R-QUX-001.md",
        "# R-QUX-001\n\n**R-QUX-001** — Qux MUST read the table.\n",
    )
    write(
        repo_root / "specs" / "components" / "qux" / "acceptance" / "AC-QUX-001.md",
        "# AC-QUX-001\n"
        "\n"
        "Covers: R-QUX-001\n"
        "Kind: generated-test\n"
        "\n"
        "```gherkin\n"
        "Given the declared table\n"
        "When it is read\n"
        "Then entry a is 1\n"
        "```\n",
    )
    write(
        repo_root / "specs" / "components" / "qux" / "interface" / "library.md",
        "# Library\n\nQux has no callable interface.\n",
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
        "# P-QUX\n"
        "\n"
        "Qux capability.\n",
    )
    write(repo_root / "specs" / "glossary.md", "# Glossary\n\n- **Qux** — a table reader.\n")
    write(repo_root / "gen" / "qux" / "qux.py", "")
    write(repo_root / "gen" / "qux" / "data" / "table.txt", "a=1\nb=2\n")
    write(
        repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        assembler_source(),
    )
    write(repo_root / "gen" / "test-probe" / "test_probe.py", probe_source())
    if plant_fake_kind:
        write(repo_root / "specs" / "architecture" / "asset-kind-fake.md", "# Fake kind\n\nA fake kind.\n")
        write(repo_root / "gen" / "kind-fake" / "kind_fake.py", fake_kind_source())
    return repo_root


def recording_test_author(log_path):
    log_path = Path(log_path)

    def test_author(bundle):
        with open(log_path, "a", encoding="utf-8") as fh:
            fh.write("called\n")
        return {
            "model": "stand-in",
            "seed": 0,
            "prompt_version": "v1",
            "cache_hit": False,
            "model_call_error": None,
            "file": {
                "path": "verification/qux/generated-test/test_ac_qux_001.py",
                "content": "def test_ok():\n    assert True\n",
            },
        }

    return test_author


def criterion_entry(report, criterion_id):
    criteria = field(report, "criteria")
    matches = [c for c in criteria if field(c, "id") == criterion_id]
    assert len(matches) == 1, criteria
    return matches[0]


def test_unprovisioned_fake_kind_fails_criterion_without_authoring(tmp_path):
    repo_root = build_fixture(tmp_path / "repo", "[fake:data/table.txt]", True)
    log_path = tmp_path / "author.log"
    test_author = recording_test_author(log_path)

    report = verifier_orchestrator.verify("comp-qux", repo_root, test_author=test_author)

    calls = log_path.read_text(encoding="utf-8").splitlines() if log_path.exists() else []
    assert calls == []

    c = criterion_entry(report, "AC-QUX-001")
    assert field(c, "result") == "fail"
    assert field(c, "failure_origin") == "environment"
    assert field(field(c, "failure_detail"), "message") == "fake needs fakeprog >= 2"
    assert field(report, "mutation_score") is None
    assert field(report, "overall") == "fail"


def test_unknown_asset_kind_fails_criterion_as_environment(tmp_path):
    repo_root = build_fixture(tmp_path / "repo", "[nokind:data/table.txt]", False)
    assert not (repo_root / "gen" / "kind-nokind").exists()
    log_path = tmp_path / "author.log"
    test_author = recording_test_author(log_path)

    report = verifier_orchestrator.verify("comp-qux", repo_root, test_author=test_author)

    c = criterion_entry(report, "AC-QUX-001")
    assert field(c, "result") == "fail"
    assert field(field(c, "failure_detail"), "message") == "unknown asset kind: nokind"
    assert field(c, "failure_origin") == "environment"