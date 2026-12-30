# hotdocs-criterion: sha256:79fbf92489f142c72bb5348a99b75b36593f66b0bf948f545e3c5d1f2a2b2357
"""AC-SURF-010: check_surface decides per scope whether a name is a dependency (R-SURF-008)."""

from pathlib import Path

import surface_checker


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


PYTHON_ADAPTER = "\n".join([
    "import sys",
    "from pathlib import Path",
    "",
    "",
    "def provision(repo_root):",
    "    return {\"ok\": True, \"reason\": \"\", \"versions\": {}, \"lockfile_sha256\": None,",
    "            \"interpreter\": sys.executable}",
    "",
])


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def _build_repo(repo_root, widget_source):
    repo_root.mkdir(parents=True, exist_ok=True)
    _write(repo_root / "gen" / "kind-python" / "kind_python.py", PYTHON_ADAPTER)

    _write(
        repo_root / "specs" / "components" / "widget" / "component.md",
        "\n".join([
            "---",
            "id: comp-widget",
            "title: Widget",
            "status: draft",
            "owners: [pipeline-team]",
            "depends_on: [comp-zed]",
            "---",
            "",
            "# Widget",
            "",
        ]),
    )
    _write(
        repo_root / "specs" / "components" / "widget" / "interface" / "library.md",
        "# Library\n",
    )

    # comp-zed: a component.md and no interface/ directory at all.
    _write(
        repo_root / "specs" / "components" / "zed" / "component.md",
        "\n".join([
            "---",
            "id: comp-zed",
            "title: Zed",
            "status: draft",
            "owners: [pipeline-team]",
            "depends_on: []",
            "---",
            "",
            "# Zed",
            "",
        ]),
    )
    # gen/zed/zed.py defines nothing.
    _write(repo_root / "gen" / "zed" / "zed.py", "")

    _write(repo_root / "gen" / "widget" / "widget.py", widget_source)
    assert not (repo_root / "specs" / "components" / "zed" / "interface").exists()


def _line_of(source, needle):
    for index, line in enumerate(source.split("\n"), start=1):
        if needle in line:
            return index
    raise AssertionError("needle not found: " + repr(needle))


def _findings(repo_root):
    report = surface_checker.check_surface("comp-widget", repo_root)
    findings = list(field(report, "findings"))
    return report, findings


def _assert_findings(report, findings, expected):
    got = [(field(f, "kind"), field(f, "message")) for f in findings]
    assert got == expected
    assert field(report, "ok") is False


GUARD = [
    "try:",
    "    import zed",
    "except ImportError:",
    "    zed = None",
]


def test_module_level_guard_local_binding_and_parameter(tmp_path):
    source = "\n".join(GUARD + [
        "",
        "",
        "def guarded():",
        "    return zed.gone_a",
        "",
        "",
        "def local(tables):",
        "    zed = tables['zed']",
        "    return zed.gone_b",
        "",
        "",
        "def given(zed):",
        "    return zed.gone_c",
        "",
    ])
    repo_root = tmp_path / "repo1"
    _build_repo(repo_root, source)

    report, findings = _findings(repo_root)
    n = _line_of(source, "zed.gone_a")
    _assert_findings(report, findings, [
        ("dependency_name",
         "zed has no gone_a, which the candidate uses at widget.py:" + str(n)),
    ])


def test_module_level_guard_with_alias(tmp_path):
    source = "\n".join([
        "try:",
        "    import zed as z",
        "except ImportError:",
        "    z = None",
        "",
        "",
        "def guarded():",
        "    return z.gone_a",
        "",
        "",
        "def local(tables):",
        "    z = tables['z']",
        "    return z.gone_b",
        "",
    ])
    repo_root = tmp_path / "repo2"
    _build_repo(repo_root, source)

    report, findings = _findings(repo_root)
    n = _line_of(source, "z.gone_a")
    _assert_findings(report, findings, [
        ("dependency_name",
         "zed has no gone_a, which the candidate uses at widget.py:" + str(n)),
    ])


def test_function_level_guards_are_per_scope(tmp_path):
    source = "\n".join(
        ["def inside():"]
        + ["    " + line for line in GUARD]
        + [
            "    return zed.gone_a",
            "",
            "",
            "def renamed():",
            "    try:",
            "        import zed as z",
            "    except ImportError:",
            "        z = None",
            "    return z.gone_b",
            "",
            "",
            "def other(tables):",
            "    z = tables['z']",
            "    return z.gone_c",
            "",
        ]
    )
    repo_root = tmp_path / "repo3"
    _build_repo(repo_root, source)

    report, findings = _findings(repo_root)
    n_a = _line_of(source, "zed.gone_a")
    n_b = _line_of(source, "z.gone_b")
    _assert_findings(report, findings, [
        ("dependency_name",
         "zed has no gone_a, which the candidate uses at widget.py:" + str(n_a)),
        ("dependency_name",
         "zed has no gone_b, which the candidate uses at widget.py:" + str(n_b)),
    ])