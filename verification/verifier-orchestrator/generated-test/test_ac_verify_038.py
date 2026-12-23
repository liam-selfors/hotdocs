# hotdocs-criterion: sha256:b5d55514916bc964408c9e0a05829722c2e69a0cf843d27b81f6ae1f6d8af3e5
import sys
from pathlib import Path

import verifier_orchestrator


FENCE = "```"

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

MATCHING_SOURCE = (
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

DRIFTED_SOURCE = (
    "def run(a, b, *, repo_root=" + repr(".") + "):\n"
    "    return a\n"
    "\n"
    "\n"
    "class Helper:\n"
    "    def go(self, n):\n"
    "        return n\n"
)

UNLOADABLE_SOURCE = "import no_such_module_xyz\n"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def forget_module():
    for name in ("foo", "no_such_module_xyz"):
        sys.modules.pop(name, None)


def build_fixture(repo_root, foo_source, with_cli=False):
    repo_root = Path(repo_root)
    comp = repo_root / "specs" / "components" / "foo"
    (comp / "acceptance").mkdir(parents=True)
    (comp / "requirements").mkdir(parents=True)
    (comp / "interface").mkdir(parents=True)
    (comp / "component.md").write_text(
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [foo-team]\n"
        "depends_on: []\n"
        "realizes: [P-FOO]\n"
        "---\n"
        "\n"
        "# Foo\n"
        "\n"
        "## Purpose\n"
        "\n"
        "A fixture component.\n"
    )
    (comp / "constraints.md").write_text("# Constraints\n\nNone.\n")
    (comp / "interface" / "library.md").write_text(LIBRARY_MD)
    if with_cli:
        (comp / "interface" / "cli.md").write_text(CLI_MD)

    product = repo_root / "specs" / "product"
    product.mkdir(parents=True)
    (product / "foo.md").write_text(
        "---\n"
        "id: P-FOO\n"
        "title: Foo capability\n"
        "status: draft\n"
        "owners: [foo-team]\n"
        "---\n"
        "\n"
        "# Foo capability\n"
        "\n"
        "A fixture capability.\n"
    )
    (repo_root / "specs" / "glossary.md").write_text("# Glossary\n\n- **Foo** - a fixture.\n")

    gen = repo_root / "gen" / "foo"
    gen.mkdir(parents=True)
    (gen / "foo.py").write_text(foo_source)
    forget_module()
    return repo_root


def test_matching_interface_has_no_drift(tmp_path):
    repo_root = build_fixture(tmp_path, MATCHING_SOURCE)
    report = verifier_orchestrator.verify("comp-foo", repo_root)
    forget_module()
    assert field(report, "interface_drift") is False
    assert list(field(report, "interface_drift_findings")) == []


def test_mismatched_and_missing_callables_are_drift(tmp_path):
    repo_root = build_fixture(tmp_path, DRIFTED_SOURCE)
    report = verifier_orchestrator.verify("comp-foo", repo_root)
    forget_module()
    assert field(report, "interface_drift") is True
    assert field(report, "overall") == "fail"
    assert list(field(report, "interface_drift_findings")) == [
        "run(a, b) is documented, but gen/foo/foo.py defines run(a, b, repo_root)",
        "build(x, root) is documented, but gen/foo/foo.py does not define it",
    ]


def test_unloadable_module_is_one_finding(tmp_path):
    repo_root = build_fixture(tmp_path, UNLOADABLE_SOURCE)
    report = verifier_orchestrator.verify("comp-foo", repo_root)
    forget_module()
    assert list(field(report, "interface_drift_findings")) == [
        "gen/foo/foo.py could not be loaded: ModuleNotFoundError",
    ]


def test_cli_prints_each_distinct_finding_once(tmp_path, capsys):
    repo_root = build_fixture(tmp_path, DRIFTED_SOURCE, with_cli=True)
    code = verifier_orchestrator.main(["comp-foo", "--repo-root=" + str(repo_root)])
    forget_module()
    out = capsys.readouterr().out
    assert code == 1
    expected = (
        "  interface drift: run(a, b) is documented, but gen/foo/foo.py "
        "defines run(a, b, repo_root)"
    )
    assert out.splitlines().count(expected) == 1