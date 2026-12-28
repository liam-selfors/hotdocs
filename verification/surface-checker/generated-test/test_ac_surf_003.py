# hotdocs-criterion: sha256:41ad042ae55788aa5077300229ed6a9b2d393686a165cd220d9823051a928dbc
import sys
from pathlib import Path

import surface_checker


IMPLEMENTS_LINE = "Implements: `specs/architecture/cli-conventions.md`"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text):
    path = Path(path)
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


GOOD_MAIN = (
    "import sys\n"
    "\n"
    "\n"
    "def main(argv):\n"
    "    print(" + repr("usage error: unknown argument") + ", file=sys.stderr)\n"
    "    return 2\n"
)


RAISING_MAIN = (
    "import sys\n"
    "\n"
    "\n"
    "def main(argv):\n"
    "    raise ValueError(" + repr("unknown argument: ") + " + str(argv[0] if argv else ''))\n"
)


def build_repo(repo_root, main_source, with_implements):
    repo_root = Path(repo_root)
    write(repo_root / "gen" / "kind-python" / "kind_python.py", PYTHON_ADAPTER)
    write(
        repo_root / "specs" / "architecture" / "cli-conventions.md",
        "# CLI conventions\n\nAny text.\n",
    )
    component_md = (
        "---\n"
        "id: comp-tool\n"
        "title: Tool\n"
        "status: draft\n"
        "owners: [test-team]\n"
        "depends_on: []\n"
        "sealed: true\n"
        "source_path: legacy/tool/\n"
        "---\n"
        "\n"
        "# Tool\n"
    )
    write(repo_root / "specs" / "components" / "tool" / "component.md", component_md)
    if with_implements:
        library = "# Library\n\nOne module file, `tool.py`.\n\n" + IMPLEMENTS_LINE + "\n"
    else:
        library = "# Library\n\nOne module file, `tool.py`.\n"
    write(
        repo_root / "specs" / "components" / "tool" / "interface" / "library.md",
        library,
    )
    write(repo_root / "gen" / "tool" / "tool.py", main_source)
    return repo_root


def test_usage_error_main_passes(tmp_path):
    repo_root = build_repo(tmp_path / "repo", GOOD_MAIN, with_implements=True)
    lines = (
        repo_root / "specs" / "components" / "tool" / "interface" / "library.md"
    ).read_text().splitlines()
    assert lines[-1] == IMPLEMENTS_LINE

    report = surface_checker.check_surface("comp-tool", repo_root)

    assert field(report, "findings") == [] or list(field(report, "findings")) == []
    assert field(report, "ok") is True


def test_raising_main_gives_one_cli_usage_finding(tmp_path):
    repo_root = build_repo(tmp_path / "repo", RAISING_MAIN, with_implements=True)

    report = surface_checker.check_surface("comp-tool", repo_root)

    findings = list(field(report, "findings"))
    assert len(findings) == 1, findings
    finding = findings[0]
    assert field(finding, "kind") == "cli_usage"
    message = field(finding, "message")
    assert "exit 1" in message, message
    assert "traceback" in message, message
    assert field(report, "ok") is False


def test_raising_main_without_implements_line_passes(tmp_path):
    repo_root = build_repo(tmp_path / "repo", RAISING_MAIN, with_implements=False)

    report = surface_checker.check_surface("comp-tool", repo_root)

    findings = list(field(report, "findings"))
    assert findings == [], findings
    assert field(report, "ok") is True