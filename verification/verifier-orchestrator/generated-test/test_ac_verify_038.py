# hotdocs-criterion: sha256:a8b7d5965169775782b9d6eeb9498d6a5ccb0bd76c0a875a9550c53becd54d76
import sys
from pathlib import Path

import verifier_orchestrator


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


LIBRARY_MD = "\n".join([
    "# Library",
    "",
    "```",
    "run(a, b)",
    "build(x, *, root=None)",
    "Helper.go(self, n)",
    "```",
    "",
])

CLI_MD = "\n".join([
    "# CLI",
    "",
    "```",
    "run(a, b)",
    "```",
    "",
])

FIRST_SOURCE = "\n".join([
    "def run(a, b):",
    "    return a",
    "",
    "",
    "def build(x, *, root=None):",
    "    return x",
    "",
    "",
    "class Helper:",
    "    def go(self, n):",
    "        return n",
    "",
])

SECOND_SOURCE = "\n".join([
    "def run(a, b, *, repo_root=\".\"):",
    "    return a",
    "",
    "",
    "class Helper:",
    "    def go(self, n):",
    "        return n",
    "",
])

THIRD_SOURCE = "import no_such_module_xyz\n"


def build_fixture(repo_root, source, with_cli=False):
    repo_root = Path(repo_root)
    comp = repo_root / "specs" / "components" / "foo"
    (comp / "acceptance").mkdir(parents=True)
    (comp / "interface").mkdir(parents=True)
    (comp / "component.md").write_text("\n".join([
        "---",
        "id: comp-foo",
        "title: Foo",
        "status: draft",
        "owners: [team-foo]",
        "realizes: [P-FOO]",
        "---",
        "",
        "# Foo",
        "",
        "## Purpose",
        "",
        "A fixture component.",
        "",
    ]))
    product = repo_root / "specs" / "product"
    product.mkdir(parents=True)
    (product / "foo.md").write_text("\n".join([
        "---",
        "id: P-FOO",
        "title: Foo capability",
        "status: draft",
        "owners: [team-foo]",
        "---",
        "",
        "# P-FOO",
        "",
        "A fixture capability.",
        "",
    ]))
    (comp / "interface" / "library.md").write_text(LIBRARY_MD)
    if with_cli:
        (comp / "interface" / "cli.md").write_text(CLI_MD)
    gen = repo_root / "gen" / "foo"
    gen.mkdir(parents=True)
    (gen / "foo.py").write_text(source)
    return repo_root


def test_matching_interface_has_no_drift(tmp_path):
    repo_root = build_fixture(tmp_path / "repo", FIRST_SOURCE)
    report = verifier_orchestrator.verify("comp-foo", repo_root)
    assert field(report, "interface_drift") is False
    assert list(field(report, "interface_drift_findings")) == []


def test_mismatch_and_missing_are_reported(tmp_path):
    repo_root = build_fixture(tmp_path / "repo", SECOND_SOURCE)
    report = verifier_orchestrator.verify("comp-foo", repo_root)
    assert field(report, "interface_drift") is True
    assert field(report, "overall") == "fail"
    assert list(field(report, "interface_drift_findings")) == [
        "run(a, b) is documented, but gen/foo/foo.py defines run(a, b, repo_root)",
        "build(x, root) is documented, but gen/foo/foo.py does not define it",
    ]


def test_unloadable_module_is_one_finding(tmp_path):
    repo_root = build_fixture(tmp_path / "repo", THIRD_SOURCE)
    report = verifier_orchestrator.verify("comp-foo", repo_root)
    assert list(field(report, "interface_drift_findings")) == [
        "gen/foo/foo.py could not be loaded: ModuleNotFoundError",
    ]


def test_cli_prints_each_distinct_finding_once(tmp_path, capsys):
    repo_root = build_fixture(tmp_path / "repo", SECOND_SOURCE, with_cli=True)
    code = verifier_orchestrator.main(["comp-foo", "--repo-root=" + str(repo_root)])
    out = capsys.readouterr().out
    assert code == 1
    expected = (
        "  interface drift: run(a, b) is documented, "
        "but gen/foo/foo.py defines run(a, b, repo_root)"
    )
    lines = out.splitlines()
    assert lines.count(expected) == 1, out