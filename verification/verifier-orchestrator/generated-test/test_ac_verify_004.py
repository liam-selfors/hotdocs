# hotdocs-criterion: sha256:97616402e42d4fe7e4e49fe993628a8c55c675513d50303be078421a50a42149
"""AC-VERIFY-004: interface drift makes interface_drift true and the verdict fail.

Given a component whose gen/<component>/ public interface does not match
its interface/ contract, when verify runs, then interface_drift is true
and the overall verdict is fail.
"""

import json
from pathlib import Path

import verifier_orchestrator


COMPONENT_ID = "comp-qux"
SLUG = "qux"
MODULE = "qux"
CRITERION_ID = "AC-QUX-001"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


FENCE = "`" * 3

LIBRARY_MD = (
    "# Library\n"
    "\n"
    + FENCE + "\n"
    + "combine(a, b) -> int\n"
    + "scale(value, factor) -> int\n"
    + FENCE + "\n"
    + "\n"
    + "An example, never documentation:\n"
    + "\n"
    + FENCE + "python\n"
    + "ghost(z)\n"
    + FENCE + "\n"
)

COMPONENT_MD = (
    "---\n"
    "id: comp-qux\n"
    "title: Qux\n"
    "status: draft\n"
    "owners: [pipeline-team]\n"
    "depends_on: []\n"
    "realizes: [P-QUX]\n"
    "---\n"
    "\n"
    "# Qux\n"
    "\n"
    "## Purpose\n"
    "\n"
    "Combines and scales numbers.\n"
)

CAPABILITY_MD = (
    "---\n"
    "id: P-QUX\n"
    "title: Qux capability\n"
    "status: draft\n"
    "owners: [pipeline-team]\n"
    "---\n"
    "\n"
    "# P-QUX\n"
    "\n"
    "Numbers can be combined and scaled.\n"
)

REQUIREMENT_MD = (
    "# R-QUX-001\n"
    "\n"
    "**R-QUX-001** - `combine(a, b)` MUST return `a + b` and "
    "`scale(value, factor)` MUST return `value * factor`.\n"
)

ACCEPTANCE_MD = (
    "# AC-QUX-001\n"
    "\n"
    "Covers: R-QUX-001\n"
    "Kind: generated-test\n"
    "\n"
    + FENCE + "gherkin\n"
    + "Given the qux module\n"
    + "When combine and scale are called\n"
    + "Then they return the sum and the product\n"
    + FENCE + "\n"
)

GLOSSARY_MD = "# Glossary\n\n- **Qux** - a fixture component.\n"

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


def assembler_source(log_path):
    return (
        "import json\n"
        "\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "\n"
        "\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(criterion_id + '\\n')\n"
        "    return {\n"
        "        'component_id': component_id,\n"
        "        'criterion_id': criterion_id,\n"
        "        'covers': 'R-QUX-001',\n"
        "        'criterion_text': " + repr(ACCEPTANCE_MD) + ",\n"
        "        'requirement_text': " + repr(REQUIREMENT_MD) + ",\n"
        "        'interface': " + repr(LIBRARY_MD) + ",\n"
        "        'glossary': " + repr(GLOSSARY_MD) + ",\n"
        "        'dependency_interfaces': {},\n"
        "        'testing': '',\n"
        "        'fixtures': {},\n"
        "    }\n"
    )


def build_fixture(repo_root, module_source):
    comp = repo_root / "specs" / "components" / SLUG
    write(comp / "component.md", COMPONENT_MD)
    write(comp / "interface" / "library.md", LIBRARY_MD)
    write(comp / "requirements" / "R-QUX-001.md", REQUIREMENT_MD)
    write(comp / "acceptance" / (CRITERION_ID + ".md"), ACCEPTANCE_MD)
    write(repo_root / "specs" / "product" / "qux.md", CAPABILITY_MD)
    write(repo_root / "specs" / "glossary.md", GLOSSARY_MD)

    write(repo_root / "gen" / SLUG / (MODULE + ".py"), module_source)
    write(repo_root / "gen" / "test-probe" / "test_probe.py", PROBE_SOURCE)
    write(
        repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        assembler_source(repo_root / "assembler.log"),
    )


def make_test_author(log_path, content):
    def test_author(bundle):
        with open(log_path, "a", encoding="utf-8") as fh:
            fh.write("called\n")
        return {
            "model": "stand-in",
            "seed": 0,
            "prompt_version": "v1",
            "cache_hit": False,
            "model_call_error": None,
            "file": {
                "path": "verification/qux/generated-test/test_ac_qux_001.py",
                "content": content,
            },
        }

    return test_author


MATCHING_MODULE = (
    "def combine(a, b):\n"
    "    return a + b\n"
    "\n"
    "\n"
    "def scale(value, factor):\n"
    "    return value * factor\n"
)

# combine's parameter names differ from the documented ones, and scale is
# missing; the criterion's own test still passes, calling combine positionally.
DRIFTED_MODULE = (
    "def combine(x, y):\n"
    "    return x + y\n"
    "\n"
    "\n"
    "def undocumented_helper(q):\n"
    "    return q\n"
)

MATCHING_TEST = (
    "import qux\n"
    "\n"
    "\n"
    "def test_combine_and_scale():\n"
    "    assert qux.combine(2, 3) == 5\n"
    "    assert qux.combine(-1, 4) == 3\n"
    "    assert qux.scale(3, 4) == 12\n"
    "    assert qux.scale(5, 1) == 5\n"
)

DRIFTED_TEST = (
    "import qux\n"
    "\n"
    "\n"
    "def test_combine():\n"
    "    assert qux.combine(2, 3) == 5\n"
    "    assert qux.combine(-1, 4) == 3\n"
)


def run_verify(repo_root, module_source, test_content):
    build_fixture(repo_root, module_source)
    author_log = repo_root / "author.log"
    report = verifier_orchestrator.verify(
        COMPONENT_ID,
        repo_root,
        judge=None,
        test_author=make_test_author(author_log, test_content),
    )
    return report


def test_matching_interface_has_no_drift(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    report = run_verify(repo_root, MATCHING_MODULE, MATCHING_TEST)

    assert field(report, "component_id") == COMPONENT_ID
    assert field(report, "interface_drift") is False
    assert list(field(report, "interface_drift_findings")) == []


def test_drifted_interface_fails_verdict(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    report = run_verify(repo_root, DRIFTED_MODULE, DRIFTED_TEST)

    assert field(report, "interface_drift") is True
    assert field(report, "overall") == "fail"

    findings = list(field(report, "interface_drift_findings"))
    assert findings == [
        "combine(a, b) is documented, but gen/qux/qux.py defines combine(x, y)",
        "scale(value, factor) is documented, but gen/qux/qux.py does not define it",
    ]
    # Names inside a language-tagged block are examples, never documentation,
    # and undocumented public names are never drift.
    assert not any("ghost" in f for f in findings)
    assert not any("undocumented_helper" in f for f in findings)

    # The JSON form agrees.
    as_dict = report.to_dict()
    json.dumps(as_dict)
    assert as_dict["interface_drift"] is True
    assert as_dict["overall"] == "fail"
    assert as_dict["interface_drift_findings"] == findings


def test_drift_alone_is_enough_to_fail(tmp_path):
    """Only a parameter mismatch: the criterion's test still passes, yet the verdict fails."""
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    module = (
        "def combine(a, c):\n"
        "    return a + c\n"
        "\n"
        "\n"
        "def scale(value, factor):\n"
        "    return value * factor\n"
    )
    report = run_verify(repo_root, module, MATCHING_TEST)

    assert field(report, "interface_drift") is True
    assert list(field(report, "interface_drift_findings")) == [
        "combine(a, b) is documented, but gen/qux/qux.py defines combine(a, c)",
    ]
    assert field(report, "overall") == "fail"