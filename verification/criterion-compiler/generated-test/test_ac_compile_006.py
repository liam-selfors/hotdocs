# hotdocs-criterion: sha256:ae9b097e4425c6c3c18a38cb6a898d343c8252f8ad1bcf41e0dda882bd8c1049
"""AC-COMPILE-006: compiled output for component "widget" is written under
verification/widget/compiled/ and nowhere under specs/ (R-COMPILE-006)."""

import hashlib
from pathlib import Path

import criterion_compiler


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _build_fixture(repo_root: Path) -> None:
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
        comp / "requirements" / "R-WIDGET-001.md",
        "# R-WIDGET-001\n"
        "\n"
        "**R-WIDGET-001** \u2014 The widget MUST hold a value.\n",
    )
    _write(
        comp / "acceptance" / "AC-WIDGET-001.md",
        "# AC-WIDGET-001\n"
        "\n"
        "Covers: R-WIDGET-001\n"
        "Kind: compiled\n"
        "\n"
        "```gherkin\n"
        "Given a payload is \"hello\"\n"
        "Then value equals \"hello\"\n"
        "```\n",
    )
    _write(
        comp / "interface" / "library.md",
        "# Library\n"
        "\n"
        "No functions.\n",
    )
    _write(comp / "constraints.md", "# Constraints\n\nNone.\n")
    _write(
        repo_root / "specs" / "glossary.md",
        "# Glossary\n\n- **Widget** \u2014 a fixture component.\n",
    )


def _snapshot(root: Path) -> dict:
    out = {}
    if not root.exists():
        return out
    for p in root.rglob("*"):
        if p.is_file():
            out[p.resolve()] = hashlib.sha256(p.read_bytes()).hexdigest()
    return out


def _run_compile(repo_root: Path):
    last_exc = None
    for component_id in ("comp-widget", "widget"):
        try:
            report = criterion_compiler.compile(component_id, repo_root)
        except Exception as exc:  # try the other id form
            last_exc = exc
            continue
        outputs = list(field(report, "outputs"))
        if any(field(o, "status") == "compiled" for o in outputs):
            return report
    raise AssertionError(
        "compile produced no successful output for component widget: "
        + repr(last_exc)
    )


def _resolve(repo_root: Path, file_value: str) -> Path:
    p = Path(file_value)
    if not p.is_absolute():
        p = repo_root / p
    return p.resolve()


def test_compiled_output_written_under_verification_never_specs(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    _build_fixture(repo_root)

    specs_before = _snapshot(repo_root / "specs")
    all_before = _snapshot(repo_root)

    report = _run_compile(repo_root)

    outputs = list(field(report, "outputs"))
    summary = field(report, "summary")
    assert summary["errors"] == 0, outputs
    compiled = [o for o in outputs if field(o, "status") == "compiled"]
    assert compiled, outputs

    compiled_dir = (repo_root / "verification" / "widget" / "compiled").resolve()
    specs_dir = (repo_root / "specs").resolve()

    for entry in compiled:
        path = _resolve(repo_root, field(entry, "file"))
        assert path.is_file(), path
        assert compiled_dir in path.parents, path
        assert specs_dir not in path.parents, path

    # The criterion's own test file exists in the compiled directory.
    assert (compiled_dir / "test_ac_widget_001.py").is_file()

    # Nothing under specs/ was created, removed or modified.
    specs_after = _snapshot(repo_root / "specs")
    assert specs_after == specs_before

    # Every newly written file lies under verification/widget/compiled/.
    all_after = _snapshot(repo_root)
    new_files = [p for p in all_after if p not in all_before]
    assert new_files
    for p in new_files:
        assert compiled_dir in p.parents, p
        assert specs_dir not in p.parents, p

    # No Python test file anywhere under specs/.
    assert not list((repo_root / "specs").rglob("*.py"))