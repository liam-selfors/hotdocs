# hotdocs-criterion: sha256:31c1714866e282cdc31542ef04aa5faec5d3a0f6ebbb3daf783d9c857c61e0b9
import shutil
from pathlib import Path

import verifier_orchestrator


SLUG = "widget"
COMPONENT_ID = "comp-widget"
CRITERION_ID = "AC-WIDGET-001"

INTERFACE_TEXT = (
    "# Library\n"
    "\n"
    "```\n"
    "compute(n: int) -> object\n"
    "describe() -> str\n"
    "```\n"
)

CRITERION_TEXT = (
    "# AC-WIDGET-001\n"
    "\n"
    "Covers: R-WIDGET-001\n"
    "Kind: compiled\n"
    "\n"
    "```gherkin\n"
    "Given a count is 3\n"
    "When compute is invoked with {\"n\": count}\n"
    "Then total equals 4\n"
    "```\n"
)

REQUIREMENT_TEXT = (
    "# R-WIDGET-001\n"
    "\n"
    "**R-WIDGET-001** — `compute(n)` MUST return an object whose `total`\n"
    "  is `n + 1`.\n"
)

# Repo A: compute is correct (compiled criterion passes) but `describe`,
# declared in the interface, is missing (interface drift).
CODE_A = (
    "class _Box:\n"
    "    def __init__(self, total):\n"
    "        self.total = total\n"
    "\n"
    "\n"
    "def compute(n):\n"
    "    return _Box(n + 1)\n"
)

# Repo B: every declared function exists (no drift) but compute is wrong
# (compiled criterion fails).
CODE_B = (
    "class _Box:\n"
    "    def __init__(self, total):\n"
    "        self.total = total\n"
    "\n"
    "\n"
    "def compute(n):\n"
    "    return _Box(n + 2)\n"
    "\n"
    "\n"
    "def describe():\n"
    "    return \"widget\"\n"
)


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def assembler_source():
    base = {
        "covers": "R-WIDGET-001",
        "criterion_text": CRITERION_TEXT,
        "requirement_text": REQUIREMENT_TEXT,
        "interface": INTERFACE_TEXT,
        "glossary": "",
        "dependency_interfaces": {},
        "testing": "",
    }
    return (
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    bundle = " + repr(base) + "\n"
        "    bundle['component_id'] = component_id\n"
        "    bundle['criterion_id'] = criterion_id\n"
        "    return bundle\n"
    )


def copy_real_compiler(repo_root):
    live = (
        Path(verifier_orchestrator.__file__).resolve().parents[1]
        / "spec-bundle-assembler"
    ).resolve().parents[1]
    src = live / "pipeline" / "criterion-compiler"
    dst = repo_root / "pipeline" / "criterion-compiler"
    shutil.copytree(
        src, dst, ignore=shutil.ignore_patterns("__pycache__", "*.pyc")
    )


def build_fixture(repo_root, code):
    comp = repo_root / "specs" / "components" / SLUG
    write(
        comp / "component.md",
        "---\n"
        "id: " + COMPONENT_ID + "\n"
        "title: Widget\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "depends_on: []\n"
        "realizes: [P-WIDGET]\n"
        "---\n"
        "\n"
        "# Widget\n"
        "\n"
        "## Purpose\n"
        "\n"
        "Computes widget totals.\n",
    )
    write(comp / "constraints.md", "# Constraints\n\nNone.\n")
    write(comp / "requirements" / "R-WIDGET-001.md", REQUIREMENT_TEXT)
    write(comp / "interface" / "library.md", INTERFACE_TEXT)
    write(comp / "acceptance" / "AC-WIDGET-001.md", CRITERION_TEXT)
    write(
        repo_root / "specs" / "product" / "widget.md",
        "---\n"
        "id: P-WIDGET\n"
        "title: Widget capability\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "---\n"
        "\n"
        "# Widget capability\n"
        "\n"
        "Users can compute widget totals.\n",
    )
    write(repo_root / "specs" / "glossary.md", "# Glossary\n")
    write(repo_root / "gen" / SLUG / "widget.py", code)
    write(
        repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        assembler_source(),
    )
    copy_real_compiler(repo_root)


def criterion_result(report):
    criteria = field(report, "criteria")
    matches = [c for c in criteria if field(c, "id") == CRITERION_ID]
    assert len(matches) == 1, criteria
    entry = matches[0]
    assert field(entry, "kind") == "compiled"
    return field(entry, "result")


def test_same_slug_in_two_repo_roots_never_shares_modules(tmp_path):
    repo_a = tmp_path / "repo_a"
    repo_b = tmp_path / "repo_b"
    build_fixture(repo_a, CODE_A)
    build_fixture(repo_b, CODE_B)

    report_a = verifier_orchestrator.verify(COMPONENT_ID, repo_a)
    assert criterion_result(report_a) == "pass"
    assert field(report_a, "interface_drift") is True

    report_b = verifier_orchestrator.verify(COMPONENT_ID, repo_b)
    assert criterion_result(report_b) == "fail"
    assert field(report_b, "interface_drift") is False

    # And back again: repo A must still see its own code, not repo B's.
    report_a2 = verifier_orchestrator.verify(COMPONENT_ID, repo_a)
    assert criterion_result(report_a2) == "pass"
    assert field(report_a2, "interface_drift") is True