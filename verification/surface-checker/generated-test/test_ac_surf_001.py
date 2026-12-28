# hotdocs-criterion: sha256:3967e9981059affe2e36671dd059c93faf198ee045b1d1ec247cfd1966a92e5a
"""AC-SURF-001: check_surface runs `import <module>` in a subprocess and
reports a failing import as exactly one `import_error` finding."""

import sys
from pathlib import Path

import surface_checker


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


PYTHON_ADAPTER = (
    "import sys\n"
    "from pathlib import Path\n"
    "\n"
    "\n"
    "def provision(repo_root):\n"
    "    return {\"ok\": True, \"reason\": \"\", \"versions\": {}, \"lockfile_sha256\": None,\n"
    "            \"interpreter\": sys.executable}\n"
)


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _build_repo(repo_root, widget_source):
    repo_root = Path(repo_root)
    _write(repo_root / "gen" / "kind-python" / "kind_python.py", PYTHON_ADAPTER)

    component_md = (
        "---\n"
        "id: comp-widget\n"
        "title: Widget\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "depends_on: []\n"
        "sealed: true\n"
        "source_path: legacy/widget/\n"
        "---\n"
        "\n"
        "# Widget\n"
    )
    comp_dir = repo_root / "specs" / "components" / "widget"
    _write(comp_dir / "component.md", component_md)
    _write(comp_dir / "interface" / "library.md", "# Library\n")

    # The candidate under check sits at gen/widget/widget.py; the sealed
    # source_path carries the same source so either location agrees.
    _write(repo_root / "gen" / "widget" / "widget.py", widget_source)
    _write(repo_root / "legacy" / "widget" / "widget.py", widget_source)
    return repo_root


def test_failing_import_gives_one_import_error(tmp_path):
    repo_root = _build_repo(tmp_path / "repo", "import nosuchmodule_xyz\n")

    report = surface_checker.check_surface("comp-widget", repo_root)

    assert field(report, "ok") is False
    findings = field(report, "findings")
    assert len(findings) == 1, findings
    finding = findings[0]
    assert field(finding, "kind") == "import_error"
    assert "nosuchmodule_xyz" in field(finding, "message")


def test_clean_import_with_no_dependencies_is_ok(tmp_path):
    repo_root = _build_repo(tmp_path / "repo", "X = " + repr(1) + "\n")

    report = surface_checker.check_surface("comp-widget", repo_root)

    assert field(report, "ok") is True
    assert list(field(report, "findings")) == []