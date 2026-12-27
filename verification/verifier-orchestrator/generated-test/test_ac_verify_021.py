# hotdocs-criterion: sha256:0397834d42cccac32bb5cbc408abb9ffc0f2b6f3dd5d4ca3ed075744ca58803c
import json
import re
import shutil
from pathlib import Path

import verifier_orchestrator


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


FENCE = "`" * 3


def assembler_source():
    return (
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    return {\n"
        "        'component_id': component_id,\n"
        "        'criterion_id': criterion_id,\n"
        "        'covers': 'R-FOO-001',\n"
        "        'criterion_text': 'criterion',\n"
        "        'requirement_text': 'requirement',\n"
        "        'interface': 'interface',\n"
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
        "    def to_dict(self):\n"
        "        return {'ok': self.ok, 'findings': list(self.findings)}\n"
        "\n"
        "\n"
        "def probe(test_source, criterion_bundle, module_name, **kwargs):\n"
        "    return _Report()\n"
    )


def build_fixture(repo_root, value):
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
        "A fixture capability.\n",
    )
    write(comp / "constraints.md", "# Constraints\n\nNone.\n")
    write(
        comp / "requirements" / "R-FOO-001.md",
        "# R-FOO-001\n\n**R-FOO-001** \u2014 `get_value()` MUST return an object whose `n` is 1.\n",
    )
    write(
        comp / "interface" / "library.md",
        "# Library\n\n" + FENCE + "\nget_value()\n" + FENCE + "\n",
    )
    write(
        comp / "acceptance" / "AC-FOO-001.md",
        "# AC-FOO-001\n"
        "\n"
        "Covers: R-FOO-001\n"
        "Kind: compiled\n"
        "\n"
        + FENCE + "gherkin\n"
        "Given a seed is 1\n"
        "When get_value is invoked with []\n"
        "Then n equals 1\n"
        + FENCE + "\n",
    )
    write(
        repo_root / "gen" / "foo" / "foo.py",
        "import types\n"
        "\n"
        "\n"
        "def get_value():\n"
        "    return types.SimpleNamespace(n=" + repr(value) + ")\n",
    )
    write(
        repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        assembler_source(),
    )
    write(repo_root / "gen" / "test-probe" / "test_probe.py", probe_source())
    live = (
        Path(verifier_orchestrator.__file__).resolve().parents[1]
        / "spec-bundle-assembler"
    ).resolve().parents[1]
    shutil.copytree(
        live / "pipeline" / "criterion-compiler",
        repo_root / "pipeline" / "criterion-compiler",
        ignore=shutil.ignore_patterns("__pycache__"),
    )
    return repo_root


def assert_usage_message(err):
    assert "hotdocs verify-component" in err
    assert re.search(r"hotdocs verify(?!-component)", err) is None


def test_passing_component_json_and_text(tmp_path, capsys):
    root = build_fixture(tmp_path / "repo", 1)

    capsys.readouterr()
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
    criterion_lines = lines[1:]
    assert criterion_lines, out
    assert "AC-FOO-001: pass" in [line.strip() for line in criterion_lines]
    for line in criterion_lines:
        assert line[:1].isspace(), line
        assert line != line.lstrip()


def test_failing_component_returns_1(tmp_path, capsys):
    root = build_fixture(tmp_path / "repo", 2)
    capsys.readouterr()
    code = verifier_orchestrator.main(["comp-foo", "--repo-root=" + str(root)])
    out = capsys.readouterr().out
    assert code == 1, out


def test_usage_errors_return_2(tmp_path, capsys):
    root = build_fixture(tmp_path / "repo", 1)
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
        assert code == 2, (argv, captured.out, captured.err)
        assert_usage_message(captured.err)