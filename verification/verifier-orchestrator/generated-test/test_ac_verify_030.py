# hotdocs-criterion: sha256:e8bbe989e7edc70f08f83696f1b6b4309cea220ad9b5b376983d9c31d76e518d
"""AC-VERIFY-030: an unprovisioned run environment fails every
generated-test criterion with failure_origin "environment", never calls
test_author, and leaves mutation_score null (R-VERIFY-020)."""

import json
from pathlib import Path

import verifier_orchestrator


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


FAKE_ADAPTER_SOURCE = (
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
    "    return " + repr({"names": []}) + "\n"
    "\n"
    "\n"
    "def guidance(*args, **kwargs):\n"
    "    return " + repr({"generator": "Fake generator text.", "test_author": "Fake test text."}) + "\n"
    "\n"
    "\n"
    "def provision(repo_root):\n"
    "    return " + repr({
        "ok": False,
        "reason": "fake needs fakeprog >= 2",
        "versions": {},
        "lockfile_sha256": None,
    }) + "\n"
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
    "    return [" + repr({"description": "1: a"}) + ", " + repr({"description": "2: b"}) + "]\n"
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


def assembler_source():
    bundle = {
        "component_id": "comp-qux",
        "criterion_id": "AC-QUX-001",
        "covers": "R-QUX-001",
        "criterion_text": "Given a table\nWhen it is read\nThen a is 1",
        "requirement_text": "R-QUX-001 qux reads its table.",
        "interface": "# Library\n\n```\nqux_read(entry)\n```\n",
        "glossary": "",
        "dependency_interfaces": {},
        "testing": "",
    }
    return (
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    bundle = dict(" + repr(bundle) + ")\n"
        "    bundle['component_id'] = component_id\n"
        "    bundle['criterion_id'] = criterion_id\n"
        "    return bundle\n"
    )


PROBE_SOURCE = (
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
    "    return ProbeReport()\n"
)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def build_fixture(repo_root, asset_decl, plant_fake_kind):
    specs = repo_root / "specs"
    write(
        specs / "glossary.md",
        "# Glossary\n\n- **Qux** — the fixture component.\n",
    )
    write(
        specs / "product" / "qux.md",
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
    comp = specs / "components" / "qux"
    write(
        comp / "component.md",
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
        "## Purpose\n"
        "\n"
        "Reads a table asset.\n",
    )
    write(
        comp / "requirements" / "R-QUX-001.md",
        "# R-QUX-001\n\n**R-QUX-001** — qux MUST read entry `a` of its table as 1.\n",
    )
    write(
        comp / "interface" / "library.md",
        "# Library\n\n```\nqux_read(entry)\n```\n",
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
        "When entry a is read\n"
        "Then the value is 1\n"
        "```\n",
    )
    write(specs / "architecture" / "asset-kind-fake.md", "# Fake asset kind\n\nNeeds no program.\n")

    gen = repo_root / "gen"
    write(gen / "qux" / "qux.py", "")
    write(gen / "qux" / "data" / "table.txt", "a=1\nb=2\n")
    if plant_fake_kind:
        write(gen / "kind-fake" / "kind_fake.py", FAKE_ADAPTER_SOURCE)
    write(gen / "spec-bundle-assembler" / "spec_bundle_assembler.py", assembler_source())
    write(gen / "test-probe" / "test_probe.py", PROBE_SOURCE)


def recording_test_author(log_path):
    def test_author(bundle):
        with open(log_path, "a") as handle:
            handle.write("called\n")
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


def find_criterion(report, criterion_id):
    entries = [c for c in field(report, "criteria") if field(c, "id") == criterion_id]
    assert len(entries) == 1, field(report, "criteria")
    return entries[0]


def test_unprovisioned_fake_kind_fails_criterion_without_authoring(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_fixture(repo_root, "fake:data/table.txt", plant_fake_kind=True)
    log_path = tmp_path / "test_author.log"

    report = verifier_orchestrator.verify(
        "comp-qux", repo_root, test_author=recording_test_author(log_path)
    )

    calls = log_path.read_text().splitlines() if log_path.exists() else []
    assert calls == [], "test_author was called " + str(len(calls)) + " time(s)"

    criterion = find_criterion(report, "AC-QUX-001")
    assert field(criterion, "result") == "fail"
    assert field(criterion, "failure_origin") == "environment"
    detail = field(criterion, "failure_detail")
    assert field(detail, "message") == "fake needs fakeprog >= 2"

    assert field(report, "mutation_score") is None
    assert field(report, "overall") == "fail"

    # The JSON form agrees.
    as_dict = report.to_dict()
    json.dumps(as_dict)
    assert as_dict["mutation_score"] is None
    assert as_dict["overall"] == "fail"


def test_unknown_asset_kind_fails_criterion_with_environment_origin(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_fixture(repo_root, "nokind:data/table.txt", plant_fake_kind=False)
    assert not (repo_root / "gen" / "kind-nokind").exists()
    log_path = tmp_path / "test_author.log"

    report = verifier_orchestrator.verify(
        "comp-qux", repo_root, test_author=recording_test_author(log_path)
    )

    criterion = find_criterion(report, "AC-QUX-001")
    assert field(criterion, "result") == "fail"
    assert field(criterion, "failure_origin") == "environment"
    detail = field(criterion, "failure_detail")
    assert field(detail, "message") == "unknown asset kind: nokind"