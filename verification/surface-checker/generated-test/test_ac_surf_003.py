# hotdocs-criterion: sha256:c2a95b4e30bc2eb4358bbdf87b54083f9fd70deb47baea12379e82c352c9e510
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

TOOL_USAGE_ERROR = (
    "import sys\n"
    "\n"
    "\n"
    "def main(argv):\n"
    "    print(" + repr("usage error: unknown argument") + ", file=sys.stderr)\n"
    "    return 2\n"
)

TOOL_RAISES = (
    "import sys\n"
    "\n"
    "\n"
    "def main(argv):\n"
    "    raise ValueError(" + repr("unknown argument") + ")\n"
)

LIBRARY_WITH_IMPLEMENTS = (
    "# Library\n"
    "\n"
    "One module file, `tool.py`.\n"
    "\n"
    "```\n"
    "main(argv: list[str]) -> int\n"
    "```\n"
    "\n"
    "Implements: `specs/architecture/cli-conventions.md`\n"
)

LIBRARY_WITHOUT_IMPLEMENTS = (
    "# Library\n"
    "\n"
    "One module file, `tool.py`.\n"
    "\n"
    "```\n"
    "main(argv: list[str]) -> int\n"
    "```\n"
)

COMPONENT_MD = (
    "---\n"
    "id: comp-tool\n"
    "title: Tool\n"
    "status: draft\n"
    "owners: [pipeline-team]\n"
    "depends_on: []\n"
    "---\n"
    "\n"
    "# Tool\n"
    "\n"
    "A small command-line tool.\n"
)


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def _build_repo(repo_root, tool_source, library_text):
    repo_root = Path(repo_root)
    _write(repo_root / "gen" / "kind-python" / "kind_python.py", PYTHON_ADAPTER)
    _write(
        repo_root / "specs" / "architecture" / "cli-conventions.md",
        "# CLI conventions\n\nAny text.\n",
    )
    comp = repo_root / "specs" / "components" / "tool"
    _write(comp / "component.md", COMPONENT_MD)
    _write(comp / "interface" / "library.md", library_text)
    _write(repo_root / "gen" / "tool" / "tool.py", tool_source)
    return repo_root


def test_usage_error_main_passes(tmp_path):
    repo_root = _build_repo(tmp_path / "repo", TOOL_USAGE_ERROR, LIBRARY_WITH_IMPLEMENTS)
    report = surface_checker.check_surface("comp-tool", repo_root)
    findings = list(field(report, "findings"))
    assert field(report, "ok") is True, findings
    assert findings == []


def test_raising_main_gives_one_cli_usage_finding(tmp_path):
    repo_root = _build_repo(tmp_path / "repo", TOOL_RAISES, LIBRARY_WITH_IMPLEMENTS)
    report = surface_checker.check_surface("comp-tool", repo_root)
    findings = list(field(report, "findings"))
    assert len(findings) == 1, findings
    finding = findings[0]
    assert field(finding, "kind") == "cli_usage"
    message = field(finding, "message")
    assert "exit 1" in message
    assert "traceback" in message
    assert field(report, "ok") is False


def test_raising_main_without_implements_line_passes(tmp_path):
    repo_root = _build_repo(tmp_path / "repo", TOOL_RAISES, LIBRARY_WITHOUT_IMPLEMENTS)
    report = surface_checker.check_surface("comp-tool", repo_root)
    findings = list(field(report, "findings"))
    assert field(report, "ok") is True, findings
    assert findings == []