# hotdocs-criterion: sha256:d11b6e88e121ddcd055e3f90d326643564a0f31daaaa16ad1e6cf26f5a98665f
"""AC-VERIFY-013: a failed compiled criterion carries failure_detail with
the compared values as their original Python types (R-VERIFY-012)."""

import shutil
from pathlib import Path

import verifier_orchestrator


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def live_root():
    here = Path(verifier_orchestrator.__file__).resolve().parents[1]
    return (here / "spec-bundle-assembler").resolve().parents[1]


def build_fixture(repo_root):
    # Glossary.
    write(repo_root / "specs" / "glossary.md", "# Glossary\n\n- **Widget** - a thing.\n")

    # Product capability the component realizes.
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
        "Makes widgets.\n",
    )

    comp = repo_root / "specs" / "components" / "widget"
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
        "Makes a widget whose foo is 5.\n",
    )
    write(comp / "constraints.md", "# Constraints\n\nNone.\n")
    write(
        comp / "requirements" / "R-WIDGET-001.md",
        "# R-WIDGET-001\n"
        "\n"
        "**R-WIDGET-001** - `make(seed)` MUST return an object whose `foo` is 5.\n",
    )
    write(
        comp / "interface" / "library.md",
        "# Library\n"
        "\n"
        "```\n"
        "make(seed)\n"
        "```\n"
        "\n"
        "`make` returns an object with attribute `foo`.\n",
    )
    write(
        comp / "acceptance" / "AC-WIDGET-001.md",
        "# AC-WIDGET-001\n"
        "\n"
        "Covers: R-WIDGET-001\n"
        "Kind: compiled\n"
        "\n"
        "```gherkin\n"
        "Given a seed is 1\n"
        "When make is invoked with [seed]\n"
        "Then foo equals 5\n"
        "```\n",
    )

    # Generated code under test: result.foo is 3, not 5.
    write(
        repo_root / "gen" / "widget" / "widget.py",
        "class Made:\n"
        "    def __init__(self, foo):\n"
        "        self.foo = foo\n"
        "\n"
        "\n"
        "def make(seed):\n"
        "    return Made(3)\n",
    )

    # The real criterion compiler, copied into repo_root (D339).
    src = live_root() / "pipeline" / "criterion-compiler"
    dst = repo_root / "pipeline" / "criterion-compiler"
    shutil.copytree(src, dst, ignore=shutil.ignore_patterns("__pycache__"))


def test_failed_compiled_criterion_carries_failure_detail(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_fixture(repo_root)

    report = verifier_orchestrator.verify("comp-widget", repo_root)

    criteria = field(report, "criteria")
    matching = [c for c in criteria if field(c, "id") == "AC-WIDGET-001"]
    assert len(matching) == 1, criteria
    crit = matching[0]

    assert field(crit, "kind") == "compiled"
    assert field(crit, "result") == "fail", crit

    detail = field(crit, "failure_detail")
    assert detail is not None, crit

    message = field(detail, "message")
    assert isinstance(message, str) and message.strip(), detail

    expected = field(detail, "expected")
    actual = field(detail, "actual")

    assert expected == 5, detail
    assert type(expected) is int, detail
    assert actual == 3, detail
    assert type(actual) is int, detail

    # The JSON form carries the same values.
    as_dict = report.to_dict()
    jcrit = [c for c in as_dict["criteria"] if c["id"] == "AC-WIDGET-001"][0]
    assert jcrit["result"] == "fail"
    assert jcrit["failure_detail"]["expected"] == 5
    assert jcrit["failure_detail"]["actual"] == 3