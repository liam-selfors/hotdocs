# hotdocs-criterion: sha256:64009523041a16f7d907050e71832cbe6ee243203c107037f90e409f747710fc
import hashlib
import json
from pathlib import Path

import verifier_orchestrator


COMPONENT_ID = "comp-qux"
SLUG = "qux"
CRITERION_ID = "AC-QUX-001"
TEST_FILENAME = "test_ac_qux_001.py"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def bundle_values():
    return {
        "component_id": COMPONENT_ID,
        "criterion_id": CRITERION_ID,
        "covers": "R-QUX-001",
        "criterion_text": "Given a qux module\nWhen its test runs\nThen it passes",
        "requirement_text": "**R-QUX-001** - The qux module MUST exist.",
        "interface": "# Library\n\nNothing documented.",
        "glossary": "# Glossary\n\nNothing here.",
        "dependency_interfaces": {},
        "testing": "",
        "fixtures": {},
    }


def header_for(bundle):
    payload = json.dumps(
        {k: bundle[k] for k in ("criterion_text", "requirement_text", "interface", "glossary", "testing")},
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
    )
    return "# hotdocs-criterion: sha256:" + hashlib.sha256(payload.encode("utf-8")).hexdigest()


def build_fixture(repo_root, marker):
    comp = repo_root / "specs" / "components" / SLUG
    write(
        comp / "component.md",
        "---\n"
        "id: comp-qux\n"
        "title: Qux\n"
        "status: draft\n"
        "owners: [team]\n"
        "depends_on: []\n"
        "realizes: [P-QUX]\n"
        "---\n"
        "\n"
        "# Qux\n"
        "\n"
        "## Purpose\n"
        "\n"
        "A fixture component.\n",
    )
    write(
        comp / "requirements" / "R-QUX-001.md",
        "# R-QUX-001\n\n**R-QUX-001** - The qux module MUST exist.\n",
    )
    write(
        comp / "acceptance" / "AC-QUX-001.md",
        "# AC-QUX-001\n"
        "\n"
        "Covers: R-QUX-001\n"
        "Kind: generated-test\n"
        "\n"
        "```gherkin\n"
        "Given a qux module\n"
        "When its test runs\n"
        "Then it passes\n"
        "```\n",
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
        "# Qux capability\n",
    )
    write(repo_root / "gen" / SLUG / "qux.py", "")

    bundle = bundle_values()
    write(
        repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        "BUNDLE = " + repr(bundle) + "\n"
        "\n"
        "\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    result = dict(BUNDLE)\n"
        "    result['component_id'] = component_id\n"
        "    result['criterion_id'] = criterion_id\n"
        "    return result\n",
    )
    write(
        repo_root / "gen" / "test-probe" / "test_probe.py",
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
        "    return ProbeReport()\n",
    )

    cached = (
        header_for(bundle) + "\n"
        "from pathlib import Path\n"
        "\n"
        "MARKER = Path(" + repr(str(marker)) + ")\n"
        "\n"
        "\n"
        "def test_writes_marker():\n"
        "    try:\n"
        "        MARKER.write_text('ran\\n')\n"
        "    except OSError:\n"
        "        pass\n"
        "    assert True\n"
    )
    write(repo_root / "verification" / SLUG / "generated-test" / TEST_FILENAME, cached)


def test_current_cached_test_runs_and_passes(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    marker = (repo_root / "marker.txt").resolve()
    repo_root = repo_root.resolve()
    build_fixture(repo_root, marker)

    assert not marker.exists()

    report = verifier_orchestrator.verify(COMPONENT_ID, repo_root)

    assert marker.exists()
    criteria = field(report, "criteria")
    matching = [c for c in criteria if field(c, "id") == CRITERION_ID]
    assert len(matching) == 1, criteria
    assert field(matching[0], "result") == "pass", matching[0]