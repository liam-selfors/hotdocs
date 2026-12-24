# hotdocs-criterion: sha256:9952522cce635e0abbc8f380cb3572a67d93a894489c4668f4b9440d52cd1afa
import hashlib
import json
from pathlib import Path

import pytest

import verifier_orchestrator


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


BUNDLE = {
    "component_id": "comp-qux",
    "criterion_id": "AC-QUX-001",
    "covers": "R-QUX-001",
    "criterion_text": "Given qux When g is called Then g(1, 2) is True and g(2, 1) is False",
    "requirement_text": "R-QUX-001: g(a, b) MUST return a < b; h(a, b) MUST return a // b.",
    "interface": "g(a, b) -> bool\nh(a, b) -> int",
    "glossary": "Glossary text.",
    "dependency_interfaces": {},
    "testing": "",
    "fixtures": {},
}

HASH_KEYS = ("criterion_text", "requirement_text", "interface", "glossary", "testing")


def header_line():
    payload = json.dumps(
        {k: BUNDLE[k] for k in HASH_KEYS},
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
    ).encode("utf-8")
    return "# hotdocs-criterion: sha256:" + hashlib.sha256(payload).hexdigest()


def cached_test_source():
    return (
        header_line() + "\n"
        + "import qux\n"
        + "\n"
        + "\n"
        + "def test_g_orders():\n"
        + "    assert qux.g(1, 2) is True\n"
        + "    assert qux.g(2, 1) is False\n"
    )


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def build_fixture(repo_root, log_path):
    comp = repo_root / "specs" / "components" / "qux"
    write(
        comp / "component.md",
        "---\n"
        + "id: comp-qux\n"
        + "title: Qux\n"
        + "status: draft\n"
        + "owners: [pipeline-team]\n"
        + "depends_on: []\n"
        + "realizes: [P-QUX]\n"
        + "---\n"
        + "\n"
        + "# Qux\n"
        + "\n"
        + "## Purpose\n"
        + "\n"
        + "Compares and divides two numbers.\n",
    )
    write(
        comp / "requirements" / "R-QUX-001.md",
        "# R-QUX-001\n"
        + "\n"
        + "**R-QUX-001** - `g(a, b)` MUST return `a < b`; `h(a, b)` MUST return `a // b`.\n",
    )
    write(
        comp / "interface" / "library.md",
        "# Library\n"
        + "\n"
        + "```\n"
        + "g(a, b) -> bool\n"
        + "h(a, b) -> int\n"
        + "```\n",
    )
    write(
        comp / "acceptance" / "AC-QUX-001.md",
        "# AC-QUX-001\n"
        + "\n"
        + "Covers: R-QUX-001\n"
        + "Kind: generated-test\n"
        + "\n"
        + "```gherkin\n"
        + "Given comp-qux\n"
        + "When qux.g is called with 1, 2 and with 2, 1\n"
        + "Then the first is True and the second is False\n"
        + "```\n",
    )
    write(
        repo_root / "specs" / "product" / "P-QUX.md",
        "---\n"
        + "id: P-QUX\n"
        + "title: Qux capability\n"
        + "status: draft\n"
        + "owners: [pipeline-team]\n"
        + "---\n"
        + "\n"
        + "# P-QUX\n"
        + "\n"
        + "Qux compares numbers.\n",
    )
    write(repo_root / "specs" / "glossary.md", "# Glossary\n\nGlossary text.\n")

    write(
        repo_root / "gen" / "qux" / "qux.py",
        "def g(a, b):\n"
        + "    return a < b\n"
        + "\n"
        + "\n"
        + "def h(a, b):\n"
        + "    return a // b\n",
    )

    write(
        repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        "import copy\n"
        + "\n"
        + "BUNDLE = " + repr(BUNDLE) + "\n"
        + "\n"
        + "\n"
        + "class PreconditionFailure(Exception):\n"
        + "    pass\n"
        + "\n"
        + "\n"
        + "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        + "    with open(" + repr(str(log_path)) + ", 'a') as fh:\n"
        + "        fh.write('assemble ' + criterion_id + '\\n')\n"
        + "    bundle = copy.deepcopy(BUNDLE)\n"
        + "    bundle['component_id'] = component_id\n"
        + "    bundle['criterion_id'] = criterion_id\n"
        + "    return bundle\n",
    )

    write(
        repo_root / "gen" / "test-probe" / "test_probe.py",
        "class ProbeReport:\n"
        + "    def __init__(self):\n"
        + "        self.ok = True\n"
        + "        self.findings = []\n"
        + "\n"
        + "    def to_dict(self):\n"
        + "        return {'ok': self.ok, 'findings': list(self.findings)}\n"
        + "\n"
        + "\n"
        + "def probe(test_source, criterion_bundle, module_name, **kwargs):\n"
        + "    return ProbeReport()\n",
    )

    write(
        repo_root / "verification" / "qux" / "generated-test" / "test_ac_qux_001.py",
        cached_test_source(),
    )


def make_test_author(log_path):
    content = cached_test_source()

    def author(bundle):
        with open(log_path, "a") as fh:
            fh.write("author\n")
        return {
            "model": "stand-in",
            "seed": 0,
            "prompt_version": "v0",
            "cache_hit": False,
            "model_call_error": None,
            "file": {
                "path": "verification/qux/generated-test/test_ac_qux_001.py",
                "content": content,
            },
        }

    return author


def test_ac_verify_006_mutation_score_below_threshold_fails_overall(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"
    log_path.write_text("", encoding="utf-8")
    build_fixture(repo_root, log_path)

    report = verifier_orchestrator.verify(
        "comp-qux", repo_root, test_author=make_test_author(log_path)
    )

    criteria = field(report, "criteria")
    entries = [c for c in criteria if field(c, "id") == "AC-QUX-001"]
    assert len(entries) == 1
    assert field(entries[0], "result") == "pass"

    assert field(report, "mutation_error") is None
    assert field(report, "mutation_score") == pytest.approx(0.5)
    assert field(report, "mutation_threshold") == pytest.approx(0.8)

    mutants = field(report, "mutation_mutants")
    killed = field(report, "mutation_killed")
    assert isinstance(mutants, int)
    assert isinstance(killed, int)
    assert mutants >= 2
    assert killed * 2 == mutants

    assert field(report, "overall") == "fail"