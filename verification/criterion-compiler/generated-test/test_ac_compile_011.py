# hotdocs-criterion: sha256:1fa88ddf423a56132c358af7d99244d32323a915933f3f395beff075f7c1f0a9
import io
import contextlib
from pathlib import Path

import criterion_compiler


COMPONENT_ID = "comp-widget"
SLUG = "widget"
CRITERION_ID = "AC-WIDGET-001"
EXPECTED_FILENAME = "test_ac_widget_001.py"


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
        "A tiny fixture component that builds boxes.\n",
    )
    _write(
        comp / "requirements" / "R-WIDGET-001.md",
        "# R-WIDGET-001\n"
        "\n"
        "**R-WIDGET-001** \u2014 The widget MUST build a box with the given width\n"
        "  and height.\n",
    )
    _write(
        comp / "constraints.md",
        "# Constraints\n"
        "\n"
        "None.\n",
    )
    _write(
        comp / "interface" / "library.md",
        "# Library\n"
        "\n"
        "```\n"
        "make_box(width: int, height: int) -> dict\n"
        "```\n"
        "\n"
        "`make_box` returns a box with `width` and `height`.\n",
    )
    _write(
        comp / "acceptance" / (CRITERION_ID + ".md"),
        "# " + CRITERION_ID + "\n"
        "\n"
        "Covers: R-WIDGET-001\n"
        "Kind: compiled\n"
        "\n"
        "```gherkin\n"
        "Given a w is 2\n"
        "When make_box is invoked with {\"width\": w, \"height\": 3}\n"
        "Then width equals 2\n"
        "```\n",
    )
    return comp


def _run_main(argv):
    out = io.StringIO()
    err = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            code = criterion_compiler.main(argv)
        except SystemExit as exc:
            code = exc.code
    return code, out.getvalue(), err.getvalue()


def _compiled_dir(repo_root):
    return repo_root / "verification" / SLUG / "compiled"


def _files_under(path):
    if not path.exists():
        return []
    return sorted(p for p in path.rglob("*") if p.is_file())


def test_unsupported_target_jest_is_usage_error_and_writes_nothing(tmp_path, capsys):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    _build_fixture(repo_root)

    code, out, err = _run_main(
        [COMPONENT_ID, "--target=jest", "--repo-root=" + str(repo_root)]
    )
    captured = capsys.readouterr()
    text = out + err + captured.out + captured.err

    assert code == 2, "expected exit code 2 for --target=jest, got " + repr(code)
    assert "jest" in text, "error output does not name 'jest': " + repr(text)
    assert _files_under(_compiled_dir(repo_root)) == [], (
        "files were written under compiled/ for an unsupported target: "
        + repr(_files_under(_compiled_dir(repo_root)))
    )
    # Never a silent fallback to pytest: no compiled test file anywhere.
    stray = [p for p in repo_root.rglob(EXPECTED_FILENAME)]
    assert stray == [], "a pytest file was emitted despite --target=jest: " + repr(stray)


def test_pytest_target_compiles_byte_identically_twice(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    _build_fixture(repo_root)

    out_file = _compiled_dir(repo_root) / EXPECTED_FILENAME

    code1, out1, err1 = _run_main(
        [COMPONENT_ID, "--target=pytest", "--repo-root=" + str(repo_root)]
    )
    assert code1 == 0, (
        "first pytest compile failed with " + repr(code1) + ": " + repr(out1 + err1)
    )
    assert out_file.is_file(), "expected compiled output at " + str(out_file)
    first = out_file.read_bytes()
    assert first.strip(), "compiled output is empty"

    code2, out2, err2 = _run_main(
        [COMPONENT_ID, "--target=pytest", "--repo-root=" + str(repo_root)]
    )
    assert code2 == 0, (
        "second pytest compile failed with " + repr(code2) + ": " + repr(out2 + err2)
    )
    assert out_file.is_file()
    second = out_file.read_bytes()

    assert first == second, "pytest output is not byte-identical across two compiles"

    # The library entry point with the default target and an explicit
    # target="pytest" produce the same bound result and the same bytes.
    report_default = criterion_compiler.compile(COMPONENT_ID, repo_root)
    third = out_file.read_bytes()
    report_explicit = criterion_compiler.compile(COMPONENT_ID, repo_root, target="pytest")
    fourth = out_file.read_bytes()

    assert first == third == fourth

    for report in (report_default, report_explicit):
        outputs = field(report, "outputs")
        entries = [o for o in outputs if field(o, "criterion_id") == CRITERION_ID]
        assert len(entries) == 1, "expected one output entry, got " + repr(outputs)
        assert field(entries[0], "status") == "compiled", repr(entries[0])
        summary = field(report, "summary")
        assert field(summary, "errors") == 0, repr(summary)
        assert field(summary, "compiled") == 1, repr(summary)

    def _norm(o):
        return (
            field(o, "criterion_id"),
            field(o, "covers"),
            field(o, "status"),
            str(field(o, "file")),
        )

    assert [_norm(o) for o in field(report_default, "outputs")] == [
        _norm(o) for o in field(report_explicit, "outputs")
    ]