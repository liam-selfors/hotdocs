# hotdocs-criterion: sha256:823cf47834a2134806a367ebac667fe2b6d38e9474fac0d3bab5ce7acf8faa57
import hashlib
import json
from pathlib import Path

import verifier_orchestrator


COMPONENT_ID = "comp-widget"
SLUG = "widget"
CRITERION_ID = "AC-WIDGET-001"
REQUIREMENT_ID = "R-WIDGET-001"
TEST_FILENAME = "test_ac_widget_001.py"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def bundle_dict():
    return {
        "component_id": COMPONENT_ID,
        "criterion_id": CRITERION_ID,
        "covers": REQUIREMENT_ID,
        "criterion_text": "Given a widget\nWhen bar is invoked with 3\nThen it returns 3",
        "requirement_text": "R-WIDGET-001 bar returns its input unchanged.",
        "interface": "bar(x) returns x.",
        "glossary": "Widget glossary.",
        "dependency_interfaces": {},
        "testing": "",
    }


def header_for(bundle):
    keys = ("criterion_text", "requirement_text", "interface", "glossary", "testing")
    payload = json.dumps(
        {k: bundle[k] for k in keys},
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
    ).encode("utf-8")
    return "# hotdocs-criterion: sha256:" + hashlib.sha256(payload).hexdigest()


def build_fixture(repo_root, marker, assembler_log, probe_log):
    write(
        repo_root / "specs" / "glossary.md",
        "# Glossary\n\n- **Widget** - a fixture thing.\n",
    )
    write(
        repo_root / "specs" / "product" / "widget.md",
        "---\n"
        "id: P-WIDGET\n"
        "title: Widget capability\n"
        "status: draft\n"
        "owners: [fixture-team]\n"
        "---\n\n"
        "# Widget capability\n\nA fixture capability.\n",
    )
    comp = repo_root / "specs" / "components" / SLUG
    write(
        comp / "component.md",
        "---\n"
        "id: comp-widget\n"
        "title: Widget\n"
        "status: draft\n"
        "owners: [fixture-team]\n"
        "depends_on: []\n"
        "realizes: [P-WIDGET]\n"
        "---\n\n"
        "# Widget\n\n## Purpose\n\nA fixture component.\n",
    )
    write(
        comp / "requirements" / (REQUIREMENT_ID + ".md"),
        "# R-WIDGET-001\n\n"
        "**R-WIDGET-001** - `bar(x)` MUST return `x` unchanged.\n",
    )
    write(
        comp / "interface" / "library.md",
        "# Library\n\n```\nbar(x)\n```\n\n`bar` returns its argument.\n",
    )
    write(
        comp / "acceptance" / (CRITERION_ID + ".md"),
        "# AC-WIDGET-001\n\n"
        "Covers: R-WIDGET-001\n"
        "Kind: generated-test\n\n"
        "```gherkin\n"
        "Given a widget\n"
        "When bar is invoked with 3\n"
        "Then it returns 3\n"
        "```\n",
    )
    write(repo_root / "gen" / SLUG / "widget.py", "def bar(x):\n    return x\n")

    bundle = bundle_dict()
    write(
        repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        "from pathlib import Path\n"
        "\n"
        "BUNDLE = " + repr(bundle) + "\n"
        "LOG = " + repr(str(assembler_log)) + "\n"
        "\n"
        "class PreconditionFailure(Exception):\n"
        "    pass\n"
        "\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(str(component_id) + ' ' + str(criterion_id) + '\\n')\n"
        "    result = dict(BUNDLE)\n"
        "    result['dependency_interfaces'] = dict(BUNDLE['dependency_interfaces'])\n"
        "    return result\n",
    )
    write(
        repo_root / "gen" / "test-probe" / "test_probe.py",
        "LOG = " + repr(str(probe_log)) + "\n"
        "\n"
        "class ProbeReport:\n"
        "    def __init__(self):\n"
        "        self.ok = True\n"
        "        self.findings = []\n"
        "\n"
        "    def to_dict(self):\n"
        "        return {'ok': self.ok, 'findings': list(self.findings)}\n"
        "\n"
        "def probe(test_source, criterion_bundle, module_name, **kwargs):\n"
        "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write('probe\\n')\n"
        "    return ProbeReport()\n",
    )

    cached = (
        header_for(bundle) + "\n"
        "from pathlib import Path\n"
        "\n"
        "\n"
        "def test_writes_marker():\n"
        "    Path(" + repr(str(marker)) + ").write_text('ran\\n', encoding='utf-8')\n"
        "    assert True\n"
    )
    write(
        repo_root / "verification" / SLUG / "generated-test" / TEST_FILENAME,
        cached,
    )


def test_cached_generated_test_runs_and_passes(tmp_path):
    repo_root = (tmp_path / "repo").resolve()
    repo_root.mkdir()
    marker = repo_root / "marker.txt"
    assembler_log = tmp_path / "assembler.log"
    probe_log = tmp_path / "probe.log"
    build_fixture(repo_root, marker, assembler_log, probe_log)

    assert not marker.exists()

    report = verifier_orchestrator.verify(COMPONENT_ID, repo_root, test_author=None)

    assert marker.exists()

    criteria = field(report, "criteria")
    matches = [c for c in criteria if field(c, "id") == CRITERION_ID]
    assert len(matches) == 1
    entry = matches[0]
    assert field(entry, "result") == "pass"