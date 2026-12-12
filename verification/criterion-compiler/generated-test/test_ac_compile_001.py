# hotdocs-criterion: sha256:081ca44a103b3e989dfd76f0050c8e41f700f6de960c1e3c56b142d9d588dff7
"""AC-COMPILE-001: an unmatched step is a located compile error, never a silent skip.

Covers: R-COMPILE-001
"""

from pathlib import Path

import criterion_compiler


SLUG = "widget"
COMPONENT_ID = "comp-widget"
CRITERION_ID = "AC-WIDGET-001"
REQUIREMENT_ID = "R-WIDGET-001"
UNMATCHED_STEP = "When a wizard appears"
UNMATCHED_LINE = 8  # line of the unmatched step in the acceptance file


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _build_fixture(repo_root):
    comp = repo_root / "specs" / "components" / SLUG
    _write(
        comp / "component.md",
        "---\n"
        "id: " + COMPONENT_ID + "\n"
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
        comp / "requirements" / (REQUIREMENT_ID + ".md"),
        "# " + REQUIREMENT_ID + "\n"
        "\n"
        "**" + REQUIREMENT_ID + "** — The widget MUST do a thing.\n",
    )
    _write(
        comp / "interface" / "library.md",
        "# Library\n"
        "\n"
        "```\n"
        "make_widget(name: str) -> dict\n"
        "```\n",
    )
    _write(comp / "constraints.md", "# Constraints\n\nNone.\n")
    acceptance_text = (
        "# " + CRITERION_ID + "\n"          # 1
        "\n"                                 # 2
        "Covers: " + REQUIREMENT_ID + "\n"   # 3
        "Kind: compiled\n"                   # 4
        "\n"                                 # 5
        "```gherkin\n"                       # 6
        'Given a payload is "x"\n'           # 7
        + UNMATCHED_STEP + "\n"              # 8
        "Then result equals 1\n"             # 9
        "```\n"                              # 10
    )
    acc_path = comp / "acceptance" / (CRITERION_ID + ".md")
    _write(acc_path, acceptance_text)
    lines = acceptance_text.split("\n")
    assert lines[UNMATCHED_LINE - 1] == UNMATCHED_STEP
    return acc_path


def _resolve_report_path(repo_root, file_value):
    p = Path(str(file_value))
    if not p.is_absolute():
        p = repo_root / p
    return p.resolve()


def _assert_located_error_message(message, line_no):
    assert isinstance(message, str)
    assert message.startswith("line " + str(line_no) + ": "), message
    assert "'" + UNMATCHED_STEP + "'" in message, message
    assert "does not match any recognized template" in message, message


def test_compile_marks_unmatched_step_as_located_error(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    acc_path = _build_fixture(repo_root)
    out_dir = tmp_path / "out"

    report = criterion_compiler.compile(
        COMPONENT_ID, repo_root, target="pytest", out_dir=out_dir
    )

    outputs = list(field(report, "outputs"))
    matching = [o for o in outputs if field(o, "criterion_id") == CRITERION_ID]
    # Not a silent skip: the criterion appears in the report.
    assert len(matching) == 1, outputs
    entry = matching[0]

    assert field(entry, "status") == "error"
    assert field(entry, "covers") == REQUIREMENT_ID
    # Names the exact acceptance file.
    assert _resolve_report_path(repo_root, field(entry, "file")) == acc_path.resolve()
    # Names the exact line and the unmatched step text.
    _assert_located_error_message(field(entry, "message"), UNMATCHED_LINE)

    summary = field(report, "summary")
    assert field(summary, "errors") >= 1

    # No compiled test file emitted for the failing criterion.
    assert not (out_dir / "test_ac_widget_001.py").exists()


def test_cli_exits_1_for_unmatched_step(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    _build_fixture(repo_root)
    out_dir = tmp_path / "out"

    code = criterion_compiler.main(
        [
            COMPONENT_ID,
            "--target=pytest",
            "--out=" + str(out_dir),
            "--repo-root=" + str(repo_root),
        ]
    )
    assert code == 1


def test_compile_criterion_unmatched_step_is_located_error():
    gherkin = (
        'Given a payload is "x"\n'   # 1
        + UNMATCHED_STEP + "\n"      # 2
        "Then result equals 1"       # 3
    )
    criterion = criterion_compiler.ParsedCriterion(
        criterion_id=CRITERION_ID,
        covers=REQUIREMENT_ID,
        kind="compiled",
        gherkin=gherkin,
        file="specs/components/widget/acceptance/AC-WIDGET-001.md",
    )

    result = criterion_compiler.compile_criterion(criterion)

    assert field(result, "status") == "error"
    _assert_located_error_message(field(result, "message"), 2)