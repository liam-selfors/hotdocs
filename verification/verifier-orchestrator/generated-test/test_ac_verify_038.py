# hotdocs-criterion: sha256:242202cc8dda70b94e35c7bd6311abe08b107f1e1649b2e9da5367319083a485
import importlib.util
import sys
from pathlib import Path

import verifier_orchestrator


FENCE = "`" * 3

SOURCE_MATCHING = (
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

SOURCE_DRIFTED = (
    "def run(a, b, *, repo_root=\".\"):\n"
    "    return a\n"
    "\n"
    "\n"
    "class Helper:\n"
    "    def go(self, n):\n"
    "        return n\n"
)

SOURCE_UNLOADABLE = "import no_such_module_xyz\n"

RUN_FINDING = (
    "run(a, b) is documented, but gen/foo/foo.py defines run(a, b, repo_root)"
)
BUILD_FINDING = (
    "build(x, root) is documented, but gen/foo/foo.py does not define it"
)


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def build_fixture(repo_root, source, with_cli=False):
    repo_root = Path(repo_root)
    write(
        repo_root / "specs" / "glossary.md",
        "# Glossary\n\n- **Foo** - a fixture term.\n",
    )
    write(
        repo_root / "specs" / "product" / "foo.md",
        "---\n"
        "id: P-FOO\n"
        "title: Foo capability\n"
        "status: draft\n"
        "owners: [team]\n"
        "---\n"
        "\n"
        "# Foo capability\n"
        "\n"
        "Foo does foo things.\n",
    )
    comp = repo_root / "specs" / "components" / "foo"
    write(
        comp / "component.md",
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [team]\n"
        "depends_on: []\n"
        "realizes: [P-FOO]\n"
        "---\n"
        "\n"
        "# Foo\n"
        "\n"
        "## Purpose\n"
        "\n"
        "A fixture component.\n",
    )
    (comp / "acceptance").mkdir(parents=True, exist_ok=True)
    write(
        comp / "interface" / "library.md",
        "# Library\n"
        "\n"
        + FENCE + "\n"
        "run(a, b)\n"
        "build(x, *, root=None)\n"
        "Helper.go(self, n)\n"
        + FENCE + "\n",
    )
    if with_cli:
        write(
            comp / "interface" / "cli.md",
            "# CLI\n"
            "\n"
            + FENCE + "\n"
            "run(a, b)\n"
            + FENCE + "\n",
        )
    write(repo_root / "gen" / "foo" / "foo.py", source)
    return repo_root


def test_matching_interface_has_no_drift(tmp_path):
    repo_root = build_fixture(tmp_path / "repo", SOURCE_MATCHING)
    report = verifier_orchestrator.verify("comp-foo", repo_root)
    assert field(report, "interface_drift") is False
    assert list(field(report, "interface_drift_findings")) == []


def test_mismatch_and_missing_are_reported(tmp_path):
    repo_root = build_fixture(tmp_path / "repo", SOURCE_DRIFTED)
    report = verifier_orchestrator.verify("comp-foo", repo_root)
    assert field(report, "interface_drift") is True
    assert field(report, "overall") == "fail"
    assert list(field(report, "interface_drift_findings")) == [
        RUN_FINDING,
        BUILD_FINDING,
    ]


def test_unloadable_module_has_one_finding(tmp_path):
    repo_root = build_fixture(tmp_path / "repo", SOURCE_UNLOADABLE)
    report = verifier_orchestrator.verify("comp-foo", repo_root)
    assert list(field(report, "interface_drift_findings")) == [
        "gen/foo/foo.py could not be loaded: ModuleNotFoundError"
    ]


def test_cli_prints_each_distinct_finding_once(tmp_path, capsys):
    repo_root = build_fixture(tmp_path / "repo", SOURCE_DRIFTED, with_cli=True)
    code = verifier_orchestrator.main(
        ["comp-foo", "--repo-root=" + str(repo_root)]
    )
    out = capsys.readouterr().out
    assert code == 1
    expected_line = "  interface drift: " + RUN_FINDING
    assert out.splitlines().count(expected_line) == 1