# hotdocs-criterion: sha256:026ef62377e71e9cd8bc8e34941eeebf0c7507508b1c4c11dc67562026ccc729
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

BAR_SOURCE = (
    "def fetch_one(x):\n"
    "    return 1\n"
    "\n"
    "\n"
    "def helper():\n"
    "    return 2\n"
)

BAZ_SOURCE = (
    "def baz_only():\n"
    "    return 3\n"
)

WIDGET_SOURCE = (
    "import importlib.util\n"
    "from pathlib import Path\n"
    "\n"
    "\n"
    "def _load_dep(repo_root, slug):\n"
    "    path = Path(repo_root) / \"gen\" / slug / (slug + \".py\")\n"
    "    loader_spec = importlib.util.spec_from_file_location(slug, path)\n"
    "    loaded = importlib.util.module_from_spec(loader_spec)\n"
    "    loader_spec.loader.exec_module(loaded)\n"
    "    return loaded\n"
    "\n"
    "\n"
    "def one(repo_root):\n"
    "    mod = _load_dep(repo_root, 'bar')\n"
    "    first = mod.fetch_one(1)\n"
    "    second = mod.helper()\n"
    "    return first, second\n"
    "\n"
    "\n"
    "def two(repo_root):\n"
    "    mod = _load_dep(repo_root, 'baz')\n"
    "    return mod.baz_only()\n"
)


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _component_md(comp_id, title, depends_on):
    return (
        "---\n"
        + "id: " + comp_id + "\n"
        + "title: " + title + "\n"
        + "status: draft\n"
        + "owners: [pipeline-team]\n"
        + "depends_on: [" + ", ".join(depends_on) + "]\n"
        + "---\n"
        + "\n"
        + "# " + title + "\n"
    )


def _build_repo(repo_root):
    _write(repo_root / "gen" / "kind-python" / "kind_python.py", PYTHON_ADAPTER)

    # comp-widget, the candidate
    _write(
        repo_root / "specs" / "components" / "widget" / "component.md",
        _component_md("comp-widget", "Widget", ["comp-bar", "comp-baz"]),
    )
    _write(
        repo_root / "specs" / "components" / "widget" / "interface" / "library.md",
        "# Library\n",
    )
    _write(repo_root / "gen" / "widget" / "widget.py", WIDGET_SOURCE)

    # comp-bar, documented interface mentions only fetch_one
    _write(
        repo_root / "specs" / "components" / "bar" / "component.md",
        _component_md("comp-bar", "Bar", []),
    )
    _write(
        repo_root / "specs" / "components" / "bar" / "interface" / "library.md",
        "fetch_one(x) -> int\n",
    )
    _write(repo_root / "gen" / "bar" / "bar.py", BAR_SOURCE)

    # comp-baz, no interface files at all
    _write(
        repo_root / "specs" / "components" / "baz" / "component.md",
        _component_md("comp-baz", "Baz", []),
    )
    _write(repo_root / "gen" / "baz" / "baz.py", BAZ_SOURCE)


def _line_of(source, needle):
    hits = [i + 1 for i, line in enumerate(source.splitlines()) if needle in line]
    assert hits, needle
    return min(hits)


def test_ac_surf_008_undocumented_dependency_name_via_loader(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    _build_repo(repo_root)

    report = surface_checker.check_surface("comp-widget", repo_root)

    findings = list(field(report, "findings"))
    helper_line = _line_of(WIDGET_SOURCE, "mod.helper()")
    expected_message = (
        "bar does not document helper, which the candidate uses at widget.py:"
        + str(helper_line)
    )

    summary = [(field(f, "kind"), field(f, "message")) for f in findings]
    assert len(findings) == 1, summary
    assert field(findings[0], "kind") == "dependency_undocumented", summary
    assert field(findings[0], "message") == expected_message, summary

    for kind, message in summary:
        assert not ("baz_only" in message and message.startswith("bar ")), summary
        assert not (message.startswith("baz ") and ("fetch_one" in message or "helper" in message)), summary
        if kind == "dependency_undocumented":
            assert not message.startswith("baz "), summary

    assert field(report, "ok") is False