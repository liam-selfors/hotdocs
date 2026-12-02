# hotdocs-criterion: sha256:a758101777dd9ee361a7c23011a2dc8c06500c1586bcdbd0ecc0e3b6c5b249ae
"""AC-SURF-002: dependency names are read from the syntax tree, per alias."""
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

WIDGET_COMPONENT_MD = (
    "---\n"
    "id: comp-widget\n"
    "title: Widget\n"
    "status: draft\n"
    "owners: [team]\n"
    "depends_on: [comp-bar]\n"
    "---\n"
    "\n"
    "# Widget\n"
)

BAR_COMPONENT_MD = (
    "---\n"
    "id: comp-bar\n"
    "title: Bar\n"
    "status: draft\n"
    "owners: [team]\n"
    "depends_on: []\n"
    "---\n"
    "\n"
    "# Bar\n"
)

BAR_SEALED_COMPONENT_MD = (
    "---\n"
    "id: comp-bar\n"
    "title: Bar\n"
    "status: draft\n"
    "owners: [team]\n"
    "depends_on: []\n"
    "sealed: true\n"
    "source_path: legacy/bar/\n"
    "---\n"
    "\n"
    "# Bar\n"
)

BAR_LIBRARY_MD = (
    "# Library\n"
    "\n"
    "```\n"
    "fetch_one(x)\n"
    "fetch_all()\n"
    "```\n"
)

BAR_ONE = (
    "def fetch_one(x):\n"
    "    return x\n"
)

BAR_BOTH = (
    "def fetch_one(x):\n"
    "    return x\n"
    "\n"
    "\n"
    "def fetch_all():\n"
    "    return []\n"
)

WIDGET_LOAD_DEP = (
    "import importlib.util\n"
    "from pathlib import Path\n"
    "\n"
    "\n"
    "def _load_dep(repo_root, slug):\n"
    "    path = Path(repo_root) / 'gen' / slug / (slug + '.py')\n"
    "    spec = importlib.util.spec_from_file_location(slug, str(path))\n"
    "    mod = importlib.util.module_from_spec(spec)\n"
    "    spec.loader.exec_module(mod)\n"
    "    return mod\n"
    "\n"
    "\n"
    "def run(repo_root):\n"
    "    bar_mod = _load_dep(repo_root, 'bar')\n"
    "    a = bar_mod.fetch_one(1)\n"
    "    b = bar_mod.fetch_all()\n"
    "    c = bar_mod.__name__\n"
    "    return a, b, c\n"
)


def widget_direct(last_line):
    return (
        "\"\"\"Widget module; it uses bar.gone_a() somewhere.\"\"\"\n"
        "import importlib.util\n"
        "\n"
        "# bar.gone_b is not called\n"
        "\n"
        "\n"
        "def load(directory):\n"
        "    spec = importlib.util.spec_from_file_location('bar', str(directory / 'bar.py'))\n"
        "    bar = importlib.util.module_from_spec(spec)\n"
        "    spec.loader.exec_module(bar)\n"
        "    " + last_line + "\n"
    )


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def build_repo(repo_root, widget_source, sealed_bar=False):
    write(repo_root / "gen" / "kind-python" / "kind_python.py", PYTHON_ADAPTER)
    write(repo_root / "specs" / "components" / "widget" / "component.md", WIDGET_COMPONENT_MD)
    write(repo_root / "specs" / "components" / "widget" / "interface" / "library.md", "# Library\n")
    write(repo_root / "gen" / "widget" / "widget.py", widget_source)
    if sealed_bar:
        write(repo_root / "specs" / "components" / "bar" / "component.md", BAR_SEALED_COMPONENT_MD)
        write(repo_root / "legacy" / "bar" / "bar.py", BAR_BOTH)
    else:
        write(repo_root / "specs" / "components" / "bar" / "component.md", BAR_COMPONENT_MD)
        write(repo_root / "gen" / "bar" / "bar.py", BAR_ONE)
    write(repo_root / "specs" / "components" / "bar" / "interface" / "library.md", BAR_LIBRARY_MD)
    return repo_root


def assert_one_missing_fetch_all(report):
    findings = list(field(report, "findings"))
    assert len(findings) == 1, findings
    finding = findings[0]
    assert field(finding, "kind") == "dependency_name"
    assert field(finding, "message") == "bar has no fetch_all, which the candidate uses"
    assert field(report, "ok") is False


def test_alias_from_load_helper_reports_missing_name(tmp_path):
    repo_root = build_repo(tmp_path / "repo", WIDGET_LOAD_DEP)
    report = surface_checker.check_surface("comp-widget", repo_root)
    assert_one_missing_fetch_all(report)


def test_docstring_and_comment_are_not_uses(tmp_path):
    repo_root = build_repo(tmp_path / "repo", widget_direct("return bar.fetch_one(1)"))
    report = surface_checker.check_surface("comp-widget", repo_root)
    assert field(report, "ok") is True, field(report, "findings")
    assert list(field(report, "findings")) == []


def test_module_name_use_of_missing_name_is_reported(tmp_path):
    repo_root = build_repo(tmp_path / "repo", widget_direct("return bar.fetch_all()"))
    report = surface_checker.check_surface("comp-widget", repo_root)
    assert_one_missing_fetch_all(report)


def test_sealed_dependency_checked_at_source_path(tmp_path):
    repo_root = build_repo(
        tmp_path / "repo", widget_direct("return bar.fetch_all()"), sealed_bar=True
    )
    assert not (repo_root / "gen" / "bar").exists()
    report = surface_checker.check_surface("comp-widget", repo_root)
    assert field(report, "ok") is True, field(report, "findings")
    assert list(field(report, "findings")) == []