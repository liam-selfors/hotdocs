# hotdocs-criterion: sha256:f0676ef6d0c5b462230da1a8852885ff0c8a0698d8ba954ada7eba39f273ab82
import sys
from pathlib import Path

import surface_checker


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


PYTHON_ADAPTER = (
    "import sys\n"
    "from pathlib import Path\n"
    "\n"
    "\n"
    "def provision(repo_root):\n"
    "    return {\"ok\": True, \"reason\": \"\", \"versions\": {}, \"lockfile_sha256\": None,\n"
    "            \"interpreter\": sys.executable}\n"
)


def fake_adapter(kind, surface_body, provision_ok, provision_reason):
    return (
        "KIND = " + repr(kind) + "\n"
        "\n"
        "\n"
        "def surface(asset_file):\n"
        "    " + surface_body + "\n"
        "\n"
        "\n"
        "def provision(repo_root):\n"
        "    return {\"ok\": " + repr(provision_ok) + ", \"reason\": " + repr(provision_reason)
        + ", \"versions\": {}, \"lockfile_sha256\": None, \"interpreter\": None}\n"
    )


def build_repo(repo_root):
    # python adapter, planted in every repo_root
    write(repo_root / "gen" / "kind-python" / "kind_python.py", PYTHON_ADAPTER)
    write(repo_root / "specs" / "architecture" / "asset-kind-python.md", "# Python\n")

    ok_surface = "return {\"names\": [\"a\", \"b\"]}"
    write(
        repo_root / "gen" / "kind-fake" / "kind_fake.py",
        fake_adapter("fake", ok_surface, True, ""),
    )
    write(
        repo_root / "gen" / "kind-fakebad" / "kind_fakebad.py",
        fake_adapter("fakebad", "raise RuntimeError(\"boom\")", True, ""),
    )
    write(
        repo_root / "gen" / "kind-fakeoff" / "kind_fakeoff.py",
        fake_adapter("fakeoff", ok_surface, False, "fakeoff needs fakeprog >= 2"),
    )
    for kind in ("fake", "fakebad", "fakeoff"):
        write(
            repo_root / "specs" / "architecture" / ("asset-kind-" + kind + ".md"),
            "# " + kind + "\n",
        )

    comp_dir = repo_root / "specs" / "components" / "widget"
    write(
        comp_dir / "component.md",
        "---\n"
        "id: comp-widget\n"
        "title: Widget\n"
        "status: draft\n"
        "owners: [team]\n"
        "depends_on: []\n"
        "sealed: true\n"
        "source_path: legacy/widget/\n"
        "assets: [nokind_q:static/x.js, fakeoff:static/off.js, fake:static/gone.js, "
        "fake:static/noiface.js, fakebad:static/bad.js, fake:static/app.js]\n"
        "---\n"
        "\n"
        "# Widget\n",
    )
    write(comp_dir / "interface" / "library.md", "# Library\n")

    # candidate module (also at source_path so the import resolves either way)
    write(repo_root / "gen" / "widget" / "widget.py", "X = 1\n")
    write(repo_root / "legacy" / "widget" / "widget.py", "X = 1\n")

    for name in ("x.js", "off.js", "noiface.js", "bad.js", "app.js"):
        write(repo_root / "gen" / "widget" / "static" / name, "// asset " + name + "\n")

    for name in ("x.js", "off.js", "gone.js", "bad.js", "app.js"):
        write(
            comp_dir / "interface" / "assets" / (name + ".md"),
            "# " + name + "\n\n```\nexport function zz()\n```\n",
        )


def test_ac_surf_006_asset_findings_in_declaration_order(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_repo(repo_root)

    report = surface_checker.check_surface("comp-widget", repo_root)

    assert field(report, "ok") is False
    got = [(field(f, "kind"), field(f, "message")) for f in field(report, "findings")]
    assert got == [
        ("asset_error", "unknown asset kind: nokind_q"),
        ("asset_error", "static/off.js: fakeoff needs fakeprog >= 2"),
        ("asset_error", "static/gone.js: no such asset file"),
        ("asset_error", "static/noiface.js: no interface file interface/assets/noiface.js.md"),
        ("asset_error", "static/bad.js: surface failed: RuntimeError: boom"),
        ("asset_name_missing", "static/app.js has no zz, which its interface states"),
    ]