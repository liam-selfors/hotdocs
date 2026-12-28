# hotdocs-criterion: sha256:7821a34c5b676a69dc4fe32278521faea887ffb9bb0ae0c17e8e3955a0f5e816
import hashlib
import json
from pathlib import Path

import verifier_orchestrator


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


CRITERION_TEXT = (
    "Given qux's g\n"
    "When g is called with 1, 2 and with 2, 1\n"
    "Then it returns True then False"
)
REQUIREMENT_TEXT = "**R-QUX-001** - `g(a, b)` MUST return `a < b`."
INTERFACE_TEXT = "# Library\n\n```\ng(a, b)\nh(a, b)\n```"
GLOSSARY_TEXT = "# Glossary\n\n- **Qux** - a fixture component."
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
        "fixtures": {},
    }


def header_line(bundle):
    keys = ("criterion_text", "requirement_text", "interface", "glossary", "testing")
    payload = json.dumps(
        {k: bundle[k] for k in keys},
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
    )
    digest = hashlib.sha256(payload.encode("utf-8")).hexdigest()
    return "# hotdocs-criterion: sha256:" + digest


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def build_fixture(repo_root):
    bundle = bundle_dict()

    write(
        repo_root / "specs" / "glossary.md",
        GLOSSARY_TEXT + "\n",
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
        "# Qux capability\n"
        "\n"
        "Compares and divides numbers.\n",
    )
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
        comp / "requirements" / "R-QUX-001.md",
        "# R-QUX-001\n\n" + REQUIREMENT_TEXT + "\n",
    )
    write(
        comp / "interface" / "library.md",
        INTERFACE_TEXT + "\n",
    )
    write(
        comp / "acceptance" / "AC-QUX-001.md",
        "# AC-QUX-001\n"
        "\n"
        "Covers: R-QUX-001\n"
        "Kind: generated-test\n"
        "\n"
        "```gherkin\n" + CRITERION_TEXT + "\n```\n",
    )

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
        "BUNDLE = " + repr(bundle) + "\n"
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

    cached = (
        header_line(bundle) + "\n"
        "import qux\n"
        "\n"
        "\n"
        "def test_g():\n"
        "    assert qux.g(1, 2) is True\n"
        "    assert qux.g(2, 1) is False\n"
    )
    write(
        repo_root / "verification" / "qux" / "generated-test" / "test_ac_qux_001.py",
        cached,
    )


def test_half_killed_mutants_fail_overall_but_criterion_passes(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_fixture(repo_root)

    author_log = tmp_path / "author.log"

    def recording_author(bundle):
        with open(author_log, "a", encoding="utf-8") as fh:
            fh.write("called\n")
        return {
            "model": "stand-in",
            "seed": 0,
            "prompt_version": "v0",
            "cache_hit": False,
            "model_call_error": {"category": "unexpected", "message": "must not be called"},
            "file": None,
        }

    report = verifier_orchestrator.verify("comp-qux", repo_root, test_author=recording_author)

    criteria = field(report, "criteria")
    entry = next(c for c in criteria if field(c, "id") == "AC-QUX-001")
    assert field(entry, "result") == "pass", entry

    mutants = field(report, "mutation_mutants")
    killed = field(report, "mutation_killed")
    assert field(report, "mutation_error") is None
    assert field(report, "mutation_score") == 0.5, (
        field(report, "mutation_score"),
        mutants,
        killed,
        field(report, "mutation_survivors"),
    )
    assert field(report, "mutation_threshold") == 0.8
    assert isinstance(mutants, int) and mutants >= 2
    assert killed * 2 == mutants
    assert field(report, "overall") == "fail"