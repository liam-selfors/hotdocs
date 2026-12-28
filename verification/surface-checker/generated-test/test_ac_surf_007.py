# hotdocs-criterion: sha256:936fea96c2f5c121077d130370b1b2e782a27d8578eb04c8456473b0c1dd88f6
import os
import stat
import sys
from pathlib import Path

import surface_checker


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def finding_pairs(findings):
    return [{"kind": field(f, "kind"), "message": field(f, "message")} for f in findings]


TOOL_SOURCE = (
    "import os\n"
    "assert os.environ.get('HOTDOCS_WRAPPED') == '1'\n"
    "import sys\n"
    "\n"
    "\n"
    "def main(argv):\n"
    "    if os.environ.get('HOTDOCS_WRAPPED') == '1':\n"
    "        print(" + repr("usage error: unknown argument") + ", file=sys.stderr)\n"
    "        return 2\n"
    "    return 0\n"
)


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _plant_wrapper(repo_root):
    wrapper = repo_root / "pywrap"
    wrapper.write_text(
        "#!/bin/sh\n"
        + "HOTDOCS_WRAPPED=1 exec '" + sys.executable + "' \"$@\"\n",
        encoding="utf-8",
    )
    os.chmod(wrapper, 0o755)
    assert wrapper.stat().st_mode & stat.S_IXUSR
    return wrapper


def _plant_python_adapter(repo_root, ok, reason):
    if ok:
        interpreter_expr = "str(Path(repo_root) / " + repr("pywrap") + ")"
    else:
        interpreter_expr = "None"
    source = (
        "import sys\n"
        "from pathlib import Path\n"
        "\n"
        "KIND = " + repr("python") + "\n"
        "\n"
        "\n"
        "def provision(repo_root):\n"
        "    return {\"ok\": " + repr(ok) + ", \"reason\": " + repr(reason) + ", "
        "\"versions\": {}, \"lockfile_sha256\": None,\n"
        "            \"interpreter\": " + interpreter_expr + "}\n"
    )
    _write(repo_root / "gen" / "kind-python" / "kind_python.py", source)


def _build_repo(repo_root, provision_ok=True, provision_reason=""):
    _plant_wrapper(repo_root)
    _plant_python_adapter(repo_root, provision_ok, provision_reason)
    _write(repo_root / "specs" / "architecture" / "asset-kind-python.md", "# Python\n")
    _write(repo_root / "specs" / "architecture" / "cli-conventions.md", "# CLI conventions\n")
    comp_dir = repo_root / "specs" / "components" / "tool"
    _write(
        comp_dir / "component.md",
        "---\n"
        "id: comp-tool\n"
        "title: Tool\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "depends_on: []\n"
        "sealed: true\n"
        "source_path: legacy/tool/\n"
        "---\n"
        "\n"
        "# Tool\n",
    )
    _write(
        comp_dir / "interface" / "library.md",
        "# Library\n"
        "\n"
        "Implements: `specs/architecture/cli-conventions.md`\n",
    )
    _write(repo_root / "gen" / "tool" / "tool.py", TOOL_SOURCE)
    _write(repo_root / "legacy" / "tool" / "tool.py", TOOL_SOURCE)


def test_wrapper_interpreter_used_for_import_and_cli(tmp_path, monkeypatch):
    monkeypatch.delenv("HOTDOCS_WRAPPED", raising=False)
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    _build_repo(repo_root)

    report = surface_checker.check_surface("comp-tool", repo_root)

    findings = finding_pairs(field(report, "findings"))
    assert findings == []
    assert field(report, "ok") is True


def test_provision_not_ok_gives_one_environment_finding(tmp_path, monkeypatch):
    monkeypatch.delenv("HOTDOCS_WRAPPED", raising=False)
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    _build_repo(
        repo_root,
        provision_ok=False,
        provision_reason="python environment: no lock for you",
    )

    report = surface_checker.check_surface("comp-tool", repo_root)

    findings = finding_pairs(field(report, "findings"))
    assert findings == [
        {"kind": "environment", "message": "python environment: no lock for you"}
    ]
    assert field(report, "ok") is False