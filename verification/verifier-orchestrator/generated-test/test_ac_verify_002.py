# hotdocs-criterion: sha256:12d68e4eb65612c487e291b6825a333d64050e34635ac121587ff3c082cff63d
import hashlib
import json
from pathlib import Path

import verifier_orchestrator


COMPONENT_ID = "comp-widget"
SLUG = "widget"
CRITERION_ID = "AC-WIDGET-001"
REQUIREMENT_ID = "R-WIDGET-001"
CAPABILITY_ID = "P-WIDGET"

BUNDLE_TEXT = {
    "criterion_text": "Given a widget\nWhen it is checked\nThen it writes a marker",
    "requirement_text": "R-WIDGET-001: the widget writes a marker when checked.",
    "interface": "# Library\n\nNothing callable is declared here.",
    "glossary": "# Glossary\n\nNo terms.",
    "testing": "",
}


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def header_line():
    payload = json.dumps(
        {k: BUNDLE_TEXT[k] for k in ("criterion_text", "requirement_text", "interface", "glossary", "testing")},
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
    )
    digest = hashlib.sha256(payload.encode("utf-8")).hexdigest()
    return "# hotdocs-criterion: sha256:" + digest


def assembler_source():
    return (
        "BUNDLE = " + repr(BUNDLE_TEXT) + "\n"
        "\n"
        "\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    bundle = dict(BUNDLE)\n"
        "    bundle['component_id'] = component_id\n"
        "    bundle['criterion_id'] = criterion_id\n"
        "    bundle['covers'] = " + repr(REQUIREMENT_ID) + "\n"
        "    bundle['dependency_interfaces'] = {}\n"
        "    return bundle\n"
    )


def probe_source():
    return (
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


def cached_test_source(marker_path):
    return (
        header_line() + "\n"
        "from pathlib import Path\n"
        "\n"
        "\n"
        "def test_writes_marker():\n"
        "    Path(" + repr(str(marker_path)) + ").write_text('ran\\n', encoding='utf-8')\n"
        "    assert True\n"
    )


def build_fixture(repo_root):
    comp_dir = repo_root / "specs" / "components" / SLUG
    write(
        comp_dir / "component.md",
        "---\n"
        "id: " + COMPONENT_ID + "\n"
        "title: Widget\n"
        "status: draft\n"
        "owners: [team-widget]\n"
        "depends_on: []\n"
        "realizes: [" + CAPABILITY_ID + "]\n"
        "---\n"
        "\n"
        "# Widget\n"
        "\n"
        "## Purpose\n"
        "\n"
        "A fixture widget.\n",
    )
    write(
        comp_dir / "requirements" / (REQUIREMENT_ID + ".md"),
        "# " + REQUIREMENT_ID + "\n"
        "\n"
        "**" + REQUIREMENT_ID + "** — The widget MUST write a marker when checked.\n",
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
        "When it is checked\n"
        "Then it writes a marker\n"
        "```\n",
    )
    write(
        comp_dir / "interface" / "library.md",
        "# Library\n\nNothing callable is declared here.\n",
    )
    write(comp_dir / "constraints.md", "# Constraints\n\nNone.\n")
    write(
        repo_root / "specs" / "product" / (CAPABILITY_ID + ".md"),
        "---\n"
        "id: " + CAPABILITY_ID + "\n"
        "title: Widget capability\n"
        "status: draft\n"
        "owners: [team-widget]\n"
        "---\n"
        "\n"
        "# Widget capability\n"
        "\n"
        "The widget writes markers.\n",
    )
    write(repo_root / "specs" / "glossary.md", "# Glossary\n\nNo terms.\n")

    write(repo_root / "gen" / SLUG / "widget.py", "")
    write(repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py", assembler_source())
    write(repo_root / "gen" / "test-probe" / "test_probe.py", probe_source())

    marker = repo_root / "marker.txt"
    write(
        repo_root / "verification" / SLUG / "generated-test" / "test_ac_widget_001.py",
        cached_test_source(marker),
    )
    return marker


def test_cached_generated_test_runs_and_passes(tmp_path):
    repo_root = tmp_path.resolve()
    marker = build_fixture(repo_root)
    assert not marker.exists()

    report = verifier_orchestrator.verify(COMPONENT_ID, repo_root)

    assert marker.exists()

    criteria = field(report, "criteria")
    matching = [c for c in criteria if field(c, "id") == CRITERION_ID]
    assert len(matching) == 1, criteria
    entry = matching[0]
    assert field(entry, "kind") == "generated-test"
    assert field(entry, "result") == "pass", entry