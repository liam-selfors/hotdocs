# hotdocs-criterion: sha256:04a37de1cdafadff92f3009422f60ae371ebc5e819d42e3ba054eac7d578c894
"""AC-SURF-001: the import check (R-SURF-001).

A candidate whose module fails to import gives exactly one import_error
finding carrying the failing module's name; a candidate that imports
cleanly with no dependencies gives ok True and no findings.
"""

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
    # The python adapter every synthetic repo_root plants.
    _write(repo_root / "gen" / "kind-python" / "kind_python.py", PYTHON_ADAPTER)
    _write(
        repo_root / "specs" / "architecture" / "asset-kind-python.md",
        "# Asset kind: python\n",
    )
    # The component under test: no depends_on entries, no assets.
    _write(
        repo_root / "specs" / "components" / "widget" / "component.md",
        "---\n"
        "id: comp-widget\n"
        "title: Widget\n"
        "status: draft\n"
        "owners: [test-team]\n"
        "depends_on: []\n"
        "---\n"
        "\n"
        "# Widget\n",
    )
    _write(
        repo_root / "specs" / "components" / "widget" / "interface" / "library.md",
        "# Library\n",
    )
    _write(repo_root / "gen" / "widget" / "widget.py", widget_source)
    return repo_root


def test_import_failure_gives_one_import_error_finding(tmp_path):
    repo_root = _build_repo(tmp_path / "repo", "import nosuchmodule_xyz\n")

    report = surface_checker.check_surface("comp-widget", repo_root)

    assert field(report, "ok") is False
    findings = list(field(report, "findings"))
    assert len(findings) == 1, findings
    finding = findings[0]
    assert field(finding, "kind") == "import_error"
    assert "nosuchmodule_xyz" in field(finding, "message")


def test_clean_import_with_no_dependencies_is_ok(tmp_path):
    repo_root = _build_repo(tmp_path / "repo", "X = 1\n")

    report = surface_checker.check_surface("comp-widget", repo_root)

    assert field(report, "ok") is True
    assert list(field(report, "findings")) == []