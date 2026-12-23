# hotdocs-criterion: sha256:c5f62c0aeb2f37fa746b3f69673b03200fbcf22887724b30f6ef6d4dc8be5a77
import importlib.util
import sys
from pathlib import Path

import verifier_orchestrator


CRITERION_ID = "AC-QUX-001"
REQUIREMENT_ID = "R-QUX-001"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def fake_kind_source(provision_ok):
    if provision_ok:
        provision_value = (
            "{'ok': True, 'reason': '', 'versions': {'fake': '1.0'}, "
            "'lockfile_sha256': None}"
        )
    else:
        provision_value = (
            "{'ok': False, 'reason': " + repr("fake needs fakeprog >= 2")
            + ", 'versions': {}, 'lockfile_sha256': None}"
        )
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
        "    return " + provision_value + "\n"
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
        "    lines = Path(asset_file).read_text().splitlines()\n"
        "    index = int(site['description'].split(':')[0]) - 1\n"
        "    key, value = lines[index].split('=')\n"
        "    lines[index] = key + '=' + str(int(value) + 1)\n"
        "    Path(asset_file).write_text('\\n'.join(lines) + '\\n')\n"
    )


def assembler_source():
    return (
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    return {\n"
        "        'component_id': component_id,\n"
        "        'criterion_id': criterion_id,\n"
        "        'covers': " + repr(REQUIREMENT_ID) + ",\n"
        "        'criterion_text': 'Given a table When read Then a is 1',\n"
        "        'requirement_text': 'R-QUX-001 reads the table.',\n"
        "        'interface': 'Library: nothing.',\n"
        "        'glossary': '',\n"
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
        "\n"
        "    def to_dict(self):\n"
        "        return {'ok': self.ok, 'findings': list(self.findings)}\n"
        "\n"
        "\n"
        "def probe(test_source, criterion_bundle, module_name, **kwargs):\n"
        "    return _Report()\n"
    )


def build_fixture(repo_root, asset_decl, plant_fake_kind):
    write(
        repo_root / "specs" / "components" / "qux" / "component.md",
        "---\n"
        "id: comp-qux\n"
        "title: Qux\n"
        "status: draft\n"
        "owners: [qux-team]\n"
        "depends_on: []\n"
        "realizes: [P-QUX]\n"
        "assets: [" + asset_decl + "]\n"
        "---\n"
        "\n"
        "# Qux\n"
        "\n"
        "Reads a table.\n",
    )
    write(
        repo_root / "specs" / "product" / "qux.md",
        "---\n"
        "id: P-QUX\n"
        "title: Qux capability\n"
        "status: draft\n"
        "owners: [qux-team]\n"
        "---\n"
        "\n"
        "# Qux capability\n"
        "\n"
        "Qux reads a table.\n",
    )
    write(
        repo_root / "specs" / "components" / "qux" / "requirements" / (REQUIREMENT_ID + ".md"),
        "# " + REQUIREMENT_ID + "\n"
        "\n"
        "**" + REQUIREMENT_ID + "** — Qux MUST read its table.\n",
    )
    write(
        repo_root / "specs" / "components" / "qux" / "interface" / "library.md",
        "# Library\n"
        "\n"
        "Qux exposes no callables; its table is an asset.\n",
    )
    write(
        repo_root / "specs" / "components" / "qux" / "acceptance" / (CRITERION_ID + ".md"),
        "# " + CRITERION_ID + "\n"
        "\n"
        "Covers: " + REQUIREMENT_ID + "\n"
        "Kind: generated-test\n"
        "\n"
        "```gherkin\n"
        "Given the table asset data/table.txt\n"
        "When the entry a is read\n"
        "Then it is 1\n"
        "```\n",
    )
    write(repo_root / "gen" / "qux" / "qux.py", "")
    write(repo_root / "gen" / "qux" / "data" / "table.txt", "a=1\nb=2\n")
    if plant_fake_kind:
        write(
            repo_root / "specs" / "architecture" / "asset-kind-fake.md",
            "# Asset kind: fake\n\nA fake kind for tests.\n",
        )
        write(repo_root / "gen" / "kind-fake" / "kind_fake.py", fake_kind_source(False))
    write(
        repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        assembler_source(),
    )
    write(repo_root / "gen" / "test-probe" / "test_probe.py", probe_source())


def make_test_author(log_path):
    content = (
        "def test_a_is_one(asset_runner):\n"
        "    run = asset_runner('data/table.txt')\n"
        "    assert run('a', []) == 1\n"
    )

    def test_author(bundle):
        with open(log_path, "a", encoding="utf-8") as handle:
            handle.write("called\n")
        return {
            "model": "stand-in",
            "seed": 0,
            "prompt_version": "v1",
            "cache_hit": False,
            "model_call_error": None,
            "file": {"path": "test_ac_qux_001.py", "content": content},
        }

    return test_author


def find_criterion(report, criterion_id):
    criteria = field(report, "criteria")
    matches = [c for c in criteria if field(c, "id") == criterion_id]
    assert len(matches) == 1, criteria
    return matches[0]


def test_unprovisioned_fake_kind_fails_criterion_with_environment_origin(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_fixture(repo_root, "fake:data/table.txt", plant_fake_kind=True)
    assert not (repo_root / "verification" / "qux" / "generated-test" / "test_ac_qux_001.py").exists()

    log_path = tmp_path / "test_author.log"
    report = verifier_orchestrator.verify("comp-qux", repo_root, test_author=make_test_author(log_path))

    calls = log_path.read_text(encoding="utf-8").splitlines() if log_path.exists() else []
    assert calls == []

    criterion = find_criterion(report, CRITERION_ID)
    assert field(criterion, "result") == "fail"
    assert field(criterion, "failure_origin") == "environment"
    assert field(field(criterion, "failure_detail"), "message") == "fake needs fakeprog >= 2"
    assert field(report, "mutation_score") is None
    assert field(report, "overall") == "fail"


def test_unknown_asset_kind_fails_criterion_with_environment_origin(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_fixture(repo_root, "nokind:data/table.txt", plant_fake_kind=False)
    assert not (repo_root / "gen" / "kind-nokind").exists()

    log_path = tmp_path / "test_author.log"
    report = verifier_orchestrator.verify("comp-qux", repo_root, test_author=make_test_author(log_path))

    criterion = find_criterion(report, CRITERION_ID)
    assert field(field(criterion, "failure_detail"), "message") == "unknown asset kind: nokind"
    assert field(criterion, "failure_origin") == "environment"