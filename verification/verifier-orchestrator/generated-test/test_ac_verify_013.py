# hotdocs-criterion: sha256:76a02eaf09f0ade2eae131d546f972decf9c0d4ff35d93791131111e2c4988a7
import shutil
from pathlib import Path

import verifier_orchestrator


SLUG = "widget-maker"
MODULE = "widget_maker"
COMPONENT_ID = "comp-widget-maker"
CRITERION_ID = "AC-WIDGET-001"
REQUIREMENT_ID = "R-WIDGET-001"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def live_root():
    return (
        Path(verifier_orchestrator.__file__).resolve().parents[1]
        / "spec-bundle-assembler"
    ).resolve().parents[1]


def criterion_text():
    return (
        "# " + CRITERION_ID + "\n"
        "\n"
        "Covers: " + REQUIREMENT_ID + "\n"
        "Kind: compiled\n"
        "\n"
        "```gherkin\n"
        "Given a n is 1\n"
        "When make_thing is invoked with [n]\n"
        "Then foo equals 5\n"
        "```\n"
    )


def requirement_text():
    return (
        "# " + REQUIREMENT_ID + "\n"
        "\n"
        "**" + REQUIREMENT_ID + "** - `make_thing(x)` MUST return a Thing "
        "whose `foo` is 5.\n"
    )


def interface_text():
    return (
        "# Library\n"
        "\n"
        "```\n"
        "make_thing(x) -> Thing\n"
        "```\n"
        "\n"
        "`make_thing` returns an object with attribute `foo`.\n"
    )


def build_fixture(repo_root):
    comp_dir = repo_root / "specs" / "components" / SLUG
    write(
        comp_dir / "component.md",
        "---\n"
        "id: " + COMPONENT_ID + "\n"
        "title: Widget Maker\n"
        "status: draft\n"
        "owners: [fixture-team]\n"
        "depends_on: []\n"
        "realizes: [P-WIDGET]\n"
        "---\n"
        "\n"
        "# Widget Maker\n"
        "\n"
        "## Purpose\n"
        "\n"
        "Makes widgets for a verifier fixture.\n",
    )
    write(comp_dir / "constraints.md", "# Constraints\n\nNone.\n")
    write(comp_dir / "requirements" / (REQUIREMENT_ID + ".md"), requirement_text())
    write(comp_dir / "interface" / "library.md", interface_text())
    write(comp_dir / "acceptance" / (CRITERION_ID + ".md"), criterion_text())

    write(
        repo_root / "specs" / "product" / "widget.md",
        "---\n"
        "id: P-WIDGET\n"
        "title: Widgets\n"
        "status: draft\n"
        "owners: [fixture-team]\n"
        "---\n"
        "\n"
        "# Widgets\n"
        "\n"
        "A capability for the fixture.\n",
    )
    write(repo_root / "specs" / "glossary.md", "# Glossary\n\n- **Widget** - a thing.\n")

    # The generated code under test: result.foo is 3, not 5.
    write(
        repo_root / "gen" / SLUG / (MODULE + ".py"),
        "class Thing:\n"
        "    def __init__(self, foo):\n"
        "        self.foo = foo\n"
        "\n"
        "\n"
        "def make_thing(x):\n"
        "    return Thing(3)\n",
    )

    # spec-bundle-assembler stand-in.
    bundle = {
        "component_id": COMPONENT_ID,
        "criterion_id": CRITERION_ID,
        "covers": REQUIREMENT_ID,
        "criterion_text": criterion_text(),
        "requirement_text": requirement_text(),
        "interface": interface_text(),
        "glossary": "# Glossary",
        "dependency_interfaces": {},
        "testing": "",
    }
    write(
        repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    bundle = dict(" + repr(bundle) + ")\n"
        "    bundle['component_id'] = component_id\n"
        "    bundle['criterion_id'] = criterion_id\n"
        "    return bundle\n",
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

    # The real criterion compiler, copied into repo_root (D339).
    src = live_root() / "pipeline" / "criterion-compiler"
    dst = repo_root / "pipeline" / "criterion-compiler"
    shutil.copytree(src, dst, ignore=shutil.ignore_patterns("__pycache__"))


def test_ac_verify_013(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_fixture(repo_root)

    report = verifier_orchestrator.verify(COMPONENT_ID, repo_root)

    criteria = field(report, "criteria")
    matches = [c for c in criteria if field(c, "id") == CRITERION_ID]
    assert len(matches) == 1, criteria
    entry = matches[0]

    assert field(entry, "kind") == "compiled"
    assert field(entry, "result") == "fail", entry

    detail = field(entry, "failure_detail")
    assert detail is not None, entry

    expected = field(detail, "expected")
    actual = field(detail, "actual")

    assert expected == 5, detail
    assert isinstance(expected, int) and not isinstance(expected, bool), detail
    assert actual == 3, detail
    assert isinstance(actual, int) and not isinstance(actual, bool), detail

    message = field(detail, "message")
    assert isinstance(message, str) and message.strip() != "", detail