# hotdocs-criterion: sha256:e194e30aeb8d18a9a6498e2dc973dcfe552dfefeca0c7229af54d2aea38f7993
import json
import shutil
from pathlib import Path

import verifier_orchestrator


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def live_root():
    return (
        Path(verifier_orchestrator.__file__).resolve().parents[1]
        / "spec-bundle-assembler"
    ).resolve().parents[1]


def build_fixture(root, expected):
    root.mkdir(parents=True, exist_ok=True)
    write(
        root / "specs" / "glossary.md",
        "# Glossary\n\n- **Box** - a value holder.\n",
    )
    write(
        root / "specs" / "product" / "foo.md",
        "---\n"
        "id: P-FOO\n"
        "title: Foo capability\n"
        "status: draft\n"
        "owners: [team]\n"
        "---\n"
        "\n"
        "# Foo capability\n"
        "\n"
        "Foo holds values.\n",
    )
    comp = root / "specs" / "components" / "foo"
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
        "Wraps a value in a Box.\n",
    )
    write(comp / "constraints.md", "# Constraints\n\nNone.\n")
    write(
        comp / "requirements" / "R-FOO-001.md",
        "# R-FOO-001\n"
        "\n"
        "**R-FOO-001** - `bar(x)` MUST return an object whose `value` is `x`.\n",
    )
    write(
        comp / "interface" / "library.md",
        "# Library\n"
        "\n"
        "```\n"
        "bar(x) -> Box\n"
        "```\n"
        "\n"
        "`bar` returns an object with attribute `value` equal to `x`.\n",
    )
    write(
        comp / "acceptance" / "AC-FOO-001.md",
        "# AC-FOO-001\n"
        "\n"
        "Covers: R-FOO-001\n"
        "Kind: compiled\n"
        "\n"
        "```gherkin\n"
        "Given a n is 5\n"
        "When bar is invoked with 5\n"
        "Then value equals " + json.dumps(expected) + "\n"
        "```\n",
    )
    write(
        root / "gen" / "foo" / "foo.py",
        "class Box:\n"
        "    def __init__(self, v):\n"
        "        self.value = v\n"
        "\n"
        "\n"
        "def bar(x):\n"
        "    return Box(x)\n",
    )
    src = live_root() / "pipeline" / "criterion-compiler"
    shutil.copytree(
        src,
        root / "pipeline" / "criterion-compiler",
        ignore=shutil.ignore_patterns("__pycache__"),
    )
    return root


def test_passing_component_json_and_text(tmp_path, capsys):
    root = build_fixture(tmp_path / "pass_repo", 5)

    capsys.readouterr()
    code = verifier_orchestrator.main(
        ["comp-foo", "--repo-root=" + str(root), "--format=json"]
    )
    out = capsys.readouterr().out
    assert code == 0
    report = json.loads(out)
    assert report["overall"] == "pass"

    code = verifier_orchestrator.main(
        ["comp-foo", "--repo-root", str(root), "--format", "text"]
    )
    out = capsys.readouterr().out
    assert code == 0
    lines = [line for line in out.splitlines() if line.strip()]
    assert lines[0] == "comp-foo: pass"
    assert len(lines) >= 2
    criterion_lines = lines[1:]
    for line in criterion_lines:
        assert line[:1].isspace()
    assert "AC-FOO-001: pass" in [line.strip() for line in criterion_lines]


def test_failing_component_returns_1(tmp_path, capsys):
    root = build_fixture(tmp_path / "fail_repo", 6)
    capsys.readouterr()
    code = verifier_orchestrator.main(["comp-foo", "--repo-root=" + str(root)])
    capsys.readouterr()
    assert code == 1


def test_usage_errors_return_2(tmp_path, capsys):
    root = tmp_path / "usage_repo"
    root.mkdir()
    write(
        root / "specs" / "components" / "foo" / "component.md",
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [team]\n"
        "---\n"
        "\n"
        "# Foo\n",
    )
    cases = [
        [],
        ["comp-foo", "--repo-root=" + str(root), "--format=bogus"],
        ["comp-foo", "--repo-root=" + str(root), "--hotdocs-smoke-unknown"],
        ["comp-foo", "--repo-root"],
        ["comp-nope", "--repo-root=" + str(root)],
    ]
    for argv in cases:
        capsys.readouterr()
        code = verifier_orchestrator.main(argv)
        captured = capsys.readouterr()
        assert code == 2, argv
        assert "hotdocs verify-component" in captured.err, argv
        assert "usage error:" in captured.err, argv
        assert "Traceback" not in captured.err, argv