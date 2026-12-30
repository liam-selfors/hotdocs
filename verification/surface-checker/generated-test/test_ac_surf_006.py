# hotdocs-criterion: sha256:415bec6edea7ac1c5fb8129e44a8a149961eab55d50870de3e42d23395ffad38
import sys
from pathlib import Path

import surface_checker


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


PYTHON_ADAPTER = (
    "import sys\n"
    "from pathlib import Path\n"
    "\n"
    "\n"
    "def provision(repo_root):\n"
    "    return {\"ok\": True, \"reason\": \"\", \"versions\": {}, \"lockfile_sha256\": None,\n"
    "            \"interpreter\": sys.executable}\n"
)


def ok_provision():
    return (
        "def provision(repo_root):\n"
        "    return {\"ok\": True, \"reason\": \"\", \"versions\": {}, "
        "\"lockfile_sha256\": None, \"interpreter\": None}\n"
    )


def adapter_source(kind, surface_body, provision_src):
    return (
        "KIND = " + repr(kind) + "\n"
        "\n"
        "\n"
        "def surface(asset_file):\n"
        "    " + surface_body + "\n"
        "\n"
        "\n"
        + provision_src
    )


def plant_kind(repo_root, kind, source):
    module = kind.replace("-", "_")
    write(repo_root / "specs" / "architecture" / ("asset-kind-" + kind + ".md"),
          "# Asset kind " + kind + "\n")
    write(repo_root / "gen" / ("kind-" + kind) / ("kind_" + module + ".py"), source)


def build_repo(repo_root):
    repo_root = Path(repo_root)
    # python adapter, planted in every synthetic repo_root
    write(repo_root / "gen" / "kind-python" / "kind_python.py", PYTHON_ADAPTER)

    good_surface = "return {\"names\": [\"a\", \"b\"]}"
    plant_kind(repo_root, "fake",
               adapter_source("fake", good_surface, ok_provision()))
    plant_kind(repo_root, "fakebad",
               adapter_source("fakebad", "raise RuntimeError(\"boom\")", ok_provision()))
    off_provision = (
        "def provision(repo_root):\n"
        "    return {\"ok\": False, \"reason\": " + repr("fakeoff needs fakeprog >= 2")
        + ", \"versions\": {}, \"lockfile_sha256\": None, \"interpreter\": None}\n"
    )
    plant_kind(repo_root, "fakeoff",
               adapter_source("fakeoff", good_surface, off_provision))

    comp_dir = repo_root / "specs" / "components" / "widget"
    write(comp_dir / "component.md",
          "---\n"
          "id: comp-widget\n"
          "title: Widget\n"
          "status: draft\n"
          "owners: [pipeline-team]\n"
          "depends_on: []\n"
          "assets: [nokind_q:static/x.js, fakeoff:static/off.js, fake:static/gone.js, "
          "fake:static/noiface.js, fakebad:static/bad.js, fake:static/app.js]\n"
          "---\n"
          "\n"
          "# Widget\n")
    write(comp_dir / "interface" / "library.md", "# Library\n")

    code_dir = repo_root / "gen" / "widget"
    write(code_dir / "widget.py", "X = 1\n")
    for name in ["x.js", "off.js", "noiface.js", "bad.js", "app.js"]:
        write(code_dir / "static" / name, "// asset " + name + "\n")

    for name in ["x.js", "off.js", "gone.js", "bad.js", "app.js"]:
        write(comp_dir / "interface" / "assets" / (name + ".md"),
              "# " + name + "\n"
              "\n"
              "```\n"
              "export function zz()\n"
              "```\n")
    return repo_root


def test_ac_surf_006_asset_failures_in_declaration_order(tmp_path):
    repo_root = build_repo(tmp_path)

    report = surface_checker.check_surface("comp-widget", repo_root)

    assert field(report, "ok") is False
    findings = field(report, "findings")
    got = [(field(f, "kind"), field(f, "message")) for f in findings]
    expected = [
        ("asset_error", "unknown asset kind: nokind_q"),
        ("asset_error", "static/off.js: fakeoff needs fakeprog >= 2"),
        ("asset_error", "static/gone.js: no such asset file"),
        ("asset_error",
         "static/noiface.js: no interface file interface/assets/noiface.js.md"),
        ("asset_error", "static/bad.js: surface failed: RuntimeError: boom"),
        ("asset_name_missing", "static/app.js has no zz, which its interface states"),
    ]
    assert got == expected