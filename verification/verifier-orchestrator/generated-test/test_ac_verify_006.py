# hotdocs-criterion: sha256:9f94ef719f5a92e31f1e0c0359aacc40b0447a78886e909ec34567006ace4d70
import hashlib
import json
from pathlib import Path

import verifier_orchestrator


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


CRITERION_TEXT = (
    "Given comp-qux whose gen/qux/qux.py defines g(a, b) returning a < b and\n"
    "  h(a, b) returning a // b\n"
    "When verify runs\n"
    "Then the cached test passes"
)

REQUIREMENT_TEXT = (
    "**R-QUX-001** - g(a, b) MUST return a < b, and h(a, b) MUST return a // b."
)

INTERFACE_TEXT = (
    "# Library\n"
    "\n"
    "```\n"
    "g(a, b) -> bool\n"
    "h(a, b) -> int\n"
    "```\n"
)

GLOSSARY_TEXT = "# Glossary\n\n- **Qux** - a fixture term.\n"


def bundle_dict():
    return {
        "component_id": "comp-qux",
        "criterion_id": "AC-QUX-001",
        "covers": "R-QUX-001",
        "criterion_text": CRITERION_TEXT,
        "requirement_text": REQUIREMENT_TEXT,
        "interface": INTERFACE_TEXT.strip(),
        "glossary": GLOSSARY_TEXT.strip(),
        "dependency_interfaces": {},
        "testing": "",
        "fixtures": {},
    }


def header_for(bundle):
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


def build_fixture(repo_root, log_path):
    comp = repo_root / "specs" / "components" / "qux"

    write(
        repo_root / "specs" / "glossary.md",
        GLOSSARY_TEXT,
    )

    write(
        repo_root / "specs" / "product" / "qux-capability.md",
        "---\n"
        "id: P-QUX\n"
        "title: Qux capability\n"
        "status: draft\n"
        "owners: [qux-team]\n"
        "---\n"
        "\n"
        "# Qux capability\n"
        "\n"
        "Compares and divides numbers.\n",
    )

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

    write(
        comp / "requirements" / "R-QUX-001.md",
        "# R-QUX-001\n\n" + REQUIREMENT_TEXT + "\n",
    )

    write(comp / "interface" / "library.md", INTERFACE_TEXT)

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

    write(
        repo_root / "gen" / "qux" / "qux.py",
        "def g(a, b):\n"
        "    return a < b\n"
        "\n"
        "\n"
        "def h(a, b):\n"
        "    return a // b\n",
    )

    bundle = bundle_dict()

    write(
        repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        "import copy\n"
        "\n"
        "BUNDLE = " + repr(bundle) + "\n"
        "\n"
        "\n"
        "class PreconditionFailure(Exception):\n"
        "    pass\n"
        "\n"
        "\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    return copy.deepcopy(BUNDLE)\n",
    )

    write(
        repo_root / "gen" / "test-probe" / "test_probe.py",
        "class _ProbeReport:\n"
        "    def __init__(self):\n"
        "        self.ok = True\n"
        "        self.findings = []\n"
        "\n"
        "    def to_dict(self):\n"
        "        return {'ok': self.ok, 'findings': list(self.findings)}\n"
        "\n"
        "\n"
        "def probe(test_source, criterion_bundle, module_name, **kwargs):\n"
        "    return _ProbeReport()\n",
    )

    cached = (
        header_for(bundle) + "\n"
        "import qux\n"
        "\n"
        "\n"
        "def test_g_orders():\n"
        "    assert qux.g(1, 2) is True\n"
        "    assert qux.g(2, 1) is False\n"
    )
    write(
        repo_root / "verification" / "qux" / "generated-test" / "test_ac_qux_001.py",
        cached,
    )

    def test_author_stand_in(bundle):
        with open(log_path, "a", encoding="utf-8") as fh:
            fh.write("called\n")
        return {
            "model": "stand-in",
            "seed": 0,
            "prompt_version": "v1",
            "cache_hit": False,
            "model_call_error": {"category": "unavailable", "message": "stand-in"},
            "file": None,
        }

    return test_author_stand_in


def test_ac_verify_006_score_half_fails_overall(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "author.log"
    author = build_fixture(repo_root, log_path)

    report = verifier_orchestrator.verify("comp-qux", repo_root, test_author=author)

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