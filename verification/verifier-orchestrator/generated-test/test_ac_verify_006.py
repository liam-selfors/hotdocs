# hotdocs-criterion: sha256:053d413fe7a5d6e046a8ce3a262b60605c4c81cea5c5af0b013e3fa98851c44b
import hashlib
import json
from pathlib import Path

import verifier_orchestrator


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


CRITERION_TEXT = (
    "Given qux's g\n"
    "When g is called with 1, 2 and with 2, 1\n"
    "Then g(1, 2) is True and g(2, 1) is False"
)
REQUIREMENT_TEXT = "**R-QUX-001** - g(a, b) MUST return whether a is less than b."
INTERFACE_TEXT = "# Library\n\ng(a, b) -> bool\nh(a, b) -> int"
GLOSSARY_TEXT = "# Glossary\n\nNothing here."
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


def header_line():
    bundle = bundle_dict()
    payload = json.dumps(
        {k: bundle[k] for k in ("criterion_text", "requirement_text", "interface", "glossary", "testing")},
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
    )
    return "# hotdocs-criterion: sha256:" + hashlib.sha256(payload.encode("utf-8")).hexdigest()


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def cached_test_source():
    return (
        header_line() + "\n"
        "import qux\n"
        "\n"
        "\n"
        "def test_g_orders_its_arguments():\n"
        "    assert qux.g(1, 2) is True\n"
        "    assert qux.g(2, 1) is False\n"
    )


def build_fixture(repo_root, log_path):
    fence = "```"
    write(repo_root / "specs" / "glossary.md", GLOSSARY_TEXT + "\n")
    write(
        repo_root / "specs" / "product" / "P-QUX.md",
        "---\n"
        "id: P-QUX\n"
        "title: Qux capability\n"
        "status: draft\n"
        "owners: [team]\n"
        "---\n"
        "\n"
        "# P-QUX\n"
        "\n"
        "Qux compares and divides numbers.\n",
    )
    comp = repo_root / "specs" / "components" / "qux"
    write(
        comp / "component.md",
        "---\n"
        "id: comp-qux\n"
        "title: Qux\n"
        "status: draft\n"
        "owners: [team]\n"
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
        "# Library\n"
        "\n"
        + fence + "\n"
        "g(a, b) -> bool\n"
        "h(a, b) -> int\n"
        + fence + "\n",
    )
    write(
        comp / "acceptance" / "AC-QUX-001.md",
        "# AC-QUX-001\n"
        "\n"
        "Covers: R-QUX-001\n"
        "Kind: generated-test\n"
        "\n"
        + fence + "gherkin\n"
        + CRITERION_TEXT + "\n"
        + fence + "\n",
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
        "class PreconditionFailure(Exception):\n"
        "    pass\n"
        "\n"
        "\n"
        "_BUNDLE = " + repr(bundle_dict()) + "\n"
        "\n"
        "\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    with open(" + repr(str(log_path)) + ", 'a') as fh:\n"
        "        fh.write('assemble_criterion ' + str(criterion_id) + '\\n')\n"
        "    return dict(_BUNDLE)\n",
    )

    write(
        repo_root / "gen" / "test-probe" / "test_probe.py",
        "class _Report:\n"
        "    def __init__(self):\n"
        "        self.ok = True\n"
        "        self.findings = []\n"
        "\n"
        "    def to_dict(self):\n"
        "        return {'ok': self.ok, 'findings': list(self.findings)}\n"
        "\n"
        "\n"
        "def probe(test_source, criterion_bundle, module_name, **kwargs):\n"
        "    return _Report()\n",
    )

    write(
        repo_root / "verification" / "qux" / "generated-test" / "test_ac_qux_001.py",
        cached_test_source(),
    )


def make_test_author(log_path):
    content = cached_test_source()

    def test_author(bundle):
        with open(log_path, "a") as fh:
            fh.write("test_author\n")
        return {
            "component_id": "comp-qux",
            "criterion_id": "AC-QUX-001",
            "model": "stand-in",
            "seed": 0,
            "prompt_version": "v1",
            "cache_hit": False,
            "file": {
                "path": "verification/qux/generated-test/test_ac_qux_001.py",
                "content": content,
            },
            "model_call_error": None,
            "repair_attempts": 0,
            "probe_findings": [],
        }

    return test_author


def test_ac_verify_006_score_half_fails_overall_but_criterion_passes(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"
    build_fixture(repo_root, log_path)

    report = verifier_orchestrator.verify(
        "comp-qux", repo_root, judge=None, test_author=make_test_author(log_path)
    )

    assert field(report, "mutation_error") is None
    assert field(report, "mutation_score") == 0.5
    assert field(report, "mutation_threshold") == 0.8

    mutants = field(report, "mutation_mutants")
    killed = field(report, "mutation_killed")
    assert isinstance(mutants, int) and isinstance(killed, int)
    assert mutants >= 2
    assert killed * 2 == mutants

    criteria = field(report, "criteria")
    matching = [c for c in criteria if field(c, "id") == "AC-QUX-001"]
    assert len(matching) == 1
    assert field(matching[0], "result") == "pass"

    assert field(report, "overall") == "fail"