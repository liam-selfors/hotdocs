# hotdocs-criterion: sha256:71a1b13abd44c78a8eaed85522bbd6da7625585832a7cf15be5b719b02e51d9e
import importlib.util
import sys
from pathlib import Path

import verifier_orchestrator


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def assembler_source():
    bundle = {
        "component_id": "comp-qux",
        "criterion_id": "AC-QUX-001",
        "covers": "R-QUX-001",
        "criterion_text": "Given a qux output\nWhen it is read\nThen it is clear",
        "requirement_text": "**R-QUX-001** - The qux output MUST be clear.",
        "interface": "# Library\n\n```\nbar(x)\n```",
        "glossary": "# Glossary",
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
        "\n"
        "def assemble(component_id, repo_root, mode='cold'):\n"
        "    raise RuntimeError('assemble is not used by verify')\n"
    )


def probe_source():
    return (
        "class _Report:\n"
        "    def __init__(self):\n"
        "        self.ok = True\n"
        "        self.findings = []\n"
        "    def to_dict(self):\n"
        "        return {'ok': self.ok, 'findings': list(self.findings)}\n"
        "\n"
        "def probe(test_source, criterion_bundle, module_name, **kwargs):\n"
        "    return _Report()\n"
    )


def build_fixture(repo_root):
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
        "A fixture component with one llm-judge criterion.\n",
    )
    write(
        comp / "requirements" / "R-QUX-001.md",
        "# R-QUX-001\n"
        "\n"
        "**R-QUX-001** - The qux output MUST be clear.\n",
    )
    write(
        comp / "acceptance" / "AC-QUX-001.md",
        "# AC-QUX-001\n"
        "\n"
        "Covers: R-QUX-001\n"
        "Kind: llm-judge\n"
        "\n"
        "```gherkin\n"
        "Given a qux output\n"
        "When it is read\n"
        "Then it is clear\n"
        "```\n",
    )
    write(
        comp / "interface" / "library.md",
        "# Library\n"
        "\n"
        "```\n"
        "bar(x)\n"
        "```\n",
    )
    write(comp / "constraints.md", "# Constraints\n\nNone.\n")
    write(
        repo_root / "specs" / "product" / "P-QUX.md",
        "---\n"
        "id: P-QUX\n"
        "title: Qux capability\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "---\n"
        "\n"
        "# P-QUX\n"
        "\n"
        "A capability the qux fixture realizes.\n",
    )
    write(repo_root / "specs" / "glossary.md", "# Glossary\n")
    write(
        repo_root / "gen" / "qux" / "qux.py",
        "def bar(x):\n"
        "    return x\n",
    )
    write(
        repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        assembler_source(),
    )
    write(repo_root / "gen" / "test-probe" / "test_probe.py", probe_source())


def test_llm_judge_called_exactly_once(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_fixture(repo_root)

    log = tmp_path / "judge_calls.log"
    log.write_text("", encoding="utf-8")

    def judge(bundle):
        with open(log, "a", encoding="utf-8") as fh:
            fh.write("called\n")
        return {"result": "pass", "rationale": "The output is clear."}

    report = verifier_orchestrator.verify("comp-qux", repo_root, judge=judge)

    calls = [line for line in log.read_text(encoding="utf-8").splitlines() if line.strip()]
    assert len(calls) == 1, "judge was called " + repr(len(calls)) + " times, expected exactly 1"

    criteria = field(report, "criteria")
    judged = [c for c in criteria if field(c, "id") == "AC-QUX-001"]
    assert len(judged) == 1
    assert field(judged[0], "kind") == "llm-judge"