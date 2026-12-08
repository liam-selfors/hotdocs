# hotdocs-criterion: sha256:339bf18befb3837dd9d487ab4eee8cf33b17c64e6e5a2a0d18b729d8101be0cf
import sys
from pathlib import Path

import surface_checker


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def component_md(cid, depends_on):
    return (
        "---\n"
        + "id: " + cid + "\n"
        + "title: " + cid + "\n"
        + "status: draft\n"
        + "owners: [test-team]\n"
        + "depends_on: [" + ", ".join(depends_on) + "]\n"
        + "---\n"
        + "\n"
        + "# " + cid + "\n"
    )


def build_repo(repo_root):
    repo_root = Path(repo_root)

    # Planted python adapter so no criterion depends on the tool's own.
    write(
        repo_root / "gen" / "kind-python" / "kind_python.py",
        "import sys\n"
        "from pathlib import Path\n"
        "\n"
        "\n"
        "def provision(repo_root):\n"
        "    return {\"ok\": True, \"reason\": \"\", \"versions\": {}, \"lockfile_sha256\": None,\n"
        "            \"interpreter\": sys.executable}\n",
    )

    # comp-widget: the candidate
    write(
        repo_root / "specs" / "components" / "widget" / "component.md",
        component_md("comp-widget", ["comp-bar", "comp-baz"]),
    )
    write(
        repo_root / "specs" / "components" / "widget" / "interface" / "library.md",
        "# Library\n",
    )
    write(
        repo_root / "gen" / "widget" / "widget.py",
        "import importlib.util\n"
        "from pathlib import Path\n"
        "\n"
        "\n"
        "def _load_dep(repo_root, slug):\n"
        "    path = Path(repo_root) / \"gen\" / slug / (slug + \".py\")\n"
        "    spec = importlib.util.spec_from_file_location(slug, path)\n"
        "    module = importlib.util.module_from_spec(spec)\n"
        "    spec.loader.exec_module(module)\n"
        "    return module\n"
        "\n"
        "\n"
        "def one(repo_root):\n"
        "    mod = _load_dep(repo_root, 'bar')\n"
        "    value = mod.fetch_one(1)\n"
        "    mod.helper()\n"
        "    return value\n"
        "\n"
        "\n"
        "def two(repo_root):\n"
        "    mod = _load_dep(repo_root, 'baz')\n"
        "    return mod.baz_only()\n",
    )

    # comp-bar: documents fetch_one only
    write(
        repo_root / "specs" / "components" / "bar" / "component.md",
        component_md("comp-bar", []),
    )
    write(
        repo_root / "specs" / "components" / "bar" / "interface" / "library.md",
        "fetch_one(x) -> int\n",
    )
    write(
        repo_root / "gen" / "bar" / "bar.py",
        "def fetch_one(x):\n"
        "    return 1\n"
        "\n"
        "\n"
        "def helper():\n"
        "    return None\n",
    )

    # comp-baz: no interface files at all
    write(
        repo_root / "specs" / "components" / "baz" / "component.md",
        component_md("comp-baz", []),
    )
    write(
        repo_root / "gen" / "baz" / "baz.py",
        "def baz_only():\n"
        "    return 2\n",
    )
    return repo_root


def test_ac_surf_008_undocumented_names_attributed_per_dependency(tmp_path):
    repo_root = build_repo(tmp_path / "repo")
    assert not (repo_root / "specs" / "components" / "baz" / "interface").exists()

    report = surface_checker.check_surface("comp-widget", repo_root)
    findings = list(field(report, "findings"))

    kinds_messages = [(field(f, "kind"), field(f, "message")) for f in findings]

    assert kinds_messages == [
        (
            "dependency_undocumented",
            "bar does not document helper, which the candidate uses",
        )
    ], kinds_messages

    messages = [m for _, m in kinds_messages]
    # No cross-attribution of names between dependencies.
    for m in messages:
        assert not (m.startswith("bar ") and "baz_only" in m), m
        assert not (m.startswith("baz ") and ("fetch_one" in m or "helper" in m)), m
    # baz has no interface files, so no dependency_undocumented for it.
    assert not any(
        k == "dependency_undocumented" and m.startswith("baz ")
        for k, m in kinds_messages
    )

    assert field(report, "ok") is False