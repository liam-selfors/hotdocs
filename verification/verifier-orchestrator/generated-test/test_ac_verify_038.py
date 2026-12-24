# hotdocs-criterion: sha256:2901ae057499d4ddec8d2bb0f6d16e73d037b270c45599b09e0700c35b9eaeaa
import sys
from pathlib import Path

import verifier_orchestrator


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


COMPONENT_MD = (
    "---\n"
    "id: comp-foo\n"
    "title: Foo\n"
    "status: draft\n"
    "owners: [team]\n"
    "realizes: [P-FOO]\n"
    "---\n"
    "\n"
    "# Foo\n"
    "\n"
    "## Purpose\n"
    "\n"
    "A fixture component.\n"
)

PRODUCT_MD = (
    "---\n"
    "id: P-FOO\n"
    "title: Foo capability\n"
    "status: draft\n"
    "owners: [team]\n"
    "---\n"
    "\n"
    "# Foo capability\n"
    "\n"
    "A fixture capability.\n"
)

LIBRARY_MD = (
    "# Library\n"
    "\n"
    "```\n"
    "run(a, b)\n"
    "build(x, *, root=None)\n"
    "Helper.go(self, n)\n"
    "```\n"
)

CLI_MD = (
    "# CLI\n"
    "\n"
    "```\n"
    "run(a, b)\n"
    "```\n"
)

FOO_MATCHING = (
    "def run(a, b):\n"
    "    return a\n"
    "\n"
    "\n"
    "def build(x, *, root=None):\n"
    "    return x\n"
    "\n"
    "\n"
    "class Helper:\n"
    "    def go(self, n):\n"
    "        return n\n"
)

FOO_DRIFTED = (
    "def run(a, b, *, repo_root=\".\"):\n"
    "    return a\n"
    "\n"
    "\n"
    "class Helper:\n"
    "    def go(self, n):\n"
    "        return n\n"
)

FOO_BROKEN = "import no_such_module_xyz\n"


def build_fixture(repo_root, foo_source, with_cli=False):
    comp = repo_root / "specs" / "components" / "foo"
    (comp / "acceptance").mkdir(parents=True)
    (comp / "interface").mkdir(parents=True)
    (comp / "component.md").write_text(COMPONENT_MD, encoding="utf-8")
    (comp / "interface" / "library.md").write_text(LIBRARY_MD, encoding="utf-8")
    if with_cli:
        (comp / "interface" / "cli.md").write_text(CLI_MD, encoding="utf-8")
    product = repo_root / "specs" / "product"
    product.mkdir(parents=True)
    (product / "foo.md").write_text(PRODUCT_MD, encoding="utf-8")
    gen = repo_root / "gen" / "foo"
    gen.mkdir(parents=True)
    (gen / "foo.py").write_text(foo_source, encoding="utf-8")
    sys.modules.pop("foo", None)


def test_matching_interface_has_no_drift(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_fixture(repo_root, FOO_MATCHING)
    report = verifier_orchestrator.verify("comp-foo", repo_root)
    assert field(report, "interface_drift") is False
    assert list(field(report, "interface_drift_findings")) == []


def test_drifted_interface_reports_findings(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_fixture(repo_root, FOO_DRIFTED)
    report = verifier_orchestrator.verify("comp-foo", repo_root)
    assert field(report, "interface_drift") is True
    assert field(report, "overall") == "fail"
    assert list(field(report, "interface_drift_findings")) == [
        "run(a, b) is documented, but gen/foo/foo.py defines run(a, b, repo_root)",
        "build(x, root) is documented, but gen/foo/foo.py does not define it",
    ]


def test_unloadable_module_reports_one_finding(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_fixture(repo_root, FOO_BROKEN)
    report = verifier_orchestrator.verify("comp-foo", repo_root)
    assert list(field(report, "interface_drift_findings")) == [
        "gen/foo/foo.py could not be loaded: ModuleNotFoundError",
    ]


def test_cli_prints_each_distinct_finding_once(tmp_path, capsys):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_fixture(repo_root, FOO_DRIFTED, with_cli=True)
    code = verifier_orchestrator.main(["comp-foo", "--repo-root=" + str(repo_root)])
    out = capsys.readouterr().out
    assert code == 1
    expected = (
        "  interface drift: run(a, b) is documented, but gen/foo/foo.py "
        "defines run(a, b, repo_root)"
    )
    assert out.splitlines().count(expected) == 1