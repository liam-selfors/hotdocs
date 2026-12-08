# hotdocs-criterion: sha256:8d043282f12a6140f0542614b9510132fcf6c88e028e7faefff834325bd003ac
import os
import sys
from pathlib import Path

import surface_checker


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


COMPONENT_MD = (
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

LIBRARY_MD = (
    "# Library\n"
    "\n"
    "```\n"
    "main(argv: list[str]) -> int\n"
    "```\n"
    "\n"
    "Implements: `specs/architecture/cli-conventions.md`\n"
)

TOOL_PY = (
    "import os\n"
    "assert os.environ.get('HOTDOCS_WRAPPED') == '1'\n"
    "\n"
    "import sys\n"
    "\n"
    "\n"
    "def main(argv):\n"
    "    if os.environ.get('HOTDOCS_WRAPPED') == '1':\n"
    "        print(" + repr("usage error: unknown argument") + ", file=sys.stderr)\n"
    "        return 2\n"
    "    return 0\n"
    "\n"
    "\n"
    "if __name__ == '__main__':\n"
    "    sys.exit(main(sys.argv[1:]))\n"
)


def _adapter_ok_source():
    return (
        "import sys\n"
        "from pathlib import Path\n"
        "\n"
        "KIND = 'python'\n"
        "\n"
        "\n"
        "def provision(repo_root):\n"
        "    return {'ok': True, 'reason': '', 'versions': {}, 'lockfile_sha256': None,\n"
        "            'interpreter': str(Path(repo_root) / " + repr("pywrap") + ")}\n"
    )


def _adapter_fail_source():
    return (
        "import sys\n"
        "from pathlib import Path\n"
        "\n"
        "KIND = 'python'\n"
        "\n"
        "\n"
        "def provision(repo_root):\n"
        "    return {'ok': False, 'reason': "
        + repr("python environment: no lock for you")
        + ", 'versions': {}, 'lockfile_sha256': None,\n"
        "            'interpreter': None}\n"
    )


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def _build_repo(repo_root, adapter_source):
    repo_root = Path(repo_root)
    _write(repo_root / "specs" / "components" / "tool" / "component.md", COMPONENT_MD)
    _write(
        repo_root / "specs" / "components" / "tool" / "interface" / "library.md",
        LIBRARY_MD,
    )
    _write(
        repo_root / "specs" / "architecture" / "cli-conventions.md",
        "# CLI Conventions\n\nPlaceholder.\n",
    )
    _write(
        repo_root / "specs" / "architecture" / "asset-kind-python.md",
        "# Asset kind: python\n\nPlaceholder.\n",
    )
    _write(repo_root / "gen" / "tool" / "tool.py", TOOL_PY)
    _write(repo_root / "gen" / "kind-python" / "kind_python.py", adapter_source)

    pywrap = repo_root / "pywrap"
    pywrap.write_text(
        "#!/bin/sh\n"
        + "HOTDOCS_WRAPPED=1 exec '" + sys.executable + "' \"$@\"\n"
    )
    os.chmod(pywrap, 0o755)
    return repo_root


def test_wrapper_interpreter_used_for_candidate_checks(tmp_path, monkeypatch):
    monkeypatch.delenv("HOTDOCS_WRAPPED", raising=False)
    repo_root = _build_repo(tmp_path / "repo", _adapter_ok_source())

    report = surface_checker.check_surface("comp-tool", repo_root)

    findings = list(field(report, "findings"))
    assert findings == []
    assert field(report, "ok") is True


def test_provision_failure_gives_single_environment_finding(tmp_path, monkeypatch):
    monkeypatch.delenv("HOTDOCS_WRAPPED", raising=False)
    repo_root = _build_repo(tmp_path / "repo", _adapter_fail_source())

    report = surface_checker.check_surface("comp-tool", repo_root)

    findings = [
        {"kind": field(f, "kind"), "message": field(f, "message")}
        for f in field(report, "findings")
    ]
    assert findings == [
        {"kind": "environment", "message": "python environment: no lock for you"}
    ]
    assert len(list(field(report, "findings"))) == 1
    assert field(report, "ok") is False