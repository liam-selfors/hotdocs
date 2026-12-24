# hotdocs-criterion: sha256:ac2b603ae324cc28af0de702e01f0d62dab67f1c8fef7778d929cbae4a4e2568
import json
from pathlib import Path

import verifier_orchestrator


CRITERION_ID = "AC-QUX-001"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def component_md(assets_line):
    return (
        "---\n"
        "id: comp-qux\n"
        "title: Qux\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "depends_on: []\n"
        "realizes: [P-QUX]\n"
        + assets_line + "\n"
        "---\n"
        "\n"
        "# Qux\n"
        "\n"
        "## Purpose\n"
        "\n"
        "A fixture component reading a table asset.\n"
    )


def assembler_source():
    bundle = {
        "component_id": "comp-qux",
        "covers": "R-QUX-001",
        "criterion_text": "Given a table When read Then a is 1",
        "requirement_text": "R-QUX-001 the table's a is 1.",
        "interface": "# Library\n\nNothing.",
        "glossary": "",
        "dependency_interfaces": {},
        "testing": "",
        "fixtures": {},
    }
    return (
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    bundle = dict(" + repr(bundle) + ")\n"
        "    bundle['component_id'] = component_id\n"
        "    bundle['criterion_id'] = criterion_id\n"
        "    return bundle\n"
    )


def probe_source():
    return (
        "class _Report:\n"
        "    def __init__(self):\n"
        "        self.ok = True\n"
        "        self.findings = []\n"
        "    def to_dict(self):\n"
        "        return dict(ok=self.ok, findings=list(self.findings))\n"
        "\n"
        "def probe(test_source, criterion_bundle, module_name, **kwargs):\n"
        "    return _Report()\n"
    )


def fake_kind_source():
    failing = {
        "ok": False,
        "reason": "fake needs fakeprog >= 2",
        "versions": {},
        "lockfile_sha256": None,
    }
    guidance = {"generator": "Fake generator text.", "test_author": "Fake test text."}
    sites = [{"description": "1: a"}, {"description": "2: b"}]
    return (
        "from pathlib import Path\n"
        "\n"
        "KIND = 'fake'\n"
        "\n"
        "def layout_errors(*args, **kwargs):\n"
        "    return []\n"
        "\n"
        "def surface(*args, **kwargs):\n"
        "    return dict(names=[])\n"
        "\n"
        "def guidance():\n"
        "    return dict(" + repr(guidance) + ")\n"
        "\n"
        "def provision(repo_root):\n"
        "    return dict(" + repr(failing) + ")\n"
        "\n"
        "def asset_runner(asset_file):\n"
        "    def run(entry, args):\n"
        "        for line in Path(asset_file).read_text().splitlines():\n"
        "            if line.startswith(entry + '='):\n"
        "                return int(line[len(entry) + 1:])\n"
        "        raise KeyError(entry)\n"
        "    return run\n"
        "\n"
        "def strength_sites(asset_file):\n"
        "    return list(" + repr(sites) + ")\n"
        "\n"
        "def apply_site(asset_file, site):\n"
        "    path = Path(asset_file)\n"
        "    index = int(site['description'].split(':')[0]) - 1\n"
        "    lines = path.read_text().splitlines()\n"
        "    key, value = lines[index].split('=')\n"
        "    lines[index] = key + '=' + str(int(value) + 1)\n"
        "    path.write_text('\\n'.join(lines) + '\\n')\n"
    )


def build_fixture(repo_root, assets_line, plant_fake_kind):
    comp = repo_root / "specs" / "components" / "qux"
    write(comp / "component.md", component_md(assets_line))
    write(
        comp / "requirements" / "R-QUX-001.md",
        "# R-QUX-001\n\n**R-QUX-001** — The table's entry `a` MUST be 1.\n",
    )
    write(
        comp / "interface" / "library.md",
        "# Library\n\nThe module `qux` defines nothing callable.\n",
    )
    write(
        comp / "acceptance" / "AC-QUX-001.md",
        "# AC-QUX-001\n"
        "\n"
        "Covers: R-QUX-001\n"
        "Kind: generated-test\n"
        "\n"
        "```gherkin\n"
        "Given the declared table asset\n"
        "When its runner reads entry a\n"
        "Then the value is 1\n"
        "```\n",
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
        "A fixture capability.\n",
    )
    write(repo_root / "specs" / "glossary.md", "# Glossary\n")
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
        write(repo_root / "gen" / "kind-fake" / "kind_fake.py", fake_kind_source())


def make_test_author(log_path):
    def test_author_stand_in(bundle):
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
                "content": "def test_ok():\n    assert True\n",
            },
        }

    return test_author_stand_in


def find_criterion(report):
    criteria = field(report, "criteria")
    matches = [c for c in criteria if field(c, "id") == CRITERION_ID]
    assert len(matches) == 1, criteria
    return matches[0]


def logged_calls(log_path):
    if not Path(log_path).exists():
        return []
    return [line for line in Path(log_path).read_text().splitlines() if line]


def test_unprovisioned_fake_kind_fails_criterion_as_environment(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_fixture(repo_root, "assets: [fake:data/table.txt]", plant_fake_kind=True)
    log_path = tmp_path / "test_author.log"

    report = verifier_orchestrator.verify(
        "comp-qux", repo_root, test_author=make_test_author(log_path)
    )

    assert logged_calls(log_path) == []
    criterion = find_criterion(report)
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
    build_fixture(repo_root, "assets: [nokind:data/table.txt]", plant_fake_kind=False)
    log_path = tmp_path / "test_author.log"

    report = verifier_orchestrator.verify(
        "comp-qux", repo_root, test_author=make_test_author(log_path)
    )

    criterion = find_criterion(report)
    assert field(criterion, "result") == "fail"
    assert field(criterion, "failure_origin") == "environment"
    detail = field(criterion, "failure_detail")
    assert field(detail, "message") == "unknown asset kind: nokind"
    assert logged_calls(log_path) == []
    assert field(report, "mutation_score") is None
    assert field(report, "overall") == "fail"
    json.dumps(report.to_dict())