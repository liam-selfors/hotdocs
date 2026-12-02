# hotdocs-criterion: sha256:f30ad73bba137d5d9b94d19a80b88f2cf379be7769bd9389bd6cea4a7c7d6cdd
import sys
from pathlib import Path

import surface_checker


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def component_md(comp_id, depends_on, extra_lines=()):
    lines = [
        "---",
        "id: " + comp_id,
        "title: " + comp_id,
        "status: draft",
        "owners: [pipeline-team]",
        "depends_on: [" + ", ".join(depends_on) + "]",
    ]
    lines.extend(extra_lines)
    lines.append("---")
    lines.append("")
    lines.append("# " + comp_id)
    lines.append("")
    return "\n".join(lines) + "\n"


PYTHON_ADAPTER = (
    "import sys\n"
    "from pathlib import Path\n"
    "\n"
    "\n"
    "def provision(repo_root):\n"
    "    return {\"ok\": True, \"reason\": \"\", \"versions\": {}, \"lockfile_sha256\": None,\n"
    "            \"interpreter\": sys.executable}\n"
)

WIDGET_SOURCE = (
    "try:\n"
    "    import zed\n"
    "except ImportError:\n"
    "    zed = None\n"
    "try:\n"
    "    import alpha\n"
    "except ImportError:\n"
    "    alpha = None\n"
    "\n"
    "\n"
    "def use():\n"
    "    return zed.b, zed.a, alpha.c\n"
    "\n"
    "\n"
    "def main(argv):\n"
    "    return 0\n"
)


def build_repo(repo_root):
    repo_root = Path(repo_root)

    # The python adapter every synthetic repo_root plants.
    write(repo_root / "gen" / "kind-python" / "kind_python.py", PYTHON_ADAPTER)
    write(
        repo_root / "specs" / "architecture" / "asset-kind-python.md",
        "# Asset kind: python\n",
    )
    write(
        repo_root / "specs" / "architecture" / "cli-conventions.md",
        "# CLI conventions\n",
    )

    # Dependencies: each sealed, with a module defining nothing.
    for slug in ("zed", "alpha"):
        write(
            repo_root / "specs" / "components" / slug / "component.md",
            component_md(
                "comp-" + slug,
                [],
                ["sealed: true", "source_path: legacy/" + slug + "/"],
            ),
        )
        write(
            repo_root / "specs" / "components" / slug / "interface" / "library.md",
            "# Library\n",
        )
        write(repo_root / "legacy" / slug / (slug + ".py"), "# defines nothing\n")
        write(repo_root / "gen" / slug / (slug + ".py"), "# defines nothing\n")

    # The candidate.
    write(
        repo_root / "specs" / "components" / "widget" / "component.md",
        component_md("comp-widget", ["comp-zed", "comp-alpha"]),
    )
    write(
        repo_root / "specs" / "components" / "widget" / "interface" / "library.md",
        "# Library\n\nImplements: `specs/architecture/cli-conventions.md`\n",
    )
    write(repo_root / "gen" / "widget" / "widget.py", WIDGET_SOURCE)


def test_ac_surf_004_findings_in_check_order(tmp_path):
    repo_root = tmp_path / "repo"
    build_repo(repo_root)

    report = surface_checker.check_surface("comp-widget", repo_root)

    findings = field(report, "findings")
    got = [(field(f, "kind"), field(f, "message")) for f in findings]
    assert got == [
        ("dependency_name", "zed has no a, which the candidate uses"),
        ("dependency_name", "zed has no b, which the candidate uses"),
        ("dependency_name", "alpha has no c, which the candidate uses"),
        ("cli_usage", "exit 0, no usage error line"),
    ]

    as_dict = report.to_dict()
    assert as_dict["ok"] is False
    assert [(f["kind"], f["message"]) for f in as_dict["findings"]] == got