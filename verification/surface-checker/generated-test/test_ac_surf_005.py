# hotdocs-criterion: sha256:939637d98db43bad9ec5bd593532f3e0bb10cc66fd97a0d0ee4709582ea08fd0
import sys
from pathlib import Path

import surface_checker


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


FENCE = "`" * 3


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def build_repo(repo_root, names, interface_lines):
    repo_root.mkdir(parents=True, exist_ok=True)

    # Planted python adapter, so no criterion depends on the tool's own.
    python_adapter = (
        "import sys\n"
        "from pathlib import Path\n"
        "\n"
        "\n"
        "def provision(repo_root):\n"
        "    return {\"ok\": True, \"reason\": \"\", \"versions\": {}, \"lockfile_sha256\": None,\n"
        "            \"interpreter\": sys.executable}\n"
    )
    write(repo_root / "gen" / "kind-python" / "kind_python.py", python_adapter)
    write(
        repo_root / "specs" / "architecture" / "asset-kind-python.md",
        "# Asset kind: python\n",
    )

    # Planted fake kind.
    write(
        repo_root / "specs" / "architecture" / "asset-kind-fake.md",
        "# Asset kind: fake\n",
    )
    fake_adapter = (
        "KIND = \"fake\"\n"
        "\n"
        "\n"
        "def surface(asset_file):\n"
        "    return {\"names\": " + repr(list(names)) + "}\n"
        "\n"
        "\n"
        "def provision(repo_root):\n"
        "    return {\"ok\": True, \"reason\": \"\", \"versions\": {}, \"lockfile_sha256\": None,\n"
        "            \"interpreter\": None}\n"
    )
    write(repo_root / "gen" / "kind-fake" / "kind_fake.py", fake_adapter)

    # The component.
    comp_dir = repo_root / "specs" / "components" / "widget"
    component_md = (
        "---\n"
        "id: comp-widget\n"
        "title: Widget\n"
        "status: draft\n"
        "owners: [test-team]\n"
        "depends_on: []\n"
        "assets: [fake:static/app.js]\n"
        "---\n"
        "\n"
        "# Widget\n"
    )
    write(comp_dir / "component.md", component_md)
    write(comp_dir / "interface" / "library.md", "# Library\n")
    interface_text = (
        "# app.js\n"
        "\n"
        + FENCE + "\n"
        + "".join(line + "\n" for line in interface_lines)
        + FENCE + "\n"
    )
    write(comp_dir / "interface" / "assets" / "app.js.md", interface_text)

    # The candidate code and its asset.
    write(repo_root / "gen" / "widget" / "widget.py", "X = 1\n")
    write(repo_root / "gen" / "widget" / "static" / "app.js", "// any text\n")
    return repo_root


def normalize(findings):
    return [{"kind": field(f, "kind"), "message": field(f, "message")} for f in findings]


def test_missing_stated_names_reported_sorted_and_distinct(tmp_path):
    repo_root = build_repo(
        tmp_path / "repo1",
        ["a", "b"],
        [
            "export function zeta(y, z)",
            "export function a(x)",
            "export const b",
            "export function c()",
            "export function c(q)",
        ],
    )
    report = surface_checker.check_surface("comp-widget", repo_root)
    assert field(report, "ok") is False
    assert normalize(field(report, "findings")) == [
        {"kind": "asset_name_missing",
         "message": "static/app.js has no c, which its interface states"},
        {"kind": "asset_name_missing",
         "message": "static/app.js has no zeta, which its interface states"},
    ]


def test_all_stated_names_provided_is_ok(tmp_path):
    repo_root = build_repo(
        tmp_path / "repo2",
        ["a", "b"],
        ["export function a(x)"],
    )
    report = surface_checker.check_surface("comp-widget", repo_root)
    assert field(report, "ok") is True
    assert list(field(report, "findings")) == []


def test_names_without_parenthesis_are_whole_last_token(tmp_path):
    repo_root = build_repo(
        tmp_path / "repo3",
        ["--color-text", ".tone-ok", "$defs/asset", "--ulimit=nofile"],
        [
            "--color-text",
            ".tone-ok",
            "$defs/asset",
            "--ulimit=nofile",
            "view nodes(id, kind)",
        ],
    )
    report = surface_checker.check_surface("comp-widget", repo_root)
    assert field(report, "ok") is False
    assert normalize(field(report, "findings")) == [
        {"kind": "asset_name_missing",
         "message": "static/app.js has no nodes, which its interface states"},
    ]