# hotdocs-criterion: sha256:01af0785b96d0870aa03a64da45712b6b29544ff43cb60453244a4c06d6bef96
import hashlib
import json
from pathlib import Path

import verifier_orchestrator


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


CRITERION_TEXT = (
    "# AC-QUX-001\n"
    "\n"
    "Covers: R-QUX-001\n"
    "Kind: generated-test\n"
    "\n"
    "```gherkin\n"
    "Given qux's g compares two numbers\n"
    "When g is called with 1 and 2, then with 2 and 1\n"
    "Then the first call returns True and the second returns False\n"
    "```\n"
)

REQUIREMENT_TEXT = (
    "# R-QUX-001\n"
    "\n"
    "**R-QUX-001** - `g(a, b)` MUST return `a < b`, and `h(a, b)` MUST\n"
    "return `a // b`.\n"
)

INTERFACE_TEXT = (
    "# Library\n"
    "\n"
    "```\n"
    "g(a, b) -> bool\n"
    "h(a, b) -> int\n"
    "```\n"
)

GLOSSARY_TEXT = "# Glossary\n\nNo terms.\n"

QUX_SOURCE = (
    "def g(a, b):\n"
    "    return a < b\n"
    "\n"
    "\n"
    "def h(a, b):\n"
    "    return a // b\n"
)

CACHED_TEST_BODY = (
    "import qux\n"
    "\n"
    "\n"
    "def test_g_orders():\n"
    "    assert qux.g(1, 2) is True\n"
    "    assert qux.g(2, 1) is False\n"
)


def bundle_dict():
    return {
        "component_id": "comp-qux",
        "criterion_id": "AC-QUX-001",
        "covers": "R-QUX-001",
        "criterion_text": CRITERION_TEXT,
        "requirement_text": REQUIREMENT_TEXT,
        "interface": INTERFACE_TEXT,
        "glossary": GLOSSARY_TEXT,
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


def build_fixture(repo_root, author_log):
    comp = repo_root / "specs" / "components" / "qux"
    write(
        comp / "component.md",
        "---\n"
        "id: comp-qux\n"
        "title: Qux\n"
        "status: draft\n"
        "owners: [qux-team]\n"
        "depends_on: []\n"
        "realizes: [P-QUX]\n"
        "---\n"
        "\n"
        "# Qux\n"
        "\n"
        "## Purpose\n"
        "\n"
        "Compares and divides numbers.\n",
    )
    write(comp / "requirements" / "R-QUX-001.md", REQUIREMENT_TEXT)
    write(comp / "interface" / "library.md", INTERFACE_TEXT)
    write(comp / "acceptance" / "AC-QUX-001.md", CRITERION_TEXT)
    write(
        repo_root / "specs" / "product" / "P-QUX.md",
        "---\n"
        "id: P-QUX\n"
        "title: Qux capability\n"
        "status: draft\n"
        "owners: [qux-team]\n"
        "---\n"
        "\n"
        "# Qux capability\n"
        "\n"
        "Numbers can be compared.\n",
    )
    write(repo_root / "specs" / "glossary.md", GLOSSARY_TEXT)

    write(repo_root / "gen" / "qux" / "qux.py", QUX_SOURCE)

    bundle = bundle_dict()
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
        "class _ProbeReport:\n"
        "    def __init__(self):\n"
        "        self.ok = True\n"
        "        self.findings = []\n"
        "\n"
        "    def to_dict(self):\n"
        "        return {'ok': True, 'findings': []}\n"
        "\n"
        "\n"
        "def probe(test_source, criterion_bundle, module_name, **kwargs):\n"
        "    return _ProbeReport()\n",
    )

    cached = repo_root / "verification" / "qux" / "generated-test" / "test_ac_qux_001.py"
    write(cached, header_for(bundle) + "\n" + CACHED_TEST_BODY)
    return cached


def make_author(author_log):
    def author(bundle):
        with open(author_log, "a", encoding="utf-8") as fh:
            fh.write("called\n")
        return {
            "model": "stand-in",
            "seed": 0,
            "prompt_version": "v0",
            "cache_hit": False,
            "model_call_error": None,
            "file": {
                "path": "verification/qux/generated-test/test_ac_qux_001.py",
                "content": CACHED_TEST_BODY,
            },
        }

    return author


def test_mutation_score_half_fails_overall(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    author_log = tmp_path / "author.log"
    build_fixture(repo_root, author_log)

    report = verifier_orchestrator.verify("comp-qux", repo_root, test_author=make_author(author_log))

    criteria = field(report, "criteria")
    by_id = {c["id"]: c for c in criteria}
    assert "AC-QUX-001" in by_id, criteria
    assert by_id["AC-QUX-001"]["result"] == "pass", by_id["AC-QUX-001"]

    assert field(report, "mutation_error") is None
    assert field(report, "mutation_score") == 0.5
    assert field(report, "mutation_threshold") == 0.8

    mutants = field(report, "mutation_mutants")
    killed = field(report, "mutation_killed")
    assert isinstance(mutants, int) and isinstance(killed, int)
    assert mutants >= 2
    assert killed * 2 == mutants

    assert field(report, "overall") == "fail"