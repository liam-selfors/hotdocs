# hotdocs-criterion: sha256:51e8450b5563fc4b5f7ad4541e839b128bd4ecd24dc04e5e3071f053c36ba177
"""AC-VERIFY-010: a generated-test criterion with no cached test and no
test_author configured is recorded as fail (failure_origin "test"), never
skipped, and the overall verdict is fail."""

import json
from pathlib import Path

import verifier_orchestrator


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


CRITERION_TEXT = (
    "Given a widget input of 1\n"
    "When make_widget is called with it\n"
    "Then the result is 2\n"
)
REQUIREMENT_TEXT = "**R-WIDGET-001** — `make_widget(x)` MUST return `x + 1`."
INTERFACE_TEXT = "# Library\n\n```\nmake_widget(x)\n```"


def build_fixture(repo_root):
    write(
        repo_root / "specs" / "glossary.md",
        "# Glossary\n\n- **Widget** — a thing under test.\n",
    )
    write(
        repo_root / "specs" / "product" / "widget.md",
        "---\n"
        "id: P-WIDGET\n"
        "title: Widget capability\n"
        "status: draft\n"
        "owners: [team]\n"
        "---\n"
        "# Widget capability\n\n"
        "Users can make widgets.\n",
    )
    comp = repo_root / "specs" / "components" / "widget"
    write(
        comp / "component.md",
        "---\n"
        "id: comp-widget\n"
        "title: Widget\n"
        "status: draft\n"
        "owners: [team]\n"
        "depends_on: []\n"
        "realizes: [P-WIDGET]\n"
        "---\n"
        "# Widget\n\n"
        "## Purpose\n\n"
        "Makes widgets.\n",
    )
    write(comp / "requirements" / "R-WIDGET-001.md",
          "# R-WIDGET-001\n\n" + REQUIREMENT_TEXT + "\n")
    write(comp / "interface" / "library.md", INTERFACE_TEXT + "\n")
    write(
        comp / "acceptance" / "AC-WIDGET-001.md",
        "# AC-WIDGET-001\n\n"
        "Covers: R-WIDGET-001\n"
        "Kind: generated-test\n\n"
        "```gherkin\n" + CRITERION_TEXT + "```\n",
    )
    write(
        repo_root / "gen" / "widget" / "widget.py",
        "def make_widget(x):\n    return x + 1\n",
    )

    log = repo_root / "calls.log"

    # spec-bundle-assembler stand-in
    bundle = {
        "component_id": "comp-widget",
        "criterion_id": "AC-WIDGET-001",
        "covers": "R-WIDGET-001",
        "criterion_text": CRITERION_TEXT,
        "requirement_text": REQUIREMENT_TEXT,
        "interface": INTERFACE_TEXT,
        "glossary": "- **Widget** — a thing under test.",
        "dependency_interfaces": {},
        "testing": "",
        "fixtures": {},
    }
    write(
        repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        "import json\n"
        "\n"
        "_BUNDLE = json.loads(" + repr(json.dumps(bundle)) + ")\n"
        "\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    with open(" + repr(str(log)) + ", 'a') as fh:\n"
        "        fh.write('assemble ' + str(criterion_id) + '\\n')\n"
        "    out = dict(_BUNDLE)\n"
        "    out['component_id'] = component_id\n"
        "    out['criterion_id'] = criterion_id\n"
        "    return out\n",
    )

    # test-probe stand-in: always ok, no findings
    write(
        repo_root / "gen" / "test-probe" / "test_probe.py",
        "class _Report:\n"
        "    def __init__(self):\n"
        "        self.ok = True\n"
        "        self.findings = []\n"
        "    def to_dict(self):\n"
        "        return {'ok': self.ok, 'findings': list(self.findings)}\n"
        "\n"
        "def probe(test_source, criterion_bundle, module_name, **kwargs):\n"
        "    with open(" + repr(str(log)) + ", 'a') as fh:\n"
        "        fh.write('probe\\n')\n"
        "    return _Report()\n",
    )


def test_generated_test_without_cache_or_author_fails(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_fixture(repo_root)

    cached = repo_root / "verification" / "widget" / "generated-test" / "test_ac_widget_001.py"
    assert not cached.exists()

    report = verifier_orchestrator.verify("comp-widget", repo_root, judge=None, test_author=None)

    criteria = field(report, "criteria")
    matching = [c for c in criteria if field(c, "id") == "AC-WIDGET-001"]
    assert len(matching) == 1, criteria
    entry = matching[0]

    assert field(entry, "kind") == "generated-test"
    assert field(entry, "result") != "skipped"
    assert field(entry, "result") == "fail"
    assert field(entry, "failure_origin") == "test"
    assert "test_authoring" not in entry if isinstance(entry, dict) else True

    assert field(report, "overall") == "fail"

    as_dict = report.to_dict()
    json_entry = [c for c in as_dict["criteria"] if c["id"] == "AC-WIDGET-001"][0]
    assert json_entry["result"] == "fail"
    assert json_entry["failure_origin"] == "test"
    assert as_dict["overall"] == "fail"

    # no test file was conjured up under verification/
    assert not cached.exists()