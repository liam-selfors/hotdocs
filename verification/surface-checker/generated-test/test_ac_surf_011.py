# hotdocs-criterion: sha256:196d816e127618225ccb126dab6104ddc15392d884b92f35904aaf54c2ced01f
"""AC-SURF-011: a guarded import keeps the name as the dependency, and the
finding names the first use (files as strings, then the lowest line)."""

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


WIDGET_SOURCE = (
    "try:\n"
    "    import zed\n"
    "except ImportError:\n"
    "    zed = None\n"
    "\n"
    "\n"
    "def first_use():\n"
    "    return zed.gone_a\n"
    "\n"
    "\n"
    "def second_use():\n"
    "    value = 1\n"
    "    return (value, zed.gone_a)\n"
    "\n"
    "\n"
    "def third_use():\n"
    "    value = 2\n"
    "    other = 3\n"
    "    return (value, other, zed.gone_a)\n"
)


EARLY_SOURCE = (
    "import zed\n"
    "\n"
    "\n"
    "def early_use():\n"
    "    return zed.gone_a\n"
)


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _lowest_use_line(source):
    lines = [i + 1 for i, line in enumerate(source.splitlines()) if "zed.gone_a" in line]
    assert lines, "fixture source holds no use of zed.gone_a"
    return min(lines)


def _build_repo(repo_root):
    _write(repo_root / "gen" / "kind-python" / "kind_python.py", PYTHON_ADAPTER)

    _write(
        repo_root / "specs" / "components" / "widget" / "component.md",
        "---\n"
        "id: comp-widget\n"
        "title: Widget\n"
        "status: draft\n"
        "owners: [test-team]\n"
        "depends_on: [comp-zed]\n"
        "---\n"
        "\n"
        "# Widget\n",
    )
    _write(
        repo_root / "specs" / "components" / "widget" / "interface" / "library.md",
        "# Library\n",
    )

    # comp-zed: a component.md but no interface/ directory at all.
    _write(
        repo_root / "specs" / "components" / "zed" / "component.md",
        "---\n"
        "id: comp-zed\n"
        "title: Zed\n"
        "status: draft\n"
        "owners: [test-team]\n"
        "depends_on: []\n"
        "---\n"
        "\n"
        "# Zed\n",
    )
    _write(repo_root / "gen" / "zed" / "zed.py", "")
    assert not (repo_root / "specs" / "components" / "zed" / "interface").exists()

    _write(repo_root / "gen" / "widget" / "widget.py", WIDGET_SOURCE)


def _findings(report):
    return list(field(report, "findings"))


def test_guarded_import_reports_lowest_line(tmp_path):
    repo_root = tmp_path / "repo"
    _build_repo(repo_root)

    report = surface_checker.check_surface("comp-widget", repo_root)

    findings = _findings(report)
    n = _lowest_use_line(WIDGET_SOURCE)
    expected = "zed has no gone_a, which the candidate uses at widget.py:" + str(n)
    assert len(findings) == 1, findings
    assert field(findings[0], "kind") == "dependency_name"
    assert field(findings[0], "message") == expected
    assert field(report, "ok") is False


def test_earlier_file_as_string_names_the_use(tmp_path):
    repo_root = tmp_path / "repo"
    _build_repo(repo_root)
    _write(repo_root / "gen" / "widget" / "sub" / "early.py", EARLY_SOURCE)

    report = surface_checker.check_surface("comp-widget", repo_root)

    findings = _findings(report)
    n = _lowest_use_line(EARLY_SOURCE)
    assert len(findings) == 1, findings
    assert field(findings[0], "kind") == "dependency_name"
    message = field(findings[0], "message")
    assert message.startswith("zed has no gone_a, which the candidate uses "), message
    assert message.endswith("at sub/early.py:" + str(n)), message
    assert message == "zed has no gone_a, which the candidate uses at sub/early.py:" + str(n)
    assert field(report, "ok") is False