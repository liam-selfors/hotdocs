# hotdocs-criterion: sha256:b61a51f04b091ccd24b407351caaf89873da49b8e51086a860d79b89299ac1ef
"""AC-SURF-002: dependency names are read from the syntax tree, per scope."""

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

WIDGET_LOADER = (
    "import importlib.util\n"
    "from pathlib import Path\n"
    "\n"
    "\n"
    "def _load_dep(repo_root, slug):\n"
    "    path = Path(repo_root) / \"gen\" / slug / (slug + \".py\")\n"
    "    spec = importlib.util.spec_from_file_location(slug, str(path))\n"
    "    module = importlib.util.module_from_spec(spec)\n"
    "    spec.loader.exec_module(module)\n"
    "    return module\n"
    "\n"
    "\n"
    "def run(repo_root):\n"
    "    bar_mod = _load_dep(repo_root, 'bar')\n"
    "    first = bar_mod.fetch_one(1)\n"
    "    rest = bar_mod.fetch_all()\n"
    "    return first, rest, bar_mod.__name__\n"
)

WIDGET_DIRECT = (
    "\"\"\"Widget.\n"
    "\n"
    "It uses bar.gone_a() somewhere.\n"
    "\"\"\"\n"
    "import importlib.util\n"
    "\n"
    "\n"
    "# bar.gone_b is not called\n"
    "def load(directory):\n"
    "    spec = importlib.util.spec_from_file_location('bar', str(directory / 'bar.py'))\n"
    "    bar = importlib.util.module_from_spec(spec)\n"
    "    spec.loader.exec_module(bar)\n"
    "    return bar.fetch_one(1)\n"
)

WIDGET_DIRECT_ALL = WIDGET_DIRECT.replace(
    "    return bar.fetch_one(1)\n", "    return bar.fetch_all()\n"
)


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def _line_of(source, needle):
    lines = source.splitlines()
    hits = [i + 1 for i, line in enumerate(lines) if needle in line]
    assert hits, needle
    return hits[0]


def _build(root, widget_src, sealed_bar=False):
    root.mkdir(parents=True, exist_ok=True)
    _write(root / "gen" / "kind-python" / "kind_python.py", PYTHON_ADAPTER)
    _write(
        root / "specs" / "components" / "widget" / "component.md",
        "---\n"
        "id: comp-widget\n"
        "title: Widget\n"
        "status: draft\n"
        "owners: [team]\n"
        "depends_on: [comp-bar]\n"
        "---\n"
        "\n"
        "# Widget\n",
    )
    _write(
        root / "specs" / "components" / "widget" / "interface" / "library.md",
        "# Library\n",
    )
    bar_md = (
        "---\n"
        "id: comp-bar\n"
        "title: Bar\n"
        "status: draft\n"
        "owners: [team]\n"
        "depends_on: []\n"
    )
    if sealed_bar:
        bar_md += "sealed: true\nsource_path: legacy/bar/\n"
    bar_md += "---\n\n# Bar\n"
    _write(root / "specs" / "components" / "bar" / "component.md", bar_md)
    if sealed_bar:
        _write(root / "legacy" / "bar" / "bar.py", BAR_BOTH)
    else:
        _write(root / "gen" / "bar" / "bar.py", BAR_ONE)
    _write(root / "gen" / "widget" / "widget.py", widget_src)
    assert not (root / "specs" / "components" / "bar" / "interface").exists()
    return root


def _findings(report):
    return list(field(report, "findings"))


def test_loader_call_binds_dependency(tmp_path):
    root = _build(tmp_path / "r1", WIDGET_LOADER)
    report = surface_checker.check_surface("comp-widget", root)
    n = _line_of(WIDGET_LOADER, "bar_mod.fetch_all")
    findings = _findings(report)
    assert len(findings) == 1, findings
    assert field(findings[0], "kind") == "dependency_name"
    assert field(findings[0], "message") == (
        "bar has no fetch_all, which the candidate uses at widget.py:" + str(n)
    )
    assert field(report, "ok") is False


def test_docstring_and_comment_are_no_use(tmp_path):
    root = _build(tmp_path / "r2", WIDGET_DIRECT)
    report = surface_checker.check_surface("comp-widget", root)
    assert _findings(report) == []
    assert field(report, "ok") is True


def test_module_from_spec_binds_dependency(tmp_path):
    root = _build(tmp_path / "r3", WIDGET_DIRECT_ALL)
    report = surface_checker.check_surface("comp-widget", root)
    n = _line_of(WIDGET_DIRECT_ALL, "return bar.fetch_all()")
    findings = _findings(report)
    assert len(findings) == 1, findings
    assert field(findings[0], "kind") == "dependency_name"
    assert field(findings[0], "message") == (
        "bar has no fetch_all, which the candidate uses at widget.py:" + str(n)
    )


def test_sealed_dependency_found_at_source_path(tmp_path):
    root = _build(tmp_path / "r4", WIDGET_DIRECT_ALL, sealed_bar=True)
    assert not (root / "gen" / "bar").exists()
    report = surface_checker.check_surface("comp-widget", root)
    assert _findings(report) == []
    assert field(report, "ok") is True