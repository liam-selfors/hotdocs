# hotdocs-criterion: sha256:0046954fcfbd7ec8847d967b94482804b2ca6d34221c42059f682468bbc712ea
"""AC-COMPILE-005: compile-criteria compiles only Kind: compiled criteria and
passes through (counts as skipped, never errors on) criteria of any other kind.
"""

from pathlib import Path

import criterion_compiler


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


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
        "A tiny fixture component.\n",
    )

    _write(
        comp / "constraints.md",
        "# Constraints\n\nNone.\n",
    )

    _write(
        comp / "requirements" / "R-WID-001.md",
        "# R-WID-001\n"
        "\n"
        "**R-WID-001** — `echo` MUST return its input.\n",
    )
    _write(
        comp / "requirements" / "R-WID-002.md",
        "# R-WID-002\n"
        "\n"
        "**R-WID-002** — The widget SHOULD be pleasant to use.\n",
    )

    _write(
        comp / "interface" / "library.md",
        "# Library\n"
        "\n"
        "```\n"
        "echo(value: int) -> dict\n"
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
        "Given a payload is 1\n"
        "When echo is invoked with {\"value\": payload}\n"
        "Then status equals 1\n"
        "```\n",
    )

    _write(
        comp / "acceptance" / "AC-WID-002.md",
        "# AC-WID-002\n"
        "\n"
        "Covers: R-WID-002\n"
        "Kind: llm-judge\n"
        "\n"
        "```gherkin\n"
        "Given a developer reads the widget documentation\n"
        "When they try to use the widget for the first time\n"
        "Then they find it pleasant and unsurprising\n"
        "```\n",
    )


def test_ac_compile_005_llm_judge_passed_through_compiled_emitted(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    _build_fixture(repo_root)
    out_dir = tmp_path / "out"

    report = criterion_compiler.compile(
        "comp-widget", repo_root, target="pytest", out_dir=out_dir
    )

    summary = field(report, "summary")
    outputs = field(report, "outputs")

    # The llm-judge criterion is counted as skipped, not as an error.
    assert field(summary, "skipped_non_compiled_kind") == 1, summary
    assert field(summary, "errors") == 0, (summary, outputs)
    assert field(summary, "compiled") == 1, (summary, outputs)

    # No output entry reports an error at all, in particular not for AC-WID-002.
    for entry in outputs:
        assert field(entry, "status") != "error", entry
        assert not (
            field(entry, "criterion_id") == "AC-WID-002"
            and field(entry, "status") == "error"
        ), entry

    # The compiled criterion produced an emitted test file.
    compiled_entries = [
        e for e in outputs if field(e, "criterion_id") == "AC-WID-001"
    ]
    assert len(compiled_entries) == 1, outputs
    entry = compiled_entries[0]
    assert field(entry, "status") == "compiled", entry
    assert field(entry, "covers") == "R-WID-001", entry

    entry_file = Path(field(entry, "file"))
    if not entry_file.is_absolute():
        entry_file = repo_root / entry_file
    assert entry_file.is_file(), entry_file
    assert entry_file.name == "test_ac_wid_001.py", entry_file

    emitted = out_dir / "test_ac_wid_001.py"
    assert emitted.is_file(), sorted(p.name for p in out_dir.glob("*"))
    assert emitted.read_text(encoding="utf-8").strip() != ""

    # Nothing was emitted for the llm-judge criterion.
    assert not (out_dir / "test_ac_wid_002.py").exists()