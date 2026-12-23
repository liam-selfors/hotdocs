# hotdocs-criterion: sha256:e6071b0a6d1d49dc4bcbb7dfb24e46490e782b10f2764c8775f33a42b0a02a22
import json
from pathlib import Path

import verifier_orchestrator


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


FENCE = "`" * 3

BARE_LINE = "run(a, b)"


def library_text(bare_line):
    return (
        "# Library\n"
        "\n"
        + FENCE + "\n"
        + bare_line + "\n"
        + FENCE + "\n"
        "\n"
        "An example:\n"
        "\n"
        + FENCE + "python\n"
        "class Helper:\n"
        "    def __init__(self, name):\n"
        "        pass\n"
        "build(x)\n"
        + FENCE + "\n"
    )


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def assembler_source():
    bundle = {
        "component_id": "comp-foo",
        "criterion_id": "AC-FOO-001",
        "covers": "R-FOO-001",
        "criterion_text": "Given foo When run Then a",
        "requirement_text": "R-FOO-001 run returns a.",
        "interface": "run(a, b)",
        "glossary": "",
        "dependency_interfaces": {},
        "testing": "",
        "fixtures": {},
    }
    return (
        "class PreconditionFailure(Exception):\n"
        "    pass\n"
        "\n"
        "\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    bundle = dict(" + repr(bundle) + ")\n"
        "    bundle['component_id'] = component_id\n"
        "    bundle['criterion_id'] = criterion_id\n"
        "    return bundle\n"
    )


def probe_source():
    return (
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
        "    return _Report()\n"
    )


def build_fixture(repo_root):
    comp = repo_root / "specs" / "components" / "foo"
    write(
        comp / "component.md",
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "depends_on: []\n"
        "realizes: [P-FOO]\n"
        "---\n"
        "\n"
        "# Foo\n"
        "\n"
        "## Purpose\n"
        "\n"
        "Returns its first argument.\n",
    )
    write(
        repo_root / "specs" / "product" / "foo.md",
        "---\n"
        "id: P-FOO\n"
        "title: Foo capability\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "---\n"
        "\n"
        "# P-FOO\n"
        "\n"
        "A user can get the first argument back.\n",
    )
    write(
        comp / "requirements" / "R-FOO-001.md",
        "# R-FOO-001\n"
        "\n"
        "**R-FOO-001** - `run(a, b)` MUST return `a`.\n",
    )
    write(
        comp / "acceptance" / "AC-FOO-001.md",
        "# AC-FOO-001\n"
        "\n"
        "Covers: R-FOO-001\n"
        "Kind: llm-judge\n"
        "\n"
        + FENCE + "gherkin\n"
        "Given the foo component\n"
        "When its specification is read\n"
        "Then run is described clearly\n"
        + FENCE + "\n",
    )
    write(comp / "interface" / "library.md", library_text(BARE_LINE))
    write(repo_root / "gen" / "foo" / "foo.py", "def run(a, b):\n    return a\n")
    write(
        repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        assembler_source(),
    )
    write(repo_root / "gen" / "test-probe" / "test_probe.py", probe_source())


def judge_pass(bundle):
    return {"result": "pass", "rationale": "clear"}


def test_interface_drift_only_bare_fences_document(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_fixture(repo_root)

    report = verifier_orchestrator.verify("comp-foo", repo_root, judge=judge_pass)
    assert field(report, "interface_drift") is False
    assert list(field(report, "interface_drift_findings")) == []

    write(
        repo_root / "specs" / "components" / "foo" / "interface" / "library.md",
        library_text("run(a, b, c)"),
    )

    report2 = verifier_orchestrator.verify("comp-foo", repo_root, judge=judge_pass)
    assert field(report2, "interface_drift") is True
    assert field(report2, "overall") == "fail"
    assert list(field(report2, "interface_drift_findings")) == [
        "run(a, b, c) is documented, but gen/foo/foo.py defines run(a, b)"
    ]