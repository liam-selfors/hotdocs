# hotdocs-criterion: sha256:dbc128743cae76293e8cf09e01c5bc39aa1a3aa1bd24118996e9b85def47ecb0
from pathlib import Path

import verifier_orchestrator


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


FENCE = "`" * 3


def library_text(bare_line):
    return (
        FENCE + "\n"
        + bare_line + "\n"
        + FENCE + "\n"
        + "\n"
        + FENCE + "python\n"
        + "class Helper:\n"
        + "    def __init__(self, name):\n"
        + "        pass\n"
        + "build(x)\n"
        + FENCE + "\n"
    )


def build_fixture(repo_root):
    comp = repo_root / "specs" / "components" / "foo"
    write(
        comp / "component.md",
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [team-foo]\n"
        "depends_on: []\n"
        "realizes: [P-FOO]\n"
        "---\n"
        "\n"
        "# Foo\n"
        "\n"
        "## Purpose\n"
        "\n"
        "A fixture component.\n",
    )
    write(
        repo_root / "specs" / "product" / "foo.md",
        "---\n"
        "id: P-FOO\n"
        "title: Foo capability\n"
        "status: draft\n"
        "owners: [team-foo]\n"
        "---\n"
        "\n"
        "# P-FOO\n"
        "\n"
        "A fixture capability.\n",
    )
    write(
        comp / "requirements" / "R-FOO-001.md",
        "# R-FOO-001\n"
        "\n"
        "**R-FOO-001** - The component MUST provide run.\n",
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
        "When it is reviewed\n"
        "Then it provides run\n"
        + FENCE + "\n",
    )
    write(comp / "interface" / "library.md", library_text("run(a, b)"))
    write(repo_root / "gen" / "foo" / "foo.py", "def run(a, b):\n    return a\n")

    assembler = (
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    return {\n"
        "        'component_id': component_id,\n"
        "        'criterion_id': criterion_id,\n"
        "        'covers': 'R-FOO-001',\n"
        "        'criterion_text': 'Given the foo component When it is reviewed Then it provides run',\n"
        "        'requirement_text': 'The component MUST provide run.',\n"
        "        'interface': 'run(a, b)',\n"
        "        'glossary': '',\n"
        "        'dependency_interfaces': {},\n"
        "        'testing': '',\n"
        "        'fixtures': {},\n"
        "    }\n"
    )
    write(
        repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        assembler,
    )


def judge(bundle):
    return {"result": "pass", "rationale": "ok"}


def test_ac_verify_034(tmp_path, monkeypatch):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_fixture(repo_root)
    monkeypatch.chdir(repo_root)

    report = verifier_orchestrator.verify("comp-foo", repo_root, judge=judge)
    assert field(report, "interface_drift") is False
    assert list(field(report, "interface_drift_findings")) == []

    write(
        repo_root / "specs" / "components" / "foo" / "interface" / "library.md",
        library_text("run(a, b, c)"),
    )

    report = verifier_orchestrator.verify("comp-foo", repo_root, judge=judge)
    assert field(report, "interface_drift") is True
    assert list(field(report, "interface_drift_findings")) == [
        "run(a, b, c) is documented, but gen/foo/foo.py defines run(a, b)"
    ]
    assert field(report, "overall") == "fail"