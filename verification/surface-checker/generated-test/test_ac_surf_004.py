# hotdocs-criterion: sha256:d36cfa88099a4c3a76eaccee0e667af636ebee271b9e76e7a7c6a988df501328
import sys
from pathlib import Path

import surface_checker


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text):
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


def component_md(cid, depends_on, source_path):
    return (
        "---\n"
        + "id: " + cid + "\n"
        + "title: " + cid + "\n"
        + "status: draft\n"
        + "owners: [test-team]\n"
        + "depends_on: [" + ", ".join(depends_on) + "]\n"
        + "sealed: true\n"
        + "source_path: " + source_path + "\n"
        + "---\n"
        + "\n"
        + "# " + cid + "\n"
    )


WIDGET_LINES = [
    "try:",
    "    import zed",
    "except ImportError:",
    "    zed = None",
    "try:",
    "    import alpha",
    "except ImportError:",
    "    alpha = None",
    "",
    "",
    "def use():",
    "    first = zed.b",
    "    second = zed.a",
    "    third = alpha.c",
    "    return first, second, third",
    "",
    "",
    "def main(argv):",
    "    return 0",
]


def line_of(lines, needle):
    hits = [i + 1 for i, line in enumerate(lines) if needle in line]
    return min(hits)


def build_repo(repo_root):
    write(repo_root / "gen" / "kind-python" / "kind_python.py", PYTHON_ADAPTER)

    # Dependencies: sealed, module at source_path, defining nothing, no interface/.
    write(
        repo_root / "specs" / "components" / "zed" / "component.md",
        component_md("comp-zed", [], "legacy/zed/"),
    )
    write(repo_root / "legacy" / "zed" / "zed.py", "")
    write(
        repo_root / "specs" / "components" / "alpha" / "component.md",
        component_md("comp-alpha", [], "legacy/alpha/"),
    )
    write(repo_root / "legacy" / "alpha" / "alpha.py", "")

    # Candidate.
    write(
        repo_root / "specs" / "components" / "widget" / "component.md",
        component_md("comp-widget", ["comp-zed", "comp-alpha"], "legacy/widget/"),
    )
    write(
        repo_root / "specs" / "components" / "widget" / "interface" / "library.md",
        "# Library\n\nImplements: `specs/architecture/cli-conventions.md`\n",
    )
    write(repo_root / "gen" / "widget" / "widget.py", "\n".join(WIDGET_LINES) + "\n")


def test_ac_surf_004_findings_in_check_order(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_repo(repo_root)

    n_a = line_of(WIDGET_LINES, "zed.a")
    n_b = line_of(WIDGET_LINES, "zed.b")
    n_c = line_of(WIDGET_LINES, "alpha.c")

    report = surface_checker.check_surface("comp-widget", repo_root)

    findings = field(report, "findings")
    got = [(field(f, "kind"), field(f, "message")) for f in findings]
    expected = [
        ("dependency_name",
         "zed has no a, which the candidate uses at widget.py:" + str(n_a)),
        ("dependency_name",
         "zed has no b, which the candidate uses at widget.py:" + str(n_b)),
        ("dependency_name",
         "alpha has no c, which the candidate uses at widget.py:" + str(n_c)),
        ("cli_usage", "exit 0, no usage error line"),
    ]
    assert got == expected

    assert report.to_dict()["ok"] is False