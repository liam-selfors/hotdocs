# hotdocs-criterion: sha256:8b7f32c5686d787fa3f8d461d4a36c21dd83569f57fae219e99f0956e30f6015
"""AC-VERIFY-013: a failed compiled criterion carries failure_detail with
expected/actual as their original Python values (R-VERIFY-012)."""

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
    comp = repo_root / "specs" / "components" / "qux"

    write(
        repo_root / "specs" / "glossary.md",
        "# Glossary\n\n- **Thing** - a value with a foo field.\n",
    )

    write(
        repo_root / "specs" / "product" / "qux.md",
        "---\n"
        "id: P-QUX\n"
        "title: Qux capability\n"
        "status: draft\n"
        "owners: [team]\n"
        "---\n"
        "\n"
        "# Qux capability\n"
        "\n"
        "Users get things.\n",
    )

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
        "Makes things.\n",
    )

    write(
        comp / "requirements" / "R-QUX-001.md",
        "# R-QUX-001\n"
        "\n"
        "**R-QUX-001** - `make_thing(x)` MUST return an object whose `foo` is 5.\n",
    )

    write(
        comp / "interface" / "library.md",
        "# Library\n"
        "\n"
        "```\n"
        "make_thing(x)\n"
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
        "When make_thing is invoked with seed\n"
        "Then foo equals 5\n"
        "```\n",
    )

    # Generated code under test: result.foo is 3, not 5.
    write(
        repo_root / "gen" / "qux" / "qux.py",
        "from types import SimpleNamespace\n"
        "\n"
        "\n"
        "def make_thing(x):\n"
        "    return SimpleNamespace(foo=3)\n",
    )

    # spec-bundle-assembler stand-in.
    bundle = {
        "component_id": "comp-qux",
        "criterion_id": "AC-QUX-001",
        "covers": "R-QUX-001",
        "criterion_text": "Given a seed is 1\nWhen make_thing is invoked with seed\nThen foo equals 5",
        "requirement_text": "make_thing(x) MUST return an object whose foo is 5.",
        "interface": "make_thing(x)",
        "glossary": "Glossary",
        "dependency_interfaces": {},
        "testing": "",
        "fixtures": {},
    }
    write(
        repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    bundle = dict(" + repr(bundle) + ")\n"
        "    bundle['component_id'] = component_id\n"
        "    bundle['criterion_id'] = criterion_id\n"
        "    return bundle\n",
    )

    # test-probe stand-in: always ok, no findings.
    write(
        repo_root / "gen" / "test-probe" / "test_probe.py",
        "class _Report:\n"
        "    def __init__(self):\n"
        "        self.ok = True\n"
        "        self.findings = []\n"
        "\n"
        "    def to_dict(self):\n"
        "        return {'ok': True, 'findings': []}\n"
        "\n"
        "\n"
        "def probe(test_source, criterion_bundle, module_name, **kwargs):\n"
        "    return _Report()\n",
    )

    # The real criterion-compiler, copied into repo_root.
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
    crit = matches[0]

    assert field(crit, "kind") == "compiled"
    assert field(crit, "result") == "fail", crit

    detail = field(crit, "failure_detail")
    assert detail is not None, crit

    expected = field(detail, "expected")
    actual = field(detail, "actual")

    assert expected == 5, detail
    assert actual == 3, detail
    # Original Python types, never pytest's rendered strings.
    assert type(expected) is int, detail
    assert type(actual) is int, detail

    message = field(detail, "message")
    assert isinstance(message, str) and message.strip(), detail