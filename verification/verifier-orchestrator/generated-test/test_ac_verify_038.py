# hotdocs-criterion: sha256:38600c7fde27a3df52c876d704a287ff8853dff925a4cce946434040d3fddc72
import os
from pathlib import Path

import verifier_orchestrator


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


FENCE = "`" * 3

LIBRARY_MD = (
    "# Library\n"
    "\n"
    + FENCE + "\n"
    "run(a, b)\n"
    "build(x, *, root=None)\n"
    "Helper.go(self, n)\n"
    + FENCE + "\n"
)

CLI_MD = (
    "# CLI\n"
    "\n"
    + FENCE + "\n"
    "run(a, b)\n"
    + FENCE + "\n"
)

COMPONENT_MD = (
    "---\n"
    "id: comp-foo\n"
    "title: Foo\n"
    "status: draft\n"
    "owners: [pipeline-team]\n"
    "depends_on: []\n"
    "realizes: [P-FOO]\n"
    "---\n"
    "\n"
    "# Foo\n"
    "\n"
    "A fixture component.\n"
)

PRODUCT_MD = (
    "---\n"
    "id: P-FOO\n"
    "title: Foo capability\n"
    "status: draft\n"
    "owners: [pipeline-team]\n"
    "---\n"
    "\n"
    "# Foo capability\n"
    "\n"
    "A fixture capability.\n"
)

FIRST_SOURCE = (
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

SECOND_SOURCE = (
    "def run(a, b, *, repo_root=" + repr(".") + "):\n"
    "    return a\n"
    "\n"
    "\n"
    "class Helper:\n"
    "    def go(self, n):\n"
    "        return n\n"
)

THIRD_SOURCE = "import no_such_module_xyz\n"

RUN_FINDING = (
    "run(a, b) is documented, but gen/foo/foo.py defines run(a, b, repo_root)"
)
BUILD_FINDING = "build(x, root) is documented, but gen/foo/foo.py does not define it"


def build_fixture(repo_root, source, with_cli=False):
    repo_root = Path(repo_root)
    comp = repo_root / "specs" / "components" / "foo"
    (comp / "acceptance").mkdir(parents=True)
    (comp / "requirements").mkdir(parents=True)
    (comp / "interface").mkdir(parents=True)
    (comp / "component.md").write_text(COMPONENT_MD, encoding="utf-8")
    (comp / "interface" / "library.md").write_text(LIBRARY_MD, encoding="utf-8")
    if with_cli:
        (comp / "interface" / "cli.md").write_text(CLI_MD, encoding="utf-8")
    product = repo_root / "specs" / "product"
    product.mkdir(parents=True)
    (product / "foo.md").write_text(PRODUCT_MD, encoding="utf-8")
    (repo_root / "specs" / "glossary.md").write_text(
        "# Glossary\n\n- **Foo** - a fixture term.\n", encoding="utf-8"
    )
    gen = repo_root / "gen" / "foo"
    gen.mkdir(parents=True)
    (gen / "foo.py").write_text(source, encoding="utf-8")
    return repo_root


def test_matching_interface_has_no_drift(tmp_path):
    repo_root = build_fixture(tmp_path / "repo", FIRST_SOURCE)
    report = verifier_orchestrator.verify("comp-foo", repo_root)
    assert field(report, "interface_drift") is False
    assert list(field(report, "interface_drift_findings")) == []


def test_mismatch_and_missing_are_drift(tmp_path):
    repo_root = build_fixture(tmp_path / "repo", SECOND_SOURCE)
    report = verifier_orchestrator.verify("comp-foo", repo_root)
    assert field(report, "interface_drift") is True
    assert field(report, "overall") == "fail"
    assert list(field(report, "interface_drift_findings")) == [
        RUN_FINDING,
        BUILD_FINDING,
    ]


def test_unloadable_module_is_one_finding(tmp_path):
    repo_root = build_fixture(tmp_path / "repo", THIRD_SOURCE)
    report = verifier_orchestrator.verify("comp-foo", repo_root)
    assert list(field(report, "interface_drift_findings")) == [
        "gen/foo/foo.py could not be loaded: ModuleNotFoundError"
    ]
    assert field(report, "interface_drift") is True


def test_cli_prints_each_distinct_finding_once(tmp_path, capsys):
    repo_root = build_fixture(tmp_path / "repo", SECOND_SOURCE, with_cli=True)
    code = verifier_orchestrator.main(["comp-foo", "--repo-root=" + str(repo_root)])
    out = capsys.readouterr().out
    assert code == 1
    expected = "  interface drift: " + RUN_FINDING
    lines = out.splitlines()
    assert lines.count(expected) == 1, out