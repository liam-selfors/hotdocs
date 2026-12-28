# hotdocs-criterion: sha256:4e461535d6509eec9cb230b229b913a6cd733a6ef21ed0497d6efd621fafbfa1
import os
from pathlib import Path

import verifier_orchestrator


FENCE = "`" * 3


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def build_fixture(repo_root, module_source, with_cli=False):
    comp = repo_root / "specs" / "components" / "foo"
    write(
        comp / "component.md",
        "---\n"
        + "id: comp-foo\n"
        + "title: Foo\n"
        + "status: draft\n"
        + "owners: [team-foo]\n"
        + "depends_on: []\n"
        + "---\n"
        + "\n"
        + "# Foo\n"
        + "\n"
        + "## Purpose\n"
        + "\n"
        + "A fixture component.\n",
    )
    (comp / "acceptance").mkdir(parents=True, exist_ok=True)
    write(
        comp / "interface" / "library.md",
        "# Library\n"
        + "\n"
        + FENCE + "\n"
        + "run(a, b)\n"
        + "build(x, *, root=None)\n"
        + "Helper.go(self, n)\n"
        + FENCE + "\n",
    )
    if with_cli:
        write(
            comp / "interface" / "cli.md",
            "# CLI\n"
            + "\n"
            + FENCE + "\n"
            + "run(a, b)\n"
            + FENCE + "\n",
        )
    write(repo_root / "specs" / "glossary.md", "# Glossary\n")
    write(repo_root / "gen" / "foo" / "foo.py", module_source)


MATCHING_SOURCE = (
    "def run(a, b):\n"
    + "    return None\n"
    + "\n"
    + "\n"
    + "def build(x, *, root=None):\n"
    + "    return None\n"
    + "\n"
    + "\n"
    + "class Helper:\n"
    + "    def go(self, n):\n"
    + "        return n\n"
)

DRIFTED_SOURCE = (
    "def run(a, b, *, repo_root=" + repr(".") + "):\n"
    + "    return None\n"
    + "\n"
    + "\n"
    + "class Helper:\n"
    + "    def go(self, n):\n"
    + "        return n\n"
)

RUN_FINDING = (
    "run(a, b) is documented, but gen/foo/foo.py defines run(a, b, repo_root)"
)
BUILD_FINDING = "build(x, root) is documented, but gen/foo/foo.py does not define it"


def test_matching_module_has_no_drift(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_fixture(repo_root, MATCHING_SOURCE)
    report = verifier_orchestrator.verify("comp-foo", repo_root)
    assert field(report, "interface_drift") is False
    assert list(field(report, "interface_drift_findings")) == []


def test_drifted_module_reports_findings(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_fixture(repo_root, DRIFTED_SOURCE)
    report = verifier_orchestrator.verify("comp-foo", repo_root)
    assert field(report, "interface_drift") is True
    assert field(report, "overall") == "fail"
    assert list(field(report, "interface_drift_findings")) == [
        RUN_FINDING,
        BUILD_FINDING,
    ]


def test_unloadable_module_reports_one_finding(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_fixture(repo_root, "import no_such_module_xyz\n")
    report = verifier_orchestrator.verify("comp-foo", repo_root)
    assert list(field(report, "interface_drift_findings")) == [
        "gen/foo/foo.py could not be loaded: ModuleNotFoundError"
    ]


def test_main_prints_each_distinct_finding_once(tmp_path, capsys):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_fixture(repo_root, DRIFTED_SOURCE, with_cli=True)
    code = verifier_orchestrator.main(["comp-foo", "--repo-root=" + str(repo_root)])
    out = capsys.readouterr().out
    assert code == 1
    expected_line = "  interface drift: " + RUN_FINDING
    lines = out.splitlines()
    assert lines.count(expected_line) == 1, out