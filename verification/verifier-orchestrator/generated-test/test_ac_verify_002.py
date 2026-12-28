# hotdocs-criterion: sha256:3e42bfe155ffcfa2479abe6cb05bd55bf5261a62197d86686f80df128e86df33
import hashlib
import json
from pathlib import Path

import verifier_orchestrator


COMPONENT_ID = "comp-widget"
SLUG = "widget"
CRITERION_ID = "AC-WIDGET-001"
REQUIREMENT_ID = "R-WIDGET-001"
CAPABILITY_ID = "P-WIDGET"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def criterion_bundle():
    return {
        "component_id": COMPONENT_ID,
        "criterion_id": CRITERION_ID,
        "covers": REQUIREMENT_ID,
        "criterion_text": "Given a widget\nWhen the test runs\nThen a marker is written",
        "requirement_text": "**R-WIDGET-001** - The widget MUST leave a marker.",
        "interface": "# Library\n\nThis component has no callables.",
        "glossary": "# Glossary",
        "dependency_interfaces": {},
        "testing": "",
        "fixtures": {},
    }


def header_for(bundle):
    keys = ("criterion_text", "requirement_text", "interface", "glossary", "testing")
    payload = json.dumps(
        {k: bundle[k] for k in keys},
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
    )
    digest = hashlib.sha256(payload.encode("utf-8")).hexdigest()
    return "# hotdocs-criterion: sha256:" + digest


def build_fixture(repo_root, marker):
    comp_dir = repo_root / "specs" / "components" / SLUG

    write(
        comp_dir / "component.md",
        "---\n"
        "id: " + COMPONENT_ID + "\n"
        "title: Widget\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "depends_on: []\n"
        "realizes: [" + CAPABILITY_ID + "]\n"
        "---\n"
        "\n"
        "# Widget\n"
        "\n"
        "## Purpose\n"
        "\n"
        "A fixture component that leaves a marker.\n",
    )
    write(
        comp_dir / "requirements" / (REQUIREMENT_ID + ".md"),
        "# " + REQUIREMENT_ID + "\n"
        "\n"
        "**" + REQUIREMENT_ID + "** - The widget MUST leave a marker.\n",
    )
    write(
        comp_dir / "acceptance" / (CRITERION_ID + ".md"),
        "# " + CRITERION_ID + "\n"
        "\n"
        "Covers: " + REQUIREMENT_ID + "\n"
        "Kind: generated-test\n"
        "\n"
        "```gherkin\n"
        "Given a widget\n"
        "When the test runs\n"
        "Then a marker is written\n"
        "```\n",
    )
    write(
        comp_dir / "interface" / "library.md",
        "# Library\n\nThis component has no callables.\n",
    )
    write(comp_dir / "constraints.md", "No constraints.\n")
    write(
        repo_root / "specs" / "product" / (CAPABILITY_ID + ".md"),
        "---\n"
        "id: " + CAPABILITY_ID + "\n"
        "title: Widget capability\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "---\n"
        "\n"
        "# Widget capability\n",
    )
    write(repo_root / "specs" / "glossary.md", "# Glossary\n")

    # Code under test: empty module, the test imports nothing from it.
    write(repo_root / "gen" / SLUG / "widget.py", "")

    bundle = criterion_bundle()

    # spec-bundle-assembler stand-in.
    write(
        repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        "class PreconditionFailure(Exception):\n"
        "    pass\n"
        "\n"
        "\n"
        "BUNDLE = " + repr(bundle) + "\n"
        "\n"
        "\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    result = dict(BUNDLE)\n"
        "    result['component_id'] = component_id\n"
        "    result['criterion_id'] = criterion_id\n"
        "    return result\n",
    )

    # test-probe stand-in: always ok, no findings.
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

    # Current cached test, with the correct header, writing a marker.
    cached = (
        repo_root
        / "verification"
        / SLUG
        / "generated-test"
        / "test_ac_widget_001.py"
    )
    write(
        cached,
        header_for(bundle) + "\n"
        "from pathlib import Path\n"
        "\n"
        "MARKER = Path(" + repr(str(marker)) + ")\n"
        "\n"
        "\n"
        "def test_leaves_marker():\n"
        "    try:\n"
        "        MARKER.parent.mkdir(parents=True, exist_ok=True)\n"
        "        with open(MARKER, 'a') as handle:\n"
        "            handle.write('ran\\n')\n"
        "    except OSError:\n"
        "        pass\n",
    )
    return cached


def test_cached_generated_test_runs_and_passes(tmp_path):
    repo_root = tmp_path.resolve() / "repo"
    repo_root.mkdir()
    marker = repo_root / "marker" / "ran.txt"

    build_fixture(repo_root, marker)
    assert not marker.exists()

    report = verifier_orchestrator.verify(COMPONENT_ID, repo_root)

    assert marker.exists(), "the cached test did not run: no marker file"

    criteria = field(report, "criteria")
    matching = [c for c in criteria if field(c, "id") == CRITERION_ID]
    assert len(matching) == 1, criteria
    entry = matching[0]
    assert field(entry, "result") == "pass", entry