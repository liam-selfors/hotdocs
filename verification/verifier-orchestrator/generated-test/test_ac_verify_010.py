# hotdocs-criterion: sha256:496226400523fc4432971b5957d56fbba4ec9239f5eaebbdb9d3f6a639651a55
"""AC-VERIFY-010: a generated-test criterion with no cached test and no
test_author configured is recorded as fail (failure_origin "test"), never
skipped, and the overall verdict is fail."""

from pathlib import Path

import verifier_orchestrator


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


ASSEMBLER_SOURCE = (
    "def assemble_criterion(component_id, criterion_id, repo_root):\n"
    "    return {\n"
    "        'component_id': component_id,\n"
    "        'criterion_id': criterion_id,\n"
    "        'covers': 'R-QUX-001',\n"
    "        'criterion_text': 'Given a number 2 When bar is called with it Then it returns 3',\n"
    "        'requirement_text': 'R-QUX-001 bar(x) MUST return x + 1.',\n"
    "        'interface': 'bar(x: int) -> int',\n"
    "        'glossary': 'Glossary.',\n"
    "        'dependency_interfaces': {},\n"
    "        'testing': '',\n"
    "        'fixtures': {},\n"
    "    }\n"
)


PROBE_SOURCE = (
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
    "    return ProbeReport()\n"
)


def build_fixture(repo_root):
    repo_root = Path(repo_root)
    comp = repo_root / "specs" / "components" / "qux"

    write(
        repo_root / "specs" / "glossary.md",
        "# Glossary\n\nNo terms.\n",
    )
    write(
        repo_root / "specs" / "product" / "qux.md",
        "---\n"
        "id: P-QUX\n"
        "title: Qux capability\n"
        "status: draft\n"
        "owners: [test-team]\n"
        "---\n"
        "\n"
        "# Qux capability\n"
        "\n"
        "Users can increment numbers.\n",
    )
    write(
        comp / "component.md",
        "---\n"
        "id: comp-qux\n"
        "title: Qux\n"
        "status: draft\n"
        "owners: [test-team]\n"
        "depends_on: []\n"
        "realizes: [P-QUX]\n"
        "---\n"
        "\n"
        "# Qux\n"
        "\n"
        "## Purpose\n"
        "\n"
        "Increments a number.\n",
    )
    write(comp / "constraints.md", "# Constraints\n\nNone.\n")
    write(
        comp / "requirements" / "R-QUX-001.md",
        "# R-QUX-001\n"
        "\n"
        "**R-QUX-001** — `bar(x)` MUST return `x + 1`.\n",
    )
    write(
        comp / "interface" / "library.md",
        "# Library\n"
        "\n"
        "```\n"
        "bar(x: int) -> int\n"
        "```\n",
    )
    write(
        comp / "acceptance" / "AC-QUX-001.md",
        "# AC-QUX-001\n"
        "\n"
        "Covers: R-QUX-001\n"
        "Kind: generated-test\n"
        "\n"
        "```gherkin\n"
        "Given a number 2\n"
        "When bar is called with it\n"
        "Then it returns 3\n"
        "```\n",
    )

    write(repo_root / "gen" / "qux" / "qux.py", "def bar(x):\n    return x + 1\n")
    write(
        repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        ASSEMBLER_SOURCE,
    )
    write(repo_root / "gen" / "test-probe" / "test_probe.py", PROBE_SOURCE)
    return repo_root


def test_generated_test_without_cache_or_author_fails(tmp_path):
    repo_root = build_fixture(tmp_path / "repo")

    cached = (
        repo_root / "verification" / "qux" / "generated-test" / "test_ac_qux_001.py"
    )
    assert not cached.exists()

    report = verifier_orchestrator.verify("comp-qux", repo_root, judge=None, test_author=None)

    criteria = field(report, "criteria")
    matching = [c for c in criteria if field(c, "id") == "AC-QUX-001"]
    assert len(matching) == 1, criteria
    entry = matching[0]

    assert field(entry, "kind") == "generated-test"
    assert field(entry, "result") != "skipped"
    assert field(entry, "result") == "fail"
    assert field(entry, "failure_origin") == "test"

    assert field(report, "overall") == "fail"