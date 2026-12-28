# hotdocs-criterion: sha256:01d7d25ec3f48989507624b109bdea57b8d537f77497a004ec4364a78407b19a
import json
import shutil
from pathlib import Path

import verifier_orchestrator


FENCE = "`" * 3


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def live_root():
    return (
        Path(verifier_orchestrator.__file__).resolve().parents[1] / "spec-bundle-assembler"
    ).resolve().parents[1]


def build_fixture(root, expected):
    root.mkdir(parents=True, exist_ok=True)

    # The real criterion compiler, copied into repo_root.
    src = live_root() / "pipeline" / "criterion-compiler"
    shutil.copytree(
        str(src),
        str(root / "pipeline" / "criterion-compiler"),
        ignore=shutil.ignore_patterns("__pycache__"),
    )

    # spec-bundle-assembler stand-in.
    write(
        root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    return {\n"
        "        'component_id': component_id,\n"
        "        'criterion_id': criterion_id,\n"
        "        'covers': 'R-FOO-001',\n"
        "        'criterion_text': 'criterion',\n"
        "        'requirement_text': 'requirement',\n"
        "        'interface': 'double(x)',\n"
        "        'glossary': '',\n"
        "        'dependency_interfaces': {},\n"
        "        'testing': '',\n"
        "        'fixtures': {},\n"
        "    }\n",
    )

    # test-probe stand-in: always ok.
    write(
        root / "gen" / "test-probe" / "test_probe.py",
        "class _Report:\n"
        "    def __init__(self):\n"
        "        self.ok = True\n"
        "        self.findings = []\n"
        "\n"
        "    def to_dict(self):\n"
        "        return {'ok': True, 'findings': []}\n"
        "\n"
        "\n"
        "def probe(test_source, criterion_bundle, module_name, **kwargs):\n"
        "    return _Report()\n",
    )

    # Code under test.
    write(
        root / "gen" / "foo" / "foo.py",
        "from types import SimpleNamespace\n"
        "\n"
        "\n"
        "def double(x):\n"
        "    return SimpleNamespace(value=x + x)\n",
    )

    write(
        root / "specs" / "glossary.md",
        "# Glossary\n\n- **Double** - twice a number.\n",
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
        "Doubles numbers.\n",
    )

    comp = root / "specs" / "components" / "foo"
    write(
        comp / "component.md",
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
        "Doubles numbers.\n",
    )
    write(
        comp / "requirements" / "R-FOO-001.md",
        "# R-FOO-001\n"
        "\n"
        "**R-FOO-001** - `double(x)` MUST return an object whose `value` is `x + x`.\n",
    )
    write(
        comp / "interface" / "library.md",
        "# Library\n"
        "\n"
        + FENCE + "\n"
        "double(x)\n"
        + FENCE + "\n"
        "\n"
        "Returns an object with attribute `value`.\n",
    )
    write(
        comp / "acceptance" / "AC-FOO-001.md",
        "# AC-FOO-001\n"
        "\n"
        "Covers: R-FOO-001\n"
        "Kind: compiled\n"
        "\n"
        + FENCE + "gherkin\n"
        "Given a count is 3\n"
        "When double is invoked with [count]\n"
        "Then value equals " + repr(expected) + "\n"
        + FENCE + "\n",
    )
    return root


def test_passing_component_json_and_text(tmp_path, capsys):
    root = build_fixture(tmp_path / "passing", 6)
    capsys.readouterr()

    code = verifier_orchestrator.main(
        ["comp-foo", "--repo-root=" + str(root), "--format=json"]
    )
    out = capsys.readouterr()
    assert code == 0, out.out + out.err
    doc = json.loads(out.out)
    assert doc["overall"] == "pass"

    code = verifier_orchestrator.main(
        ["comp-foo", "--repo-root", str(root), "--format", "text"]
    )
    out = capsys.readouterr()
    assert code == 0, out.out + out.err
    lines = [line for line in out.out.splitlines() if line.strip()]
    assert lines, out.out
    assert lines[0] == "comp-foo: pass"
    criterion_lines = lines[1:]
    assert criterion_lines, out.out
    assert any(
        line[:1].isspace() and line.strip() == "AC-FOO-001: pass"
        for line in criterion_lines
    ), out.out
    for line in criterion_lines:
        assert line[:1].isspace(), out.out


def test_failing_component_returns_1(tmp_path, capsys):
    root = build_fixture(tmp_path / "failing", 7)
    capsys.readouterr()
    code = verifier_orchestrator.main(["comp-foo", "--repo-root=" + str(root)])
    out = capsys.readouterr()
    assert code == 1, out.out + out.err


def test_usage_errors_return_2(tmp_path, capsys):
    root = build_fixture(tmp_path / "usage", 6)
    cases = [
        [],
        ["comp-foo", "--repo-root=" + str(root), "--format=bogus"],
        ["comp-foo", "--repo-root=" + str(root), "--hotdocs-smoke-unknown"],
        ["comp-foo", "--repo-root"],
        ["comp-nope", "--repo-root=" + str(root)],
    ]
    for argv in cases:
        capsys.readouterr()
        code = verifier_orchestrator.main(list(argv))
        out = capsys.readouterr()
        assert code == 2, repr(argv) + ": " + out.out + out.err
        assert "hotdocs verify-component" in out.err, repr(argv) + ": " + out.err