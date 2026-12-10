# hotdocs-criterion: sha256:bb5440189089a55834fb79aa05bf37b64c81b168195144de7f06650e4f827c29
import hashlib
import json
from pathlib import Path

import verifier_orchestrator


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


CRITERION_TEXT = (
    "Given qux's g\n"
    "When g is called with 1, 2 and with 2, 1\n"
    "Then it returns True and then False"
)
REQUIREMENT_TEXT = "**R-QUX-001** — g(a, b) MUST return whether a is less than b."
INTERFACE_TEXT = "# Library\n\n```\ng(a, b)\nh(a, b)\n```"
GLOSSARY_TEXT = "# Glossary"
TESTING_TEXT = ""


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
        "testing": TESTING_TEXT,
    }


def header_line():
    bundle = bundle_dict()
    keyed = {
        k: bundle[k]
        for k in ("criterion_text", "requirement_text", "interface", "glossary", "testing")
    }
    text = json.dumps(keyed, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return "# hotdocs-criterion: sha256:" + hashlib.sha256(text.encode("utf-8")).hexdigest()


def write(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def build_fixture(repo_root, author_log):
    comp = repo_root / "specs" / "components" / "qux"
    write(
        comp / "component.md",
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
        "Compares and divides numbers.\n",
    )
    write(
        repo_root / "specs" / "product" / "qux.md",
        "---\n"
        "id: P-QUX\n"
        "title: Qux capability\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "---\n"
        "\n"
        "# P-QUX\n"
        "\n"
        "Qux compares numbers.\n",
    )
    write(comp / "requirements" / "R-QUX-001.md", "# R-QUX-001\n\n" + REQUIREMENT_TEXT + "\n")
    write(comp / "interface" / "library.md", INTERFACE_TEXT + "\n")
    write(
        comp / "acceptance" / "AC-QUX-001.md",
        "# AC-QUX-001\n"
        "\n"
        "Covers: R-QUX-001\n"
        "Kind: generated-test\n"
        "\n"
        "```gherkin\n"
        + CRITERION_TEXT
        + "\n```\n",
    )
    write(repo_root / "specs" / "glossary.md", GLOSSARY_TEXT + "\n")

    write(
        repo_root / "gen" / "qux" / "qux.py",
        "def g(a, b):\n"
        "    return a < b\n"
        "\n"
        "\n"
        "def h(a, b):\n"
        "    return a // b\n",
    )

    write(
        repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        "BUNDLE = " + repr(bundle_dict()) + "\n"
        "\n"
        "\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    return dict(BUNDLE)\n",
    )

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

    write(
        repo_root / "verification" / "qux" / "generated-test" / "test_ac_qux_001.py",
        header_line() + "\n"
        "import qux\n"
        "\n"
        "\n"
        "def test_g_orders():\n"
        "    assert qux.g(1, 2) is True\n"
        "    assert qux.g(2, 1) is False\n",
    )

    def test_author(bundle):
        with open(author_log, "a", encoding="utf-8") as fh:
            fh.write("called\n")
        return {
            "model": "stand-in",
            "seed": 0,
            "prompt_version": "v0",
            "cache_hit": False,
            "model_call_error": {"category": "unexpected", "message": "cached test should be used"},
            "file": None,
        }

    return test_author


def test_ac_verify_006_mutation_score_below_threshold_fails_overall(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    author_log = tmp_path / "author.log"
    test_author = build_fixture(repo_root, author_log)

    report = verifier_orchestrator.verify("comp-qux", repo_root, test_author=test_author)

    assert field(report, "mutation_score") == 0.5
    assert field(report, "mutation_error") is None
    assert field(report, "mutation_threshold") == 0.8

    mutants = field(report, "mutation_mutants")
    killed = field(report, "mutation_killed")
    assert isinstance(mutants, int)
    assert isinstance(killed, int)
    assert mutants >= 2
    assert killed * 2 == mutants

    criteria = field(report, "criteria")
    matching = [c for c in criteria if field(c, "id") == "AC-QUX-001"]
    assert len(matching) == 1
    assert field(matching[0], "result") == "pass"

    assert field(report, "overall") == "fail"