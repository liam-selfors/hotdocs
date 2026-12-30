# hotdocs-criterion: sha256:a48b900e1a85c39257d62f003e73559ae9ec4ecefa97ce4e43413408689dd98c
"""AC-VERIFY-014: two repo_roots holding a component of the same slug but
different code, verified in turn in one process, each get results that
reflect their own code (R-VERIFY-013: modules cached by (repo_root, name))."""

import shutil
from pathlib import Path

import verifier_orchestrator


SLUG = "dup-slug"
COMPONENT_ID = "comp-" + SLUG
MODULE_NAME = "dup_slug"
CRITERION_ID = "AC-DUP-001"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def live_root():
    vo_file = Path(verifier_orchestrator.__file__).resolve()
    return (vo_file.parents[1] / "spec-bundle-assembler").resolve().parents[1]


def copy_compiler(repo_root):
    src = live_root() / "pipeline" / "criterion-compiler"
    assert src.is_dir(), "real criterion-compiler not found at " + str(src)
    shutil.copytree(
        src,
        repo_root / "pipeline" / "criterion-compiler",
        ignore=shutil.ignore_patterns("__pycache__", "*.pyc"),
    )


CRITERION_TEXT = (
    "# " + CRITERION_ID + "\n"
    "\n"
    "Covers: R-DUP-001\n"
    "Kind: compiled\n"
    "\n"
    "```gherkin\n"
    "Given a seed is 3\n"
    "When widget_value is invoked with [seed]\n"
    "Then value equals 4\n"
    "```\n"
)

REQUIREMENT_TEXT = (
    "# R-DUP-001\n"
    "\n"
    "**R-DUP-001** \u2014 `widget_value(x)` MUST return an object whose\n"
    "`value` is `x` plus one; `widget_extra(z)` MUST return `z`.\n"
)

INTERFACE_TEXT = (
    "# Library\n"
    "\n"
    "```\n"
    "widget_value(x)\n"
    "widget_extra(z)\n"
    "```\n"
    "\n"
    "`widget_value` returns an object with attribute `value`.\n"
)


def assembler_source():
    bundle = {
        "component_id": COMPONENT_ID,
        "criterion_id": CRITERION_ID,
        "covers": "R-DUP-001",
        "criterion_text": CRITERION_TEXT,
        "requirement_text": REQUIREMENT_TEXT,
        "interface": INTERFACE_TEXT,
        "glossary": "Glossary.",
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


PROBE_SOURCE = (
    "class _Report:\n"
    "    def __init__(self):\n"
    "        self.ok = True\n"
    "        self.findings = []\n"
    "\n"
    "    def to_dict(self):\n"
    "        return {'ok': True, 'findings': []}\n"
    "\n"
    "\n"
    "def probe(test_source, criterion_bundle, module_name, **kwargs):\n"
    "    return _Report()\n"
)


def code_source(increment, with_extra):
    src = (
        "class Outcome:\n"
        "    def __init__(self, value):\n"
        "        self.value = value\n"
        "\n"
        "\n"
        "def widget_value(x):\n"
        "    return Outcome(x + " + repr(increment) + ")\n"
    )
    if with_extra:
        src += (
            "\n"
            "\n"
            "def widget_extra(z):\n"
            "    return z\n"
        )
    return src


def build_fixture(repo_root, increment, with_extra):
    repo_root.mkdir(parents=True, exist_ok=True)
    comp = repo_root / "specs" / "components" / SLUG
    write(
        comp / "component.md",
        "---\n"
        "id: " + COMPONENT_ID + "\n"
        "title: Dup Slug\n"
        "status: draft\n"
        "owners: [test-team]\n"
        "depends_on: []\n"
        "realizes: [P-DUP]\n"
        "---\n"
        "\n"
        "# Dup Slug\n"
        "\n"
        "## Purpose\n"
        "\n"
        "A fixture component for AC-VERIFY-014.\n",
    )
    write(comp / "requirements" / "R-DUP-001.md", REQUIREMENT_TEXT)
    write(comp / "interface" / "library.md", INTERFACE_TEXT)
    write(comp / "constraints.md", "No constraints.\n")
    write(comp / "acceptance" / (CRITERION_ID + ".md"), CRITERION_TEXT)
    write(
        repo_root / "specs" / "product" / "dup.md",
        "---\n"
        "id: P-DUP\n"
        "title: Dup capability\n"
        "status: draft\n"
        "owners: [test-team]\n"
        "---\n"
        "\n"
        "# Dup capability\n"
        "\n"
        "A capability the fixture component realizes.\n",
    )
    write(repo_root / "specs" / "glossary.md", "# Glossary\n\nGlossary.\n")

    write(repo_root / "gen" / SLUG / (MODULE_NAME + ".py"),
          code_source(increment, with_extra))
    write(repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
          assembler_source())
    write(repo_root / "gen" / "test-probe" / "test_probe.py", PROBE_SOURCE)
    copy_compiler(repo_root)


def criterion_result(report):
    criteria = field(report, "criteria")
    matches = [c for c in criteria if field(c, "id") == CRITERION_ID]
    assert len(matches) == 1, criteria
    return field(matches[0], "result")


def check_a(report):
    assert field(report, "interface_drift") is False, field(report, "interface_drift_findings")
    assert list(field(report, "interface_drift_findings")) == []
    assert criterion_result(report) == "pass", field(report, "criteria")


def check_b(report):
    assert field(report, "interface_drift") is True
    findings = list(field(report, "interface_drift_findings"))
    assert findings, findings
    assert any("widget_extra" in f for f in findings), findings
    assert criterion_result(report) == "fail", field(report, "criteria")


def test_same_slug_in_two_repo_roots_never_shares_modules(tmp_path):
    root_a = tmp_path / "root_a"
    root_b = tmp_path / "root_b"
    # A: widget_value(3).value == 4 and every documented callable exists.
    build_fixture(root_a, 1, True)
    # B: same slug, widget_value(3).value == 103, widget_extra missing.
    build_fixture(root_b, 100, False)

    report_a1 = verifier_orchestrator.verify(COMPONENT_ID, root_a, mutate=False)
    check_a(report_a1)

    report_b = verifier_orchestrator.verify(COMPONENT_ID, root_b, mutate=False)
    check_b(report_b)

    report_a2 = verifier_orchestrator.verify(COMPONENT_ID, root_a, mutate=False)
    check_a(report_a2)