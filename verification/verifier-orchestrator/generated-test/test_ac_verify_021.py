# hotdocs-criterion: sha256:48eb52fe9743891dc12dfd9da0a75b6061e112ca00d85748af7a6c3a656785d5
import json
import shutil
from pathlib import Path

import verifier_orchestrator


def write(root, rel, text):
    path = Path(root) / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def live_root():
    return (
        Path(verifier_orchestrator.__file__).resolve().parents[1]
        / "spec-bundle-assembler"
    ).resolve().parents[1]


def assembler_source():
    return (
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    return {\n"
        "        'component_id': component_id,\n"
        "        'criterion_id': criterion_id,\n"
        "        'covers': 'R-FOO-001',\n"
        "        'criterion_text': 'criterion text',\n"
        "        'requirement_text': 'requirement text',\n"
        "        'interface': 'double_it(x)',\n"
        "        'glossary': 'glossary',\n"
        "        'dependency_interfaces': {},\n"
        "        'testing': '',\n"
        "        'fixtures': {},\n"
        "    }\n"
    )


def probe_source():
    return (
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
        "    return _Report()\n"
    )


def build_fixture(root, expected_value):
    root = Path(root)
    write(
        root,
        "specs/components/foo/component.md",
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
        "## Purpose\n"
        "\n"
        "Doubles a number.\n",
    )
    write(
        root,
        "specs/components/foo/requirements/R-FOO-001.md",
        "# R-FOO-001\n"
        "\n"
        "**R-FOO-001** — `double_it(x)` MUST return an object whose `value` is twice `x`.\n",
    )
    write(
        root,
        "specs/components/foo/acceptance/AC-FOO-001.md",
        "# AC-FOO-001\n"
        "\n"
        "Covers: R-FOO-001\n"
        "Kind: compiled\n"
        "\n"
        "```gherkin\n"
        "Given a n is 3\n"
        "When double_it is invoked with 3\n"
        "Then value equals " + str(expected_value) + "\n"
        "```\n",
    )
    write(
        root,
        "specs/components/foo/interface/library.md",
        "# Library\n"
        "\n"
        "```\n"
        "double_it(x)\n"
        "```\n",
    )
    write(
        root,
        "specs/components/foo/constraints.md",
        "# Constraints\n\nNone.\n",
    )
    write(
        root,
        "specs/product/P-FOO.md",
        "---\n"
        "id: P-FOO\n"
        "title: Foo capability\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "---\n"
        "\n"
        "# Foo capability\n"
        "\n"
        "Doubling numbers.\n",
    )
    write(root, "specs/glossary.md", "# Glossary\n\n- **Foo** — a doubler.\n")
    write(
        root,
        "gen/foo/foo.py",
        "from types import SimpleNamespace\n"
        "\n"
        "\n"
        "def double_it(x):\n"
        "    return SimpleNamespace(value=x * 2)\n",
    )
    write(
        root,
        "gen/spec-bundle-assembler/spec_bundle_assembler.py",
        assembler_source(),
    )
    write(root, "gen/test-probe/test_probe.py", probe_source())
    src = live_root() / "pipeline" / "criterion-compiler"
    dst = root / "pipeline" / "criterion-compiler"
    shutil.copytree(
        src, dst, ignore=shutil.ignore_patterns("__pycache__", "*.pyc")
    )
    return root


def test_ac_verify_021_passing_both_flag_forms(tmp_path, capsys):
    root = build_fixture(tmp_path / "repo", 6)

    code = verifier_orchestrator.main(
        ["comp-foo", "--repo-root=" + str(root), "--format=json"]
    )
    out = capsys.readouterr().out
    assert code == 0, out
    report = json.loads(out)
    assert report["overall"] == "pass"

    code = verifier_orchestrator.main(
        ["comp-foo", "--repo-root", str(root), "--format", "text"]
    )
    out = capsys.readouterr().out
    assert code == 0, out
    lines = [line for line in out.splitlines() if line.strip()]
    assert lines[0] == "comp-foo: pass"
    assert len(lines) >= 2
    criterion_lines = lines[1:]
    for line in criterion_lines:
        assert line[:1].isspace(), line
    assert any(line.strip() == "AC-FOO-001: pass" for line in criterion_lines)


def test_ac_verify_021_failing_returns_1(tmp_path, capsys):
    root = build_fixture(tmp_path / "repo", 7)

    code = verifier_orchestrator.main(["comp-foo", "--repo-root=" + str(root)])
    capsys.readouterr()
    assert code == 1


def test_ac_verify_021_usage_errors(tmp_path, capsys):
    root = build_fixture(tmp_path / "repo", 6)
    cases = [
        [],
        ["comp-foo", "--repo-root=" + str(root), "--format=bogus"],
        ["comp-foo", "--repo-root=" + str(root), "--hotdocs-smoke-unknown"],
        ["comp-foo", "--repo-root"],
        ["comp-nope", "--repo-root=" + str(root)],
    ]
    for argv in cases:
        code = verifier_orchestrator.main(list(argv))
        captured = capsys.readouterr()
        assert code == 2, (argv, code, captured.err)
        assert "hotdocs verify-component" in captured.err, (argv, captured.err)