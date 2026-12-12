# hotdocs-criterion: sha256:92339a17c8671b5bb8b9c01cead6f2e09e0619cbba3205b726811a47ea207c27
import json
import shutil
from pathlib import Path

import verifier_orchestrator


COMPONENT_MD = (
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
    "Foo builds boxes.\n"
)

PRODUCT_MD = (
    "---\n"
    "id: P-FOO\n"
    "title: Foo capability\n"
    "status: draft\n"
    "owners: [team]\n"
    "---\n"
    "\n"
    "# P-FOO\n"
    "\n"
    "Users can build boxes.\n"
)

REQUIREMENT_MD = (
    "# R-FOO-001\n"
    "\n"
    "**R-FOO-001** \u2014 `make_box(n)` MUST return a box whose `value` is `n`.\n"
)

LIBRARY_MD = (
    "# Library\n"
    "\n"
    "```\n"
    "make_box(n)\n"
    "```\n"
    "\n"
    "`make_box` returns an object whose attribute `value` is `n`.\n"
)

ACCEPTANCE_MD = (
    "# AC-FOO-001\n"
    "\n"
    "Covers: R-FOO-001\n"
    "Kind: compiled\n"
    "\n"
    "```gherkin\n"
    "Given a n is 3\n"
    "When make_box is invoked with [n]\n"
    "Then value equals 3\n"
    "```\n"
)

CONSTRAINTS_MD = "# Constraints\n\nNone.\n"

PASSING_IMPL = (
    "class Box:\n"
    "    def __init__(self, value):\n"
    "        self.value = value\n"
    "\n"
    "\n"
    "def make_box(n):\n"
    "    return Box(n)\n"
)

FAILING_IMPL = (
    "class Box:\n"
    "    def __init__(self, value):\n"
    "        self.value = value\n"
    "\n"
    "\n"
    "def make_box(n):\n"
    "    return Box(None)\n"
)


def live_root():
    return (
        Path(verifier_orchestrator.__file__).resolve().parents[1]
        / "spec-bundle-assembler"
    ).resolve().parents[1]


def build_fixture(repo_root, impl_source):
    comp = repo_root / "specs" / "components" / "foo"
    (comp / "requirements").mkdir(parents=True)
    (comp / "interface").mkdir(parents=True)
    (comp / "acceptance").mkdir(parents=True)
    (comp / "component.md").write_text(COMPONENT_MD, encoding="utf-8")
    (comp / "constraints.md").write_text(CONSTRAINTS_MD, encoding="utf-8")
    (comp / "requirements" / "R-FOO-001.md").write_text(REQUIREMENT_MD, encoding="utf-8")
    (comp / "interface" / "library.md").write_text(LIBRARY_MD, encoding="utf-8")
    (comp / "acceptance" / "AC-FOO-001.md").write_text(ACCEPTANCE_MD, encoding="utf-8")

    product = repo_root / "specs" / "product"
    product.mkdir(parents=True)
    (product / "foo.md").write_text(PRODUCT_MD, encoding="utf-8")

    gen = repo_root / "gen" / "foo"
    gen.mkdir(parents=True)
    (gen / "foo.py").write_text(impl_source, encoding="utf-8")

    src = live_root() / "pipeline" / "criterion-compiler"
    dst = repo_root / "pipeline" / "criterion-compiler"
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(src, dst, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    return repo_root


def check_usage_stderr(err):
    assert "hotdocs verify-component" in err, err
    idx = err.find("hotdocs verify")
    while idx != -1:
        assert err[idx:].startswith("hotdocs verify-component"), err
        idx = err.find("hotdocs verify", idx + 1)


def test_passing_component_json_and_text(tmp_path, capsys):
    repo_root = build_fixture(tmp_path / "repo", PASSING_IMPL)
    capsys.readouterr()

    rc = verifier_orchestrator.main(
        ["comp-foo", "--repo-root=" + str(repo_root), "--format=json"]
    )
    out = capsys.readouterr().out
    assert rc == 0, out
    report = json.loads(out)
    assert report["overall"] == "pass", out

    rc = verifier_orchestrator.main(
        ["comp-foo", "--repo-root", str(repo_root), "--format", "text"]
    )
    out = capsys.readouterr().out
    assert rc == 0, out
    lines = [line for line in out.splitlines() if line.strip()]
    assert lines, out
    assert lines[0] == "comp-foo: pass", out
    rest = lines[1:]
    assert rest, out
    for line in rest:
        assert line[0] in (" ", "\t"), out
    assert "AC-FOO-001: pass" in [line.strip() for line in rest], out


def test_failing_component_returns_1(tmp_path, capsys):
    repo_root = build_fixture(tmp_path / "repo", FAILING_IMPL)
    capsys.readouterr()
    rc = verifier_orchestrator.main(["comp-foo", "--repo-root=" + str(repo_root)])
    capsys.readouterr()
    assert rc == 1


def test_usage_errors_return_2(tmp_path, capsys):
    repo_root = build_fixture(tmp_path / "repo", PASSING_IMPL)
    capsys.readouterr()
    cases = [
        [],
        ["comp-foo", "--repo-root=" + str(repo_root), "--format=bogus"],
        ["comp-foo", "--repo-root=" + str(repo_root), "--hotdocs-smoke-unknown"],
        ["comp-foo", "--repo-root"],
        ["comp-nope", "--repo-root=" + str(repo_root)],
    ]
    for argv in cases:
        rc = verifier_orchestrator.main(argv)
        captured = capsys.readouterr()
        assert rc == 2, (argv, captured.out, captured.err)
        check_usage_stderr(captured.err)