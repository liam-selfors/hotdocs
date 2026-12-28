# hotdocs-criterion: sha256:1ee6a51543df2273f4a94c72d0fe9493cdecdb059412e2dea1b6a526ec470612
import sys
from pathlib import Path

import surface_checker


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def _build_repo(repo_root, surface_names, interface_lines):
    repo_root = Path(repo_root)

    # The python adapter, planted so no criterion depends on the tool's own.
    _write(
        repo_root / "gen" / "kind-python" / "kind_python.py",
        "import sys\n"
        "from pathlib import Path\n"
        "\n"
        "\n"
        "def provision(repo_root):\n"
        "    return {\"ok\": True, \"reason\": \"\", \"versions\": {}, \"lockfile_sha256\": None,\n"
        "            \"interpreter\": sys.executable}\n",
    )

    # The planted kind fake.
    _write(
        repo_root / "specs" / "architecture" / "asset-kind-fake.md",
        "# Asset kind: fake\n\nAny text.\n",
    )
    _write(
        repo_root / "gen" / "kind-fake" / "kind_fake.py",
        "KIND = \"fake\"\n"
        "\n"
        "\n"
        "def surface(asset_file):\n"
        "    return {\"names\": " + repr(list(surface_names)) + "}\n"
        "\n"
        "\n"
        "def provision(repo_root):\n"
        "    return {\"ok\": True, \"reason\": \"\", \"versions\": {}, \"lockfile_sha256\": None}\n",
    )

    # The component comp-widget.
    comp_dir = repo_root / "specs" / "components" / "widget"
    _write(
        comp_dir / "component.md",
        "---\n"
        "id: comp-widget\n"
        "title: Widget\n"
        "status: draft\n"
        "owners: [test-team]\n"
        "depends_on: []\n"
        "assets: [fake:static/app.js]\n"
        "---\n"
        "\n"
        "# Widget\n",
    )
    _write(comp_dir / "interface" / "library.md", "# Library\n")
    _write(
        comp_dir / "interface" / "assets" / "app.js.md",
        "# app.js\n"
        "\n"
        "```\n"
        + "".join(line + "\n" for line in interface_lines)
        + "```\n",
    )

    # The candidate code and its asset.
    _write(repo_root / "gen" / "widget" / "widget.py", "X = 1\n")
    _write(
        repo_root / "gen" / "widget" / "static" / "app.js",
        "export function a(x) { return x; }\nexport const b = 1;\n",
    )
    return repo_root


def _findings(report):
    return [
        {"kind": field(f, "kind"), "message": field(f, "message")}
        for f in field(report, "findings")
    ]


def test_missing_stated_names_are_findings_sorted_and_distinct(tmp_path):
    repo_root = _build_repo(
        tmp_path / "repo",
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
    assert _findings(report) == [
        {
            "kind": "asset_name_missing",
            "message": "static/app.js has no c, which its interface states",
        },
        {
            "kind": "asset_name_missing",
            "message": "static/app.js has no zeta, which its interface states",
        },
    ]


def test_provided_name_not_stated_gives_nothing(tmp_path):
    repo_root = _build_repo(
        tmp_path / "repo",
        ["a", "b"],
        ["export function a(x)"],
    )
    report = surface_checker.check_surface("comp-widget", repo_root)
    assert field(report, "ok") is True
    assert _findings(report) == []


def test_names_without_parentheses_are_whole_runs(tmp_path):
    repo_root = _build_repo(
        tmp_path / "repo",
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
    assert _findings(report) == [
        {
            "kind": "asset_name_missing",
            "message": "static/app.js has no nodes, which its interface states",
        },
    ]