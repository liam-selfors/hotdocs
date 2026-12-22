# hotdocs-criterion: sha256:56882611511091ce671bd6767f136af126621ac4909a79bca23925c07a9ae032
import shutil
from pathlib import Path

import verifier_orchestrator


SLUG = "samename"
MODULE = "samename"
COMPONENT_ID = "comp-samename"
CRITERION_ID = "AC-SAMENAME-001"
REQUIREMENT_ID = "R-SAMENAME-001"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


FENCE = "```"

COMPONENT_MD = (
    "---\n"
    "id: " + COMPONENT_ID + "\n"
    "title: Samename\n"
    "status: draft\n"
    "owners: [test-team]\n"
    "depends_on: []\n"
    "realizes: [P-SAMENAME]\n"
    "---\n"
    "\n"
    "# Samename\n"
    "\n"
    "## Purpose\n"
    "\n"
    "A fixture component computing values.\n"
)

CAPABILITY_MD = (
    "---\n"
    "id: P-SAMENAME\n"
    "title: Samename capability\n"
    "status: draft\n"
    "owners: [test-team]\n"
    "---\n"
    "\n"
    "# P-SAMENAME\n"
    "\n"
    "The fixture capability.\n"
)

REQUIREMENT_MD = (
    "# " + REQUIREMENT_ID + "\n"
    "\n"
    "**" + REQUIREMENT_ID + "** — `compute_value(x)` MUST return an object\n"
    "whose `value` is twice `x`.\n"
)

ACCEPTANCE_MD = (
    "# " + CRITERION_ID + "\n"
    "\n"
    "Covers: " + REQUIREMENT_ID + "\n"
    "Kind: compiled\n"
    "\n"
    + FENCE + "gherkin\n"
    "Given a seed is 2\n"
    "When compute_value is invoked with [seed]\n"
    "Then value equals 4\n"
    + FENCE + "\n"
)

LIBRARY_MD = (
    "# Library\n"
    "\n"
    + FENCE + "\n"
    "compute_value(x)\n"
    "other_value(y)\n"
    + FENCE + "\n"
)

CONSTRAINTS_MD = "# Constraints\n\nNone.\n"

GLOSSARY_MD = "# Glossary\n\n- **Widget** — a fixture term.\n"

# Repo A: matches the documented interface and doubles x.
CODE_A = (
    "class _Result:\n"
    "    def __init__(self, value):\n"
    "        self.value = value\n"
    "\n"
    "\n"
    "def compute_value(x):\n"
    "    return _Result(x * 2)\n"
    "\n"
    "\n"
    "def other_value(y):\n"
    "    return _Result(y)\n"
)

# Repo B: same slug and module name, but adds one instead of doubling,
# and lacks the documented other_value.
CODE_B = (
    "class _Result:\n"
    "    def __init__(self, value):\n"
    "        self.value = value\n"
    "\n"
    "\n"
    "def compute_value(x):\n"
    "    return _Result(x + 1)\n"
)

ASSEMBLER_STANDIN = (
    "from pathlib import Path\n"
    "\n"
    "\n"
    "def assemble_criterion(component_id, criterion_id, repo_root):\n"
    "    base = Path(repo_root) / 'specs' / 'components' / " + repr(SLUG) + "\n"
    "    return {\n"
    "        'component_id': component_id,\n"
    "        'criterion_id': criterion_id,\n"
    "        'covers': " + repr(REQUIREMENT_ID) + ",\n"
    "        'criterion_text': (base / 'acceptance' / (criterion_id + '.md')).read_text(encoding='utf-8'),\n"
    "        'requirement_text': (base / 'requirements' / (" + repr(REQUIREMENT_ID) + " + '.md')).read_text(encoding='utf-8'),\n"
    "        'interface': (base / 'interface' / 'library.md').read_text(encoding='utf-8'),\n"
    "        'glossary': (Path(repo_root) / 'specs' / 'glossary.md').read_text(encoding='utf-8'),\n"
    "        'dependency_interfaces': {},\n"
    "        'testing': '',\n"
    "    }\n"
)


def live_root():
    return (
        Path(verifier_orchestrator.__file__).resolve().parents[1] / "spec-bundle-assembler"
    ).resolve().parents[1]


def build_fixture(repo_root, code):
    comp = repo_root / "specs" / "components" / SLUG
    write(comp / "component.md", COMPONENT_MD)
    write(comp / "constraints.md", CONSTRAINTS_MD)
    write(comp / "requirements" / (REQUIREMENT_ID + ".md"), REQUIREMENT_MD)
    write(comp / "acceptance" / (CRITERION_ID + ".md"), ACCEPTANCE_MD)
    write(comp / "interface" / "library.md", LIBRARY_MD)
    write(repo_root / "specs" / "product" / "samename.md", CAPABILITY_MD)
    write(repo_root / "specs" / "glossary.md", GLOSSARY_MD)
    write(repo_root / "gen" / SLUG / (MODULE + ".py"), code)
    write(
        repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        ASSEMBLER_STANDIN,
    )
    src = live_root() / "pipeline" / "criterion-compiler"
    dst = repo_root / "pipeline" / "criterion-compiler"
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(src, dst, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))


def criterion_entry(report, criterion_id):
    for c in field(report, "criteria"):
        if field(c, "id") == criterion_id:
            return c
    raise AssertionError(
        "no criterion " + repr(criterion_id) + " in report criteria: "
        + repr(field(report, "criteria"))
    )


def test_two_repo_roots_same_slug_do_not_share_modules(tmp_path):
    root_a = tmp_path / "repo_a"
    root_b = tmp_path / "repo_b"
    build_fixture(root_a, CODE_A)
    build_fixture(root_b, CODE_B)

    report_a = verifier_orchestrator.verify(COMPONENT_ID, root_a)
    report_b = verifier_orchestrator.verify(COMPONENT_ID, root_b)

    # Repo A: its code matches the interface and doubles x.
    assert field(report_a, "interface_drift") is False, field(
        report_a, "interface_drift_findings"
    )
    assert list(field(report_a, "interface_drift_findings")) == []
    entry_a = criterion_entry(report_a, CRITERION_ID)
    assert field(entry_a, "kind") == "compiled"
    assert field(entry_a, "result") == "pass", entry_a

    # Repo B: same slug, different code; its own code must be the one seen.
    assert field(report_b, "interface_drift") is True
    findings_b = list(field(report_b, "interface_drift_findings"))
    assert findings_b != []
    assert any("other_value" in str(f) for f in findings_b), findings_b
    entry_b = criterion_entry(report_b, CRITERION_ID)
    assert field(entry_b, "kind") == "compiled"
    assert field(entry_b, "result") == "fail", entry_b