# hotdocs-criterion: sha256:246db4538f64cf97dadfd020beb979df3bcfe7a50e49b692f434d1d9b69f454c
"""AC-VERIFY-013: a failed compiled criterion carries failure_detail with
expected/actual as their original Python values (R-VERIFY-012)."""

import shutil
from pathlib import Path

import verifier_orchestrator


COMPONENT_ID = "comp-widget"
SLUG = "widget"
CRITERION_ID = "AC-WIDGET-001"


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
    comp = repo_root / "specs" / "components" / SLUG

    write(
        repo_root / "specs" / "glossary.md",
        "# Glossary\n\n- **Widget** - a thing with a foo.\n",
    )

    write(
        repo_root / "specs" / "product" / "widget.md",
        "---\n"
        "id: P-WIDGET\n"
        "title: Widget capability\n"
        "status: draft\n"
        "owners: [team]\n"
        "---\n"
        "\n"
        "# Widget capability\n"
        "\n"
        "Provides a widget thing.\n",
    )

    write(
        comp / "component.md",
        "---\n"
        "id: comp-widget\n"
        "title: Widget\n"
        "status: draft\n"
        "owners: [team]\n"
        "depends_on: []\n"
        "realizes: [P-WIDGET]\n"
        "---\n"
        "\n"
        "# Widget\n"
        "\n"
        "## Purpose\n"
        "\n"
        "Returns a thing whose foo is a number.\n",
    )

    write(comp / "constraints.md", "# Constraints\n\nNone.\n")

    write(
        comp / "requirements" / "R-WIDGET-001.md",
        "# R-WIDGET-001\n"
        "\n"
        "**R-WIDGET-001** - `get_thing(x)` MUST return a thing whose `foo` is 5.\n",
    )

    write(
        comp / "interface" / "library.md",
        "# Library\n"
        "\n"
        "```\n"
        "get_thing(x)\n"
        "```\n"
        "\n"
        "Returns an object with attribute `foo`.\n",
    )

    write(
        comp / "acceptance" / (CRITERION_ID + ".md"),
        "# " + CRITERION_ID + "\n"
        "\n"
        "Covers: R-WIDGET-001\n"
        "Kind: compiled\n"
        "\n"
        "```gherkin\n"
        "Given a seed is 1\n"
        "When get_thing is invoked with 1\n"
        "Then foo equals 5\n"
        "```\n",
    )

    # The generated code under test: result.foo is 3, not 5.
    write(
        repo_root / "gen" / SLUG / "widget.py",
        "class Thing:\n"
        "    def __init__(self, foo):\n"
        "        self.foo = foo\n"
        "\n"
        "    def __repr__(self):\n"
        "        return 'Thing(foo=' + repr(self.foo) + ')'\n"
        "\n"
        "\n"
        "def get_thing(x):\n"
        "    return Thing(3)\n",
    )

    # A test-probe stand-in that passes every test.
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

    # The real criterion-compiler, copied into repo_root (D339).
    src = live_root() / "pipeline" / "criterion-compiler"
    dst = repo_root / "pipeline" / "criterion-compiler"
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(src, dst, ignore=shutil.ignore_patterns("__pycache__"))


def test_failed_compiled_criterion_carries_expected_and_actual(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_fixture(repo_root)

    report = verifier_orchestrator.verify(COMPONENT_ID, repo_root, mutate=False)

    criteria = field(report, "criteria")
    matching = [c for c in criteria if field(c, "id") == CRITERION_ID]
    assert len(matching) == 1, criteria
    criterion = matching[0]

    assert field(criterion, "kind") == "compiled", criterion
    assert field(criterion, "result") == "fail", criterion

    detail = field(criterion, "failure_detail")
    assert detail is not None, criterion

    expected = field(detail, "expected")
    actual = field(detail, "actual")

    assert expected == 5, detail
    assert isinstance(expected, int) and not isinstance(expected, bool), detail
    assert actual == 3, detail
    assert isinstance(actual, int) and not isinstance(actual, bool), detail

    message = field(detail, "message")
    assert isinstance(message, str) and message, detail