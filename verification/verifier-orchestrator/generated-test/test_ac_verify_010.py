# hotdocs-criterion: sha256:a0249bc62da1e129a0b926ebd6bdb444cb8c7956dec6e232c96645087cdc52e3
"""AC-VERIFY-010: a generated-test criterion with no cached test and no
test_author configured is recorded as fail (failure_origin "test"), never
skipped, and the overall verdict is fail (R-VERIFY-010)."""

from pathlib import Path

import verifier_orchestrator


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def assembler_source():
    return (
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    return {\n"
        "        'component_id': component_id,\n"
        "        'criterion_id': criterion_id,\n"
        "        'covers': " + repr("R-QUX-001") + ",\n"
        "        'criterion_text': " + repr("Given a qux\nWhen quxify is called\nThen it returns its input") + ",\n"
        "        'requirement_text': " + repr("R-QUX-001 quxify(x) MUST return x.") + ",\n"
        "        'interface': " + repr("# Library\n\n```\nquxify(x)\n```\n") + ",\n"
        "        'glossary': " + repr("# Glossary\n") + ",\n"
        "        'dependency_interfaces': {},\n"
        "        'testing': " + repr("") + ",\n"
        "        'fixtures': {},\n"
        "    }\n"
    )


def probe_source():
    return (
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
    write(
        repo_root / "specs" / "glossary.md",
        "# Glossary\n\n- **Qux** \u2014 a fixture term.\n",
    )
    write(
        repo_root / "specs" / "product" / "qux.md",
        "---\n"
        "id: P-QUX\n"
        "title: Qux capability\n"
        "status: draft\n"
        "owners: [qa]\n"
        "---\n"
        "\n"
        "# Qux capability\n"
        "\n"
        "Users can quxify values.\n",
    )
    comp = repo_root / "specs" / "components" / "qux"
    write(
        comp / "component.md",
        "---\n"
        "id: comp-qux\n"
        "title: Qux\n"
        "status: draft\n"
        "owners: [qa]\n"
        "depends_on: []\n"
        "realizes: [P-QUX]\n"
        "---\n"
        "\n"
        "# Qux\n"
        "\n"
        "## Purpose\n"
        "\n"
        "Returns its input unchanged.\n",
    )
    write(
        comp / "requirements" / "R-QUX-001.md",
        "# R-QUX-001\n"
        "\n"
        "**R-QUX-001** \u2014 `quxify(x)` MUST return `x`.\n",
    )
    write(
        comp / "interface" / "library.md",
        "# Library\n"
        "\n"
        "```\n"
        "quxify(x)\n"
        "```\n",
    )
    write(comp / "constraints.md", "# Constraints\n\nNone.\n")
    write(
        comp / "acceptance" / "AC-QUX-001.md",
        "# AC-QUX-001\n"
        "\n"
        "Covers: R-QUX-001\n"
        "Kind: generated-test\n"
        "\n"
        "```gherkin\n"
        "Given a qux\n"
        "When quxify is called with 3\n"
        "Then it returns 3\n"
        "```\n",
    )
    write(
        repo_root / "gen" / "qux" / "qux.py",
        "def quxify(x):\n"
        "    return x\n",
    )
    write(
        repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        assembler_source(),
    )
    write(repo_root / "gen" / "test-probe" / "test_probe.py", probe_source())


def test_generated_test_without_cache_or_author_fails(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_fixture(repo_root)

    cached = repo_root / "verification" / "qux" / "generated-test" / "test_ac_qux_001.py"
    assert not cached.exists()

    report = verifier_orchestrator.verify("comp-qux", repo_root, judge=None, test_author=None)

    criteria = list(field(report, "criteria"))
    matching = [c for c in criteria if field(c, "id") == "AC-QUX-001"]
    assert len(matching) == 1, criteria
    entry = matching[0]

    assert field(entry, "kind") == "generated-test"
    assert field(entry, "result") != "skipped"
    assert field(entry, "result") == "fail"
    assert field(entry, "failure_origin") == "test"

    assert field(report, "overall") == "fail"