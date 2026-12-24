# hotdocs-criterion: sha256:4ae24f28844c370136166dfdf5729d0868107ec70f4abd8b58cb007948d33547
"""AC-VERIFY-013: a failed compiled criterion carries failure_detail with
expected and actual as their original Python values (R-VERIFY-012)."""

import shutil
from pathlib import Path

import verifier_orchestrator


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def live_root():
    return (
        Path(verifier_orchestrator.__file__).resolve().parents[1]
        / "spec-bundle-assembler"
    ).resolve().parents[1]


def build_fixture(repo_root):
    slug = "qux"
    comp = repo_root / "specs" / "components" / slug

    write(
        repo_root / "specs" / "glossary.md",
        "# Glossary\n\n- **Widget** - the value compute_widget returns.\n",
    )
    write(
        repo_root / "specs" / "product" / "qux-capability.md",
        "---\n"
        "id: P-QUX\n"
        "title: Qux capability\n"
        "status: draft\n"
        "owners: [team]\n"
        "---\n"
        "\n"
        "# Qux capability\n"
        "\n"
        "Qux computes widgets.\n",
    )
    write(
        comp / "component.md",
        "---\n"
        "id: comp-qux\n"
        "title: Qux\n"
        "status: draft\n"
        "owners: [team]\n"
        "realizes: [P-QUX]\n"
        "depends_on: []\n"
        "---\n"
        "\n"
        "# Qux\n"
        "\n"
        "## Purpose\n"
        "\n"
        "Computes a widget.\n",
    )
    write(comp / "constraints.md", "# Constraints\n\nNone.\n")
    write(
        comp / "requirements" / "R-QUX-001.md",
        "# R-QUX-001\n"
        "\n"
        "**R-QUX-001** - `compute_widget(x)` MUST return an object whose\n"
        "`foo` is 5.\n",
    )
    write(
        comp / "interface" / "library.md",
        "# Library\n"
        "\n"
        "```\n"
        "compute_widget(x)\n"
        "```\n"
        "\n"
        "Returns an object with attribute `foo`.\n",
    )
    write(
        comp / "acceptance" / "AC-QUX-001.md",
        "# AC-QUX-001\n"
        "\n"
        "Covers: R-QUX-001\n"
        "Kind: compiled\n"
        "\n"
        "```gherkin\n"
        "Given a seed is 1\n"
        "When compute_widget is invoked with [seed]\n"
        "Then foo equals 5\n"
        "```\n",
    )

    # The generated code under test returns foo == 3.
    write(
        repo_root / "gen" / slug / "qux.py",
        "import types\n"
        "\n"
        "\n"
        "def compute_widget(x):\n"
        "    return types.SimpleNamespace(foo=3)\n",
    )

    # Stand-in spec-bundle-assembler with the documented call signature
    # and a full CriterionBundle-shaped return.
    write(
        repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    return {\n"
        "        'component_id': component_id,\n"
        "        'criterion_id': criterion_id,\n"
        "        'covers': 'R-QUX-001',\n"
        "        'criterion_text': 'Given a seed is 1',\n"
        "        'requirement_text': 'R-QUX-001',\n"
        "        'interface': 'compute_widget(x)',\n"
        "        'glossary': '',\n"
        "        'dependency_interfaces': {},\n"
        "        'testing': '',\n"
        "        'fixtures': {},\n"
        "    }\n",
    )

    # The real criterion-compiler, copied into repo_root (D339).
    src = live_root() / "pipeline" / "criterion-compiler"
    dst = repo_root / "pipeline" / "criterion-compiler"
    shutil.copytree(
        src, dst, ignore=shutil.ignore_patterns("__pycache__", "*.pyc")
    )


def test_failed_compiled_criterion_carries_expected_and_actual(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_fixture(repo_root)

    report = verifier_orchestrator.verify("comp-qux", repo_root)

    criteria = field(report, "criteria")
    matches = [c for c in criteria if field(c, "id") == "AC-QUX-001"]
    assert len(matches) == 1, criteria
    criterion = matches[0]

    assert field(criterion, "kind") == "compiled", criterion
    assert field(criterion, "result") == "fail", criterion

    detail = field(criterion, "failure_detail")
    assert detail is not None, criterion

    expected = field(detail, "expected")
    actual = field(detail, "actual")
    assert expected == 5, detail
    assert type(expected) is int, detail
    assert actual == 3, detail
    assert type(actual) is int, detail

    message = field(detail, "message")
    assert isinstance(message, str) and message, detail