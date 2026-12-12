# hotdocs-criterion: sha256:a2fa857c9e1e0cba1ecf9dac47d87f8da68eb4d3606dd1c5006a39703005e459
"""AC-COMPILE-002: an acceptance step referencing a function name that the
paired component's interface/ contract does not declare makes the
CompileReport mark that criterion status: error, naming the unresolved
reference (R-COMPILE-002)."""

from pathlib import Path

import criterion_compiler


UNDECLARED = "frobnicate"
DECLARED = "render"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


GHERKIN = (
    "Given a payload is \"x\"\n"
    "When " + UNDECLARED + " is invoked with {\"text\": payload}\n"
    "Then result equals 1\n"
)


def _build_fixture(repo_root):
    comp = repo_root / "specs" / "components" / "widget"

    _write(
        comp / "component.md",
        "---\n"
        "id: comp-widget\n"
        "title: Widget\n"
        "status: draft\n"
        "owners: [widget-team]\n"
        "depends_on: []\n"
        "sealed: true\n"
        "source_path: legacy/widget/\n"
        "---\n"
        "\n"
        "# Widget\n"
        "\n"
        "A fixture component.\n",
    )

    _write(
        comp / "requirements" / "R-WID-001.md",
        "# R-WID-001\n"
        "\n"
        "**R-WID-001** — The widget MUST render text.\n",
    )

    _write(
        comp / "interface" / "library.md",
        "# Library\n"
        "\n"
        "```\n"
        + DECLARED + "(text: str) -> str\n"
        "```\n",
    )

    _write(
        comp / "acceptance" / "AC-WID-001.md",
        "# AC-WID-001\n"
        "\n"
        "Covers: R-WID-001\n"
        "Kind: compiled\n"
        "\n"
        "```gherkin\n"
        + GHERKIN
        + "```\n",
    )


def test_compile_marks_unresolved_function_reference_as_error(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    _build_fixture(repo_root)

    report = criterion_compiler.compile(
        "comp-widget", repo_root, target="pytest", out_dir=tmp_path / "out"
    )

    outputs = field(report, "outputs")
    matching = [o for o in outputs if field(o, "criterion_id") == "AC-WID-001"]
    assert len(matching) == 1, outputs
    entry = matching[0]

    assert field(entry, "status") == "error", entry
    message = field(entry, "message")
    assert isinstance(message, str)
    assert UNDECLARED in message, message

    summary = field(report, "summary")
    assert field(summary, "errors") >= 1, summary
    assert field(summary, "compiled") == 0, summary


def test_compile_criterion_marks_unresolved_function_reference_as_error():
    criterion = criterion_compiler.ParsedCriterion(
        criterion_id="AC-WID-001",
        covers="R-WID-001",
        kind="compiled",
        gherkin=GHERKIN,
        file="specs/components/widget/acceptance/AC-WID-001.md",
    )
    surface = criterion_compiler.InterfaceSurface(
        functions={DECLARED: ["text"]},
        types={},
        module_name="widget",
    )

    result = criterion_compiler.compile_criterion(criterion, surface)

    assert field(result, "status") == "error", result
    message = field(result, "message")
    assert isinstance(message, str)
    assert UNDECLARED in message, message