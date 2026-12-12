# hotdocs-criterion: sha256:f9da653dfb579a0bc613b10762ac698845b822426b12335e6748558512bdd7cd
"""AC-COMPILE-010: CompileReport.gate_version is read from the module's
GATE_VERSION when the report is built, so replacing the attribute changes
the next report (R-COMPILE-010)."""

from pathlib import Path

import criterion_compiler


NEW_VERSION = "criterion-compiler@1.1.0"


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
        + "id: comp-widget\n"
        + "title: Widget\n"
        + "status: draft\n"
        + "owners: [test-team]\n"
        + "depends_on: []\n"
        + "sealed: true\n"
        + "source_path: legacy/widget/\n"
        + "---\n"
        + "\n"
        + "# Widget\n"
        + "\n"
        + "A fixture component.\n",
    )
    _write(
        comp / "requirements" / "R-WIDGET-001.md",
        "# R-WIDGET-001\n"
        + "\n"
        + "**R-WIDGET-001** — The widget MUST hold a count.\n",
    )
    _write(
        comp / "acceptance" / "AC-WIDGET-001.md",
        "# AC-WIDGET-001\n"
        + "\n"
        + "Covers: R-WIDGET-001\n"
        + "Kind: compiled\n"
        + "\n"
        + "```gherkin\n"
        + "Given a count is 1\n"
        + "Then count equals 1\n"
        + "```\n",
    )
    _write(
        comp / "interface" / "library.md",
        "# Library\n"
        + "\n"
        + "```\n"
        + "widget(count: int) -> int\n"
        + "```\n",
    )
    _write(comp / "constraints.md", "# Constraints\n\nNone.\n")


def test_ac_compile_010_gate_version_follows_module_attribute(tmp_path, monkeypatch):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    _build_fixture(repo_root)
    monkeypatch.chdir(repo_root)

    original = criterion_compiler.GATE_VERSION

    first = criterion_compiler.compile(
        "comp-widget", repo_root, target="pytest", out_dir=tmp_path / "out1"
    )
    first_version = field(first, "gate_version")
    assert first_version == original

    monkeypatch.setattr(criterion_compiler, "GATE_VERSION", NEW_VERSION)

    second = criterion_compiler.compile(
        "comp-widget", repo_root, target="pytest", out_dir=tmp_path / "out2"
    )
    second_version = field(second, "gate_version")

    assert second_version == NEW_VERSION
    assert second_version != first_version